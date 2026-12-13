"""Smoke-test the built portable app without opening a browser or touching the user's data."""
import os
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import httpx

binary=Path('release')/('BioReview.exe' if os.name=='nt' else 'BioReview')
@contextmanager
def launch(binary):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    with tempfile.TemporaryDirectory() as folder:
        proc=subprocess.Popen([str(binary.resolve()),'--no-browser'],env=dict(os.environ,
            BIOREVIEW_DATA=str(Path(folder)/'data'),BIOREVIEW_PORT=str(port)),creationflags=getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=20) as c:
                for _ in range(120):
                    if proc.poll() is not None: raise RuntimeError('Launcher failed')
                    try:
                        version=c.get('/api/version').raise_for_status().json()
                        break
                    except httpx.ConnectError: time.sleep(.25)
                else: raise TimeoutError()
                assert version['portable'] and 'BioReview' in c.get('/').text
                yield c,version
        finally:
            if proc.poll() is None:
                if os.name=='nt':
                    subprocess.run(['taskkill','/T','/PID',str(proc.pid),'/F'],check=False)
                else: proc.terminate()
                proc.wait(timeout=15)

with launch(binary) as (c,version):
    print(version)
    starter,=c.get('/api/projects').json()
    assert (starter['demo'],starter['total'],starter['completed'])==('starter',6,4)
    assert c.get('/backgrounds/moonlit-rooftop.jpg').headers['content-type']=='image/jpeg'
    assert c.get('/api/import-template/xlsx').content[:2]==b'PK'
    assert c.post('/api/demo/evidence').is_success
    p=c.post('/api/projects',json={'name':'test'}).json()
    url='/api/projects/'+p['id']
    v=c.post(url+'/preview',files={'file':('q.csv',b'sample_id,question,response\n1,What is this example?,This is a demo answer.')}).raise_for_status().json()
    c.post(url+'/import',json={'token':v['token'],'mapping':v['mapping']}).raise_for_status()
    task=c.get(url+'/tasks').json()[0]
    translation=c.post(url+'/tasks/'+task['id']+'/translate',json={'scope':'source'})
    assert translation.is_success,translation.text
    print('PASS: no-install launcher, isolated data, workbook, example, import, CPU translation')
    password='test-only-password'
    encrypted=c.post(url+'/backup',json=dict(password=password)).raise_for_status().content
    c.post('/api/restore',data=dict(password=password),files={'file':('test.bioreview',encrypted)}).raise_for_status()
    c.patch(url,json={'metrics':p['metrics'][:1]}).raise_for_status()
    packet=c.post(url+'/assign',json={'reviewer':'Test1'}).raise_for_status().content
    slim=binary.with_name('BioReview-Reviewer'+binary.suffix)
    with launch(slim) as (reviewer,info):
        assert info['reviewer'] and not version['reviewer']
        practice,=reviewer.get('/api/projects').json()
        assert practice['demo']=='starter' and practice['completed']==4
        assert reviewer.get('/api/projects/'+practice['id']+'/comparison').status_code==403
        assert reviewer.get('/api/settings').status_code==403
        assert reviewer.post('/api/projects',json={'name':'no'}).status_code==403
        assert not reviewer.post('/api/restore',data=dict(password=password),files={'file':('test.bioreview',encrypted)}).is_success
        project=reviewer.post('/api/restore',files={'file':('test.brtask',packet)}).raise_for_status().json()
        path='/api/projects/'+project['id']
        t=reviewer.get(path+'/tasks').raise_for_status().json()[0]
        body=dict(ratings={p['metrics'][0]['id']:dict(value='4',reason='test')},status='completed',seconds=10,
                  flag=False,notes='',annotations=[])
        reviewer.put(path+'/tasks/'+t['id']+'/review',json=body).raise_for_status()
        for route in ('progress','return'):
            output=reviewer.get(path+'/'+route).raise_for_status().content
            c.post(url+'/merge',files={'file':('test',output)}).raise_for_status()
    c.post(url+'/reveal',json=dict(name='test')).raise_for_status()
    assert c.get(url+'/comparison').raise_for_status().json()['stats'][0]['mean']==4
    assert c.get(url+'/comparison?excel=true').raise_for_status().content.startswith(b'PK')
    print('PASS: encrypted backup and recovery, full to reviewer exchange, unblinding, comparison workbook')
