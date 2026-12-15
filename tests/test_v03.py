import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest.mock import AsyncMock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import load_workbook

os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='bioreview-v03-')
from backend.main import app
from backend.storage import DATA
from backend.releases import check_package,TARGET
from backend.presets import scheme
from backend.archives import decode


class Study(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
        p=self.c.post('/api/projects',json={'name':'QA'}).json()
        self.path='/api/projects/'+p['id']
        self.folder=DATA/p['id']
        self.metric=p['metrics'][0]
        self.c.patch(self.path,json={'metrics':[self.metric]}).raise_for_status()

    def preview(self,rows):
        return self.c.post(self.path+'/preview',files={'file':('qa.json',json.dumps(rows,ensure_ascii=False).encode())}).raise_for_status().json()

    def load(self,v,answers,**options):
        body=dict(mapping=v['mapping'],answers=answers,token=v['token'],randomize=True,seed='test',**options)
        self.c.post(self.path+'/import',json=body).raise_for_status()
        return self.c.get(self.path+'/tasks').json()

    def score(self,t,value,path=None,flag=False):
        data=dict(ratings={self.metric['id']:dict(value=value,reason='test')},status='completed',seconds=27,
                  notes='',annotations=[],flag=flag,flag_reason='verify' if flag else '')
        self.c.put((path or self.path)+'/tasks/'+t['id']+'/review',json=data).raise_for_status()

    def reveal(self):
        self.c.post(self.path+'/reveal',json={'name':'QA'}).raise_for_status()
        return self.c.get(self.path+'/comparison').raise_for_status().json()

    def test_starter_once_and_full_workflow(self):
        from backend.starter import create_starter
        from backend.storage import conn
        with patch('backend.storage.DB',DATA/(self.folder.name+'.sqlite3')):
            # Use the actual schema in a separate, empty database.
            import sqlite3
            with sqlite3.connect(DATA/'bioreview.sqlite3') as original, conn() as empty:
                for (sql,) in original.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                    empty.execute(sql)
            empty.close()
            original.close()
            with TestClient(app) as client:
                project,=client.get('/api/projects').json()
                self.assertEqual((project['demo'],project['total'],project['completed']),('starter',6,4))
                base='/api/projects/'+project['id']
                rows=client.get(base+'/tasks').json()
                self.assertNotIn('示例模型',json.dumps(rows,ensure_ascii=False))
                self.assertFalse(rows[project['position']]['review'])
                self.assertTrue(any(t['review'].get('annotations') for t in rows))
                self.assertEqual(client.get(base+'/comparison').status_code,409)
                self.assertIn(client.post(base+'/reveal',json={'name':project['name']}).status_code,(409,422))
                ratings={m['id']:{'value':'no' if m['id']=='hallucination' else '4','reason':'test'} for m in project['metrics']}
                for row in rows:
                    if not row['review']:
                        client.put(base+'/tasks/'+row['id']+'/review',json=dict(status='completed',ratings=ratings,
                                   annotations=[],flag=False,seconds=25)).raise_for_status()
            with TestClient(app) as client:
                saved,=client.get('/api/projects').json()
                self.assertEqual((saved['id'],saved['completed']),(project['id'],6))
                client.post(base+'/reveal',json={'name':project['name']}).raise_for_status()
                report=client.get(base+'/comparison').raise_for_status().json()
                self.assertEqual({s['model'] for s in report['stats']},{'示例模型甲','示例模型乙'})
                self.assertEqual(len(report['pairs']),3)
                self.assertTrue(report['errors'])
                self.assertIn('虚构',report['methods'])
                self.assertTrue(client.get(base+'/comparison?excel=true').raise_for_status().content.startswith(b'PK'))
                client.delete(base).raise_for_status()
            self.assertIsNone(create_starter(automatic=True))
            self.assertEqual(self.c.get('/api/projects').json(),[])
            self.assertNotEqual(self.c.post('/api/demo/starter').raise_for_status().json()['id'],project['id'])

    def test_project_profile_and_workflow_flags(self):
        for invalid in ({'name':'  '},{'name':'x'*201},{'description':42},{'reviewer_id':' '}):
            self.assertEqual(self.c.patch(self.path,json=invalid).status_code,422)
        values={'name':'  研究 A  ','description':'独立评审','reviewer_id':'  R02 '}
        self.c.patch(self.path,json=values).raise_for_status()
        project=next(p for p in self.c.get('/api/projects').json() if self.path.endswith(p['id']))
        self.assertEqual((project['name'],project['description'],project['reviewer_id']),('研究 A','独立评审','R02'))
        self.assertTrue(project['config_confirmed'])
        self.assertFalse(project['started'])
        self.assertEqual((project['issued'],project['received']),(0,0))
        preview=self.preview([{'问题':'Q','回答':'A','证据':'E'}])
        self.assertEqual([preview['mapping'][k] for k in ('question','response','evidence')],['问题','回答','证据'])

    def test_pairwise_demo_stays_blind(self):
        demo=self.c.post('/api/demo/pairwise').raise_for_status().json()
        self.assertEqual(demo['demo'],'pairwise')
        path='/api/projects/'+demo['id']
        tasks=self.c.get(path+'/tasks').raise_for_status().json()
        self.assertTrue(tasks[0]['response_b'])
        for task in tasks:
            self.assertNotIn('source_answer',task)
            self.assertNotIn('source_answer_b',task)
        self.assertGreaterEqual(self.c.get(path+'/mapping').status_code,400)

    def test_preview_consent_and_redaction(self):
        v=self.preview([dict(sample_id='A',question='姓名：测试，电话13800000000',response='我是ChatGPT')])
        self.assertEqual(v['privacy']['total'],3)
        self.assertNotIn(b'13800000000',next(self.folder.glob('*.preview')).read_bytes())
        dest=self.c.get('/api/settings').json()['base_url']
        req=dict(index=0,field='question',model='small',token=v['token'],destination=dest)
        with patch('backend.main.call_model',new=AsyncMock(return_value='hello')) as call:
            self.assertEqual(self.c.post(self.path+'/generate',json=req).status_code,403)
            req['consent']=True
            self.assertEqual(self.c.post(self.path+'/generate',json=req).status_code,422)
            call.assert_not_called()
            v=self.c.post(self.path+'/redact',json=req).raise_for_status().json()
            req['token']=v['token']
            self.assertEqual(self.c.post(self.path+'/generate',json=req).json()['answer'],'hello')
            call.assert_awaited_once()
        self.assertEqual(v['privacy']['total'],0)
        t=self.load(v,['response'])[0]
        self.assertNotIn('ChatGPT',t['response'])
        self.assertNotIn(b'13800000000',next(self.folder.glob('*.raw')).read_bytes())
        self.score(t,'3',flag=True)
        row=self.c.get(self.path+'/checklist').json()['rows'][0]
        self.assertEqual((row['seconds'],row['flag_reason']),(27,'verify'))
        change=dict(id=self.metric['id'],definition='Updated',reason='typo')
        self.c.post(self.path+'/wording',json=change).raise_for_status()
        p=self.c.get(self.path).json()
        self.assertEqual(p['version'],2)
        self.assertEqual(p['metrics'][0]['scheme'],self.metric['scheme'])
        self.assertEqual(self.c.patch(self.path,json={'metrics':[self.metric]}).status_code,409)

    def test_encrypted_restore(self):
        pw='example-test-passphrase'
        data=self.c.post(self.path+'/backup',json={'password':pw}).raise_for_status().content
        self.assertFalse(zipfile.is_zipfile(io.BytesIO(data)))
        def restore(binary,key):
            return self.c.post('/api/restore',files={'file':('test.bioreview',binary)},data={'password':key})
        self.assertEqual(restore(data,'wrong').status_code,422)
        self.assertEqual(restore(data[:-1]+bytes([data[-1]^1]),pw).status_code,422)
        self.assertNotIn(restore(data,pw).raise_for_status().json()['id'],self.path)

    def test_packages(self):
        ts=self.load(self.preview([dict(sample_id=str(i),question='Q',response='A') for i in range(6)]),['response'])
        self.score(ts[0],'4')
        plan=dict(names=['R1','R2','R3'],overlap=2,repeat=1,gold=True)
        z=self.c.post(self.path+'/allocate',json=plan).raise_for_status().content
        gold_count=0
        with zipfile.ZipFile(io.BytesIO(z)) as files:
            for name in files.namelist():
                packet=files.read(name)
                self.assertNotIn('gold',decode(packet)[1])
                restored=self.c.post('/api/restore',files={'file':(name,packet)}).raise_for_status().json()
                path='/api/projects/'+restored['id']
                tasks=self.c.get(path+'/tasks').json()
                self.assertEqual(len(tasks),5)
                self.score(tasks[0],'4',path)
                progress=self.c.get(path+'/progress').raise_for_status().content
                self.assertNotIn('scores',decode(progress)[1])
                self.c.post(self.path+'/merge',files={'file':('progress.brprogress',progress)}).raise_for_status()
                self.assertTrue(any(i['done']==1 for i in self.c.get(self.path+'/team').json()['issued']))
                for t in tasks[1:]:self.score(t,'4',path)
                result=self.c.get(path+'/return').raise_for_status().content
                self.c.post(self.path+'/merge',files={'file':('scores.brresult',result)}).raise_for_status()
        team=self.c.get(self.path+'/team').json()
        for row in team['quality']:
            self.assertEqual(row['repeat'],'1 / 1')
            gold_count+=row['gold']!='—'
        self.assertEqual(gold_count,2)
        self.assertEqual([m['n'] for m in team['metrics']],[2,2,2])
        self.assertEqual(self.reveal()['stats'][0]['n'],6)

    def test_comparisons(self):
        tasks=self.load(self.preview([dict(sample_id=str(i),question='Q',left='x',right='y') for i in range(8)]),['left','right'])
        self.assertEqual(self.c.get(self.path+'/comparison').status_code,409)
        for t in tasks:self.score(t,'5' if t['response']=='x' else '3')
        out=self.reveal()
        row=out['pairs'][0]
        self.assertEqual((row['low'],row['high'],row['n']),(2,2,8))
        self.assertAlmostEqual(row['adjusted'],2/256)
        import subprocess,sys
        from pathlib import Path
        response=self.c.get(self.path+'/export/zip').raise_for_status()
        with tempfile.TemporaryDirectory() as directory,zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            for name in archive.namelist():
                if name.startswith(('data/','analysis/')) or name=='protocol_and_metadata.json':archive.extract(name,directory)
            script=Path(directory)/'analysis'/'reproduce_analysis.py'
            self.assertNotIn('fastapi',script.read_text(encoding='utf8'))
            result=json.loads(subprocess.check_output([sys.executable,'-I',str(script)],cwd=directory))
            for key in ('stats','pairs','overall','safety','agreement','ab','judge'):
                self.assertEqual(out[key],result[key])
        x=self.c.get(self.path+'/comparison?excel=true').raise_for_status()
        self.assertIn('研究方法',load_workbook(io.BytesIO(x.content)).sheetnames)

    def test_multimodel(self):
        self.metric.update(scheme=scheme('ab'))
        self.c.patch(self.path,json={'metrics':[self.metric]}).raise_for_status()
        v=self.preview([dict(sample_id=str(i),question='Q',one='a',two='b',three='c') for i in range(4)])
        tasks=self.load(v,['one','two','three'],pairwise=True)
        self.assertEqual(len(tasks),12)
        for t in tasks:self.score(t,'A' if t['response']<t['response_b'] else 'B')
        out=self.reveal()
        self.assertEqual(len(out['ab']),3)
        self.assertEqual([r['model'] for r in out['ranking']],['one','two','three'])

    def test_signed_upgrade(self):
        private=Ed25519PrivateKey.generate()
        public=private.public_key().public_bytes_raw()
        payload=json.dumps(dict(version='1.0.0',target=TARGET)).encode()+b'\nprogram'
        data=private.sign(payload)+payload
        self.assertEqual(check_package(data,public,'0.3.0'),('1.0.0',b'program'))
        for altered,version in [(data+b'!','0.3.0'),(data,'1.0.0')]:
            with self.assertRaises(HTTPException):check_package(altered,public,version)
