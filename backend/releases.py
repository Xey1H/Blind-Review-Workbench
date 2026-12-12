"""Offline, locally signed upgrades. No background network checks or remote execution."""
import hashlib
import json
import os
import platform
import re
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import APIRouter, HTTPException, UploadFile
from .version import VERSION, REVIEWER

router = APIRouter(prefix='/api')
ROOT = Path(__file__).resolve().parents[1]
TARGET = f'{platform.system()}-{platform.machine()}' + ('-reviewer' if REVIEWER else '')
PUBLIC = ROOT/'release.pub'


def check_package(data, key, current=VERSION):
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(data[:64],data[64:])
        meta,body=data[64:].split(b'\n',1)
        record=json.loads(meta)
        version=record['version']
        if record['target']!=TARGET or not re.fullmatch(r'\d+\.\d+\.\d+',version) or not body:
            raise ValueError()
        if tuple(map(int,version.split('.'))) <= tuple(map(int,current.split('.'))):
            raise HTTPException(409,'更新包版本必须高于当前版本')
        return version,body
    except HTTPException: raise
    except Exception as exc:
        raise HTTPException(422,'签名不匹配、文件损坏或更新包平台不符') from exc


@router.get('/version')
def version():
    return dict(version=VERSION,reviewer=REVIEWER,portable=bool(getattr(sys,'frozen',False) and PUBLIC.exists()),target=TARGET)


@router.post('/update')
def update(file:UploadFile):
    if not version()['portable']: raise HTTPException(409,'离线升级仅用于免安装版')
    data=file.file.read(384*1024**2)
    number,binary=check_package(data,PUBLIC.read_bytes())
    folder=Path(os.environ['BIOREVIEW_UPDATES'])
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/('BioReview-'+number+('.exe' if os.name=='nt' else ''))
    temp=target.with_suffix('.part')
    temp.write_bytes(binary)
    temp.chmod(0o700)
    temp.replace(target)
    info=folder/'current.tmp'
    info.write_text(json.dumps(dict(version=number,name=target.name,sha256=hashlib.sha256(binary).hexdigest())))
    info.replace(folder/'current.json')
    return {'version':number}
