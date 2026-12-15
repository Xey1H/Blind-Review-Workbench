import os
import tempfile
import unittest
from fastapi.testclient import TestClient

os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='registry-')
from backend.main import app, public_task
from backend.storage import conn, dump, uid, project, save_project, tasks, save_task
from backend.registry import mix_anchors


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.pid=self.client.post('/api/demo/clinical').json()['id']
        self.base='/api/projects/'+self.pid
        self.row=tasks(self.pid)[0]

    def test_large_project_summary(self):
        with conn() as db:
            db.executemany('INSERT INTO tasks VALUES(?,?,?)',((uid(),self.pid,dump({'sample_id':str(index),
                'review':{'status':'completed','flag':index%10==0},'response':'sample'*100})) for index in range(10000)))
            for table in ('tasks','audit'):
                plan=db.execute('EXPLAIN QUERY PLAN SELECT * FROM '+table+' WHERE project_id=?',(self.pid,)).fetchone()
                self.assertIn(table+'_project',plan[3])
        summary=next(item for item in self.client.get('/api/projects').json() if item['id']==self.pid)
        self.assertEqual((summary['completed'],summary['flagged']),(10000,1000))
        with conn() as db: db.execute('DELETE FROM projects WHERE id=?',(self.pid,))

    def test_concurrent_edit(self):
        patch={'revision_seq':0,'protocol':{'purpose':'secret case'}}
        self.assertEqual(self.client.patch(self.base,json=patch).status_code,200)
        self.assertEqual(self.client.patch(self.base,json=patch).status_code,409)
        url=self.base+'/tasks/'+self.row['id']+'/review'
        draft={'revision_seq':0,'status':'draft','notes':'private note','ratings':{}}
        self.assertEqual(self.client.put(url,json=draft).status_code,200)
        self.assertEqual(self.client.put(url,json={**draft,'notes':'overwrite'}).status_code,409)
        logs=self.client.get('/api/diagnostics').text
        self.assertIn('review_save',logs)
        self.assertNotIn('private note',logs)
        self.assertNotIn('secret case',logs)

    def test_suite_and_anchor(self):
        code=self.client.post(self.base+'/suites',json={'name':'examples'}).json()['id']
        case=self.client.get('/api/suites/'+code).json()[0]
        self.assertFalse(set(case)&{'raw','response','review','ratings','source_answer'})
        source=project(self.pid)
        source['revealed_at']='2026-01-01'
        save_project(source)
        self.row['review']={'status':'completed','ratings':{'private':42}}
        save_task(self.pid,self.row)
        rows=[{**case,'response':'new','review':{}}]
        mix_anchors(rows,self.pid,100,'seed')
        self.assertEqual(len(rows),2)
        self.assertNotIn('private',str(rows))
        for row in rows: self.assertNotIn('anchor',public_task(row))
        self.assertEqual(len({row['response_id'] for row in rows}),2)

    def test_issue_freezes_without_disclosing_protocol(self):
        from backend.archives import decode
        self.client.patch(self.base,json={'protocol':{'models':'hidden-brand'}}).raise_for_status()
        response=self.client.post(self.base+'/assign',json={'reviewer':'R2'}).raise_for_status()
        self.assertNotIn('hidden-brand',str(decode(response.content)))
        self.assertEqual(project(self.pid)['protocol_versions'][0]['fields']['models'],'hidden-brand')
        self.assertEqual(self.client.patch(self.base,json={'protocol':{}}).status_code,409)

    def test_freeze_and_append(self):
        record=project(self.pid)
        record.update(metrics=[],protocol={'purpose':'initial'})
        save_project(record)
        url=self.base+'/tasks/'+self.row['id']+'/review'
        result=self.client.put(url,json={'status':'completed','ratings':{}})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.client.patch(self.base,json={'protocol':{}}).status_code,409)
        amended=self.client.patch(self.base,json={'supplement':'additional analysis'}).json()
        versions=amended['protocol_versions']
        self.assertEqual(versions[0]['fields']['purpose'],'initial')
        self.assertEqual(versions[1]['version'],2)
