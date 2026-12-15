import os,tempfile,unittest,time,json
from unittest.mock import AsyncMock,patch
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='jobs-')
from fastapi.testclient import TestClient
from backend.main import app

class Jobs(unittest.TestCase):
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
