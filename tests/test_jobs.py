import os,tempfile,unittest,time,json
from unittest.mock import AsyncMock,patch
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='jobs-')
from fastapi.testclient import TestClient
from backend.main import app

class Jobs(unittest.TestCase):
    def test_service_management(self):
        profile=dict(name='Local model',provider='Ollama',base_url='http://127.0.0.1:11434/v1',
                     model='qwen2.5',temperature=.1,timeout=60,roles=['generate'])
        keys={}
        with TestClient(app) as client, \
             patch('backend.jobs.keyring.get_password',side_effect=lambda app,sid:keys.get(sid)), \
             patch('backend.jobs.keyring.set_password',side_effect=lambda app,sid,key:keys.update({sid:key})), \
             patch('backend.jobs.keyring.delete_password',side_effect=lambda app,sid:keys.pop(sid)) as delete_key:
            saved=client.post('/api/services',json={**profile,'api_key':'sk-original'}).raise_for_status().json()
            sid=saved['id']
            path='/api/services/'+sid
            self.assertNotIn('api_key',saved)
            self.assertEqual(keys[sid],'sk-original')
            changed=dict(name='Second model',provider='OpenAI-compatible',base_url='https://example.invalid/v1',
                         model='new-model',temperature=.4,timeout=120,roles=['evidence','independent'])
            updated=client.put(path,json={**changed,'api_key':''}).raise_for_status().json()
            self.assertEqual(updated,{**changed,'id':sid})
            self.assertEqual(keys[sid],'sk-original')
            self.assertEqual(client.put(path,json={**changed,'timeout':None}).status_code,422)
            self.assertEqual(client.put(path,json={**changed,'name':'Rejected','api_key':'invalid key'}).status_code,422)
            self.assertIn(updated,client.get('/api/services').json())
            client.put(path,json={**changed,'api_key':'sk-replacement'}).raise_for_status()
            self.assertEqual(keys[sid],'sk-replacement')
            with patch('backend.jobs.keyring.delete_password',side_effect=RuntimeError()):
                self.assertEqual(client.delete(path).status_code,500)
            self.assertIn(updated,client.get('/api/services').json())
            client.delete(path).raise_for_status()
            delete_key.assert_called_once_with('BioReview',sid)
            self.assertNotIn(sid,keys)
            self.assertNotIn(updated,client.get('/api/services').json())
            self.assertEqual(client.put(path,json=changed).status_code,404)
            self.assertEqual(client.delete(path).status_code,404)
            self.assertEqual(client.put('/api/services/api',json=changed).status_code,404)
            self.assertEqual(client.delete('/api/services/api').status_code,404)

    def test_retry(self):
        with TestClient(app) as client,patch('backend.main.call_model',new=AsyncMock(side_effect=[RuntimeError(),('ok',{'prompt_tokens':5,'completion_tokens':4})])) as call:
            base='/api/projects/'+client.post('/api/projects',json={'name':'Job'}).json()['id']
            preview=client.post(base+'/preview',files={'file':('x.json',json.dumps([dict(question='Q',context='fiction')]).encode())}).json()
            service=client.get('/api/services').json()[0]
            body=dict(mapping=preview['mapping'],token=preview['token'],consent=True,services=['api'],destinations={'api':service['base_url']})
            job=client.post(base+'/jobs',json=body).raise_for_status().json()['id']
            def wait():
                for _ in range(50):
                    status=client.get(base+'/jobs').json()
                    if status['status']=='finished':return status
                    time.sleep(.02)
                self.fail('queue timeout')
            self.assertEqual(wait()['failed'],1)
            client.post(base+'/jobs/'+job+'/retry').raise_for_status()
            self.assertEqual(wait()['input'],5)
            self.assertIn('fiction',call.call_args.args[0][1]['content'])
            result=client.post(base+'/jobs/'+job+'/preview').json()
            self.assertEqual(result['rows'][0]['Default'],'ok')
