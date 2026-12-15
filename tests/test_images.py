import os
import tempfile
import base64
import unittest
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='images-')
from fastapi.testclient import TestClient
from backend.main import app

class Images(unittest.TestCase):
    def test_assignment(self):
        client=TestClient(app)
        base='/api/projects/'+client.post('/api/demo/clinical').json()['id']
        row=client.get(base+'/tasks').json()[0]
        endpoint=base+'/tasks/'+row['id']+'/images'
        png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        self.assertEqual(client.post(endpoint,files={'file':('x.png',b'invalid')}).status_code,422)
        name=client.post(endpoint,files={'file':('private.png',png)}).raise_for_status().json()[0]
        self.assertEqual(client.get(endpoint+'/'+name).content,png)
        packet=client.post(base+'/assign',json={'reviewer':'reader'}).raise_for_status().content
        restored=client.post('/api/restore',files={'file':('test.brtask',packet)}).raise_for_status().json()
        root='/api/projects/'+restored['id']+'/tasks'
        target=client.get(root).json()[0]
        self.assertEqual(client.get(root+'/'+target['id']+'/images/'+name).content,png)
        self.assertEqual(client.get(root+'/'+row['id']+'/images/'+name).status_code,404)
