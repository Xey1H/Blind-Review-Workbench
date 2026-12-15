import io
import sys
import subprocess
from pathlib import Path
import json
import os
import tempfile
import unittest
import zipfile

from fastapi.testclient import TestClient
from openpyxl import load_workbook

os.environ['BIOREVIEW_DATA'] = tempfile.mkdtemp(prefix='bioreview-research-')
from backend.main import app
from backend.agreement import agreement
from backend.storage import DATA


class Research(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
        p=self.c.post('/api/projects',json={'name':'Test','reviewer_id':'R1'}).json()
        self.base='/api/projects/'+p['id']
        self.folder=DATA/p['id']
        self.mid=p['metrics'][0]['id']
        self.c.patch(self.base,json={'metrics':p['metrics'][:1]}).raise_for_status()

    def material(self,n=1,pair=False):
        rows=[dict(sample_id=str(i),question='Q',response_id='SecretID',model='SecretModel',response='first',b='second') for i in range(n)]
        v=self.c.post(self.base+'/preview',files={'file':('test.json',json.dumps(rows).encode())}).json()
        body=dict(token=v['token'],mapping=v['mapping'],pairwise=pair,seed='fixed',randomize=True)
        if pair: body.update(answers=['response','b'])
        self.c.post(self.base+'/import',json=body).raise_for_status()
        return self.c.get(self.base+'/tasks').json()

    def submit(self,base,t,score,flag=False,revision=False):
        body=dict(ratings={self.mid:dict(value=str(score),reason='note')},status='completed',flag=flag,
                  annotations=[],notes='',opinion='checked')
        url=base+'/tasks/'+t['id']
        return self.c.post(url+'/revision',json=body) if revision else self.c.put(url+'/review',json=body)

    def restore(self,data):
        r=self.c.post('/api/restore',files={'file':('file',data)})
        r.raise_for_status()
        return '/api/projects/'+r.json()['id']

    def test_recheck_and_identity(self):
        t=self.material()[0]
        self.assertNotIn('Secret',str(t))
        self.submit(self.base,t,2,True).raise_for_status()
        self.c.patch(self.base,json={'reviewer_id':'R2'}).raise_for_status()
        self.submit(self.base,t,4,revision=True).raise_for_status()
        self.assertEqual(self.c.get(self.base+'/checks').json()[0]['issues'],[])
        listed=next(p for p in self.c.get('/api/projects').json() if self.base.endswith(p['id']))
        self.assertEqual(listed['flagged'],0)
        for basis,score,name in [('latest','4','R2'),('original','2','R1')]:
            r=self.c.get(self.base+'/checklist?basis='+basis).json()['rows'][0]
            self.assertEqual((r['flag'],r['reviewer'],r['ratings'][self.mid]['value']),(False,name,score))
            wb=load_workbook(io.BytesIO(self.c.get(self.base+'/export/xlsx?basis='+basis).content))
            keys,vals=list(wb.active.values)
            row=dict(zip(keys,vals))
            self.assertEqual((row[self.mid],row['reviewer_id']),(score,name))
            self.assertNotIn('Secret',str(row))
        self.assertEqual(self.submit(self.base,t,5).status_code,409)

    def test_archive_and_trash(self):
        t=self.material()[0]
        self.submit(self.base,t,5).raise_for_status()
        self.assertEqual(len(self.c.get(self.base+'/snapshots').json()),1)
        self.c.post(self.base+'/attachments',files={'file':('example.md',b'text')}).raise_for_status()
        data=self.c.get(self.base+'/backup').content
        clone=self.restore(data)
        new=self.c.get(clone+'/tasks').json()[0]
        self.assertNotEqual(t['id'],new['id'])
        self.assertEqual(new['review']['ratings'][self.mid]['value'],'5')
        attachment=self.c.get(clone).json()['attachments'][0]['file']
        self.assertEqual(self.c.get(clone+'/attachments/'+attachment).content,b'text')
        self.assertEqual(self.c.post('/api/restore',files={'file':('bad',data[:100])}).status_code,422)
        self.c.delete(self.base).raise_for_status()
        self.assertEqual(self.c.get(self.base).status_code,404)
        url=self.base.replace('/projects/','/trash/')
        self.c.post(url,json={}).raise_for_status()
        self.assertEqual(len(self.c.get(self.base+'/tasks').json()),1)
        self.c.delete(self.base).raise_for_status()
        self.assertEqual(self.c.post(url,json={'purge':True,'name':'bad'}).status_code,409)
        self.c.post(url,json={'purge':True,'name':'Test'}).raise_for_status()
        self.assertFalse(self.folder.exists())

    def test_import_pilot_snapshot(self):
        v=self.c.post(self.base+'/preview',files={'file':('x.json',b'[{"question":"q","response":null},{"question":"", "response":"a"}]')}).json()
        r=self.c.post(self.base+'/import',json={**v,'generate_ids':True})
        self.assertEqual(len(r.json()['detail']['errors']),2)
        rows=self.material(20,True)
        self.assertEqual(sum(t['response']=='first' for t in rows),10)
        pilot=self.c.post(self.base+'/copy',json={'mode':'pilot','count':3}).json()
        self.assertEqual(pilot['count'],3)
        token=self.c.get(self.base).json()['imports'][-1]['token']
        self.c.post(self.base+'/undo-import',json={'token':token}).raise_for_status()
        self.assertFalse(self.c.get(self.base+'/tasks').json())
        key=self.c.get(self.base+'/snapshots').json()[0]['id']
        self.assertEqual(self.c.post(self.base+'/snapshots/'+key).json()['count'],20)

    def test_legacy_reissue(self):
        from backend.archives import decode,digest
        from backend.storage import conn,dump
        self.material()
        packet=self.c.post(self.base+'/assign',json={'reviewer':'old'}).raise_for_status()
        _,record,_=decode(packet.content)
        record.pop('calibration');record.pop('safety_enabled')
        with conn() as database:
            database.execute('UPDATE packages SET digest=? WHERE code=?',(digest(dump(record).encode()),record['code']))
        again=self.c.post(self.base+'/assign',json={'reviewer':'old'}).raise_for_status()
        self.assertEqual(decode(again.content)[1],record)

    def test_calibration(self):
        row=self.material()[0]
        scores={self.mid:{'value':'4','reason':'practice'}}
        practice=dict(question='Q',response='A',ratings=scores,explanation='reference')
        self.c.patch(self.base,json={'calibration':[practice]*3}).raise_for_status()
        self.assertEqual(self.submit(self.base,row,3).status_code,409)
        self.assertNotIn('ratings',self.c.get(self.base).json()['calibration'][0])
        self.c.post(self.base+'/calibration',json={'answers':[scores]*3}).raise_for_status()
        self.c.post(self.base+'/calibration',json={'confirm':True}).raise_for_status()
        self.submit(self.base,row,3).raise_for_status()
        self.assertEqual(len(self.c.get(self.base+'/tasks').json()),1)

    def test_team(self):
        self.material(3)
        child=self.restore(self.c.post(self.base+'/assign',json={'reviewer':'cancel'}).content)
        for t in self.c.get(child+'/tasks').json():
            self.submit(child,t,4).raise_for_status()
        self.c.post(self.base+'/withdraw',json={'reviewer':'cancel'}).raise_for_status()
        cancelled=self.c.get(child+'/return').content
        self.assertEqual(self.c.post(self.base+'/merge',files={'file':('x',cancelled)}).status_code,409)
        for name,scores in [('X',[3,4,5]),('Y',[3,5,5])]:
            packet=self.c.post(self.base+'/assign',json={'reviewer':name})
            packet.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(packet.content)) as z:
                self.assertNotIn(b'Secret',z.read('record.json'))
            child=self.restore(packet.content)
            self.assertEqual(self.c.get(child+'/return').status_code,409)
            self.assertEqual(self.c.post(child+'/reveal',json={'name':'Test'}).status_code,409)
            self.assertEqual(self.c.patch(child,json={'reviewer_id':'Z'}).status_code,409)
            for t,v in zip(self.c.get(child+'/tasks').json(),scores):
                self.submit(child,t,v).raise_for_status()
            out=self.c.get(child+'/return')
            out.raise_for_status()
            for expected in [200,409]:
                r=self.c.post(self.base+'/merge',files={'file':('x',out.content)})
                self.assertEqual(r.status_code,expected,r.text)
        rep=self.c.get(self.base+'/team').json()
        self.assertAlmostEqual(rep['metrics'][0]['exact'],2/3)
        self.assertAlmostEqual(rep['metrics'][0]['value'],.5)
        self.assertEqual(len(rep['differences']),1)
        self.assertEqual(self.c.post(self.base+'/reveal',json={'name':'Test'}).status_code,409)
        for kind in ('tie','delphi'):
            packet=self.c.post(self.base+'/expert',json={'round':kind}).raise_for_status()
            child=self.restore(packet.content)
            cases=self.c.get(child+'/tasks').json()
            self.assertEqual(len(cases),1)
            self.assertFalse(cases[0]['review'])
            self.assertEqual('delphi' in cases[0],kind=='delphi')
            if kind=='delphi':
                self.assertEqual(sum(item['n'] for item in cases[0]['delphi'][0]['counts']),2)
                self.assertNotIn('reviewer',str(cases[0]['delphi']))
            self.submit(child,cases[0],3).raise_for_status()
            result=self.c.get(child+'/return').raise_for_status()
            self.c.post(self.base+'/merge',files={'file':('blind.brresult',result.content)}).raise_for_status()
        d=self.c.get(self.base+'/team').json()['differences'][0]
        self.assertEqual(len(d['opinions']),2)
        self.c.post(self.base+'/decision',json={'key':d['key'],'reviewer':'X','reason':'evidence'}).raise_for_status()
        self.c.post(self.base+'/reveal',json={'name':'Test'}).raise_for_status()
        expected=self.c.get(self.base+'/comparison').raise_for_status().json()
        self.assertTrue(expected['agreement'])
        with tempfile.TemporaryDirectory() as directory,zipfile.ZipFile(io.BytesIO(self.c.get(self.base+'/export/zip').raise_for_status().content)) as archive:
            self.assertNotIn('review_results.jsonl',archive.namelist())
            archive.extractall(directory)
            script=Path(directory)/'analysis'/'reproduce_analysis.py'
            output=json.loads(subprocess.check_output([sys.executable,'-I',str(script)],cwd=directory))
            self.assertEqual(expected['agreement'],output['agreement'])
        self.assertEqual(self.c.get(self.base+'/mapping').json()[0]['model'],'SecretModel')
        self.assertEqual(self.submit(self.base,self.c.get(self.base+'/tasks').json()[0],4).status_code,409)
        wb=load_workbook(io.BytesIO(self.c.get(self.base+'/team.xlsx').content))
        self.assertIn('揭盲对照',wb.sheetnames)
        self.assertEqual([r[-2] for r in list(wb['采用评分'].values)[1:]],['3','4','5'])
        clone=self.restore(self.c.get(self.base+'/backup').content)
        self.assertEqual(self.c.get(clone+'/team').json()['differences'][0]['decision']['value'],'4')

    def test_agreement(self):
        numeric={'name':'n','scheme':{'kind':'numeric'}}
        self.assertEqual(agreement(numeric,[[1,1],[3,3],[5,5]],2)['value'],1)
        binary={'name':'b','scheme':{'kind':'binary'}}
        self.assertEqual(agreement(binary,[['a']*3,['b']*3],3)['value'],1)
        self.assertIsNone(agreement(binary,[['a']*3],3)['value'])
