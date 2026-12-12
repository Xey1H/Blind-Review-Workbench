"""Portable local-only launcher. Console lifetime is the server lifetime."""
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import webbrowser


def main():
    from backend.version import VERSION, REVIEWER
    if sys.platform=='win32':
        home=Path(os.environ['LOCALAPPDATA'])/'BioReview'
    elif sys.platform=='darwin':
        home=Path.home()/'Library'/'Application Support'/'BioReview'
    else:
        home=Path.home()/'.local'/'share'/'BioReview'
    if REVIEWER: home=home/'Reviewer'
    os.environ.setdefault('BIOREVIEW_DATA',str(home/'data'))
    updates=Path(os.environ['BIOREVIEW_DATA']).parent/'updates'
    os.environ['BIOREVIEW_UPDATES']=str(updates)
    marker=updates/'current.json'
    if marker.exists() and '--original' not in sys.argv:
        rec=json.loads(marker.read_text())
        if tuple(map(int,rec['version'].split('.')))>tuple(map(int,VERSION.split('.'))):
            binary=updates/rec['name']
            if (binary.resolve().parent==updates.resolve() and binary.is_file()
                    and hashlib.sha256(binary.read_bytes()).hexdigest()==rec['sha256']):
                env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1')
                subprocess.Popen([str(binary),*sys.argv[1:]],env=env)
                return
    import uvicorn
    from backend.main import app
    port=int(os.environ.get('BIOREVIEW_PORT','8766' if REVIEWER else '8765'))
    url=f'http://127.0.0.1:{port}/'
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1',port))
        except OSError:
            import httpx
            try:
                if httpx.get(url+'api/version',timeout=2,trust_env=False).json()['version']:
                    webbrowser.open(url)
                    return
            except Exception: pass
            print('Local port in use:',port)
            return
        if '--no-browser' not in sys.argv:
            threading.Timer(1.0,webbrowser.open,args=[url]).start()
        print('BioReview',VERSION,url,'Keep this window open. Ctrl+C to stop.',flush=True)
        cfg=uvicorn.Config(app,host='127.0.0.1',port=port,loop='asyncio',http='h11',ws='none',access_log=False)
        uvicorn.Server(cfg).run(sockets=[sock])


if __name__=='__main__':
    multiprocessing.freeze_support()
    main()
