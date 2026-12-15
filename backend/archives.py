"""Portable projects and offline exchange. Never extract arbitrary ZIP paths."""
import hashlib
import io
import json
import re
import shutil
import zipfile
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response
from .case_images import image_names
from .storage import DATA, conn, dump, now, uid, anonymize_legacy

LIMIT = 256 * 1024 * 1024
KEY = re.compile('[0-9a-f]{32}')
FILE = re.compile(r'[0-9a-f]{32}\.(?:pdf|docx|md|jpg|jpeg|webp|png|raw|meta)')
VERSION = 1


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(kind, body, files=None):
    entries = {'record.json':dump(body).encode(), **(files or {})}
    if sum(map(len,entries.values())) > LIMIT:
        raise HTTPException(413,'项目超过 256 MB，请关闭服务后备份整个数据目录')
    manifest = dict(version=VERSION,kind=kind,checksums={k:digest(v) for k,v in entries.items()})
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json', dump(manifest))
        for name, data in entries.items():
            z.writestr(name, data)
    return out.getvalue()


def download(data, name):
    return Response(data,media_type='application/octet-stream',headers={
        'Content-Disposition':f'attachment; filename="{name}"','Cache-Control':'no-store'})


def decode(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if len(set(names)) != len(names) or len(names)>10002 or sum(x.file_size for x in z.infolist())>LIMIT+2**22:
                raise ValueError()
            if any(n not in ('record.json','manifest.json') and not FILE.fullmatch(n) for n in names):
                raise ValueError()
            manifest = json.loads(z.read('manifest.json'))
            if manifest['version'] != VERSION:
                raise HTTPException(422,'不支持此文件版本')
            entries = {n:z.read(n) for n in names if n!='manifest.json'}
            if {n:digest(v) for n,v in entries.items()} != manifest['checksums']:
                raise ValueError()
            record = json.loads(entries.pop('record.json'))
            if not isinstance(record,dict): raise ValueError()
            return manifest['kind'],record,entries
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422,'文件损坏、校验失败或格式不符。科研 ZIP 不能作为项目备份导入。') from exc


def required_files(p):
    paths = image_names([{'images':p.get('case_images',[])}])
    for item in p.get('imports',[]):
        token = item['token']
        if not KEY.fullmatch(token): raise ValueError()
        paths.update([token+'.raw',token+'.meta'])
    for item in p.get('attachments',[]):
        name = item['file']
        if not FILE.fullmatch(name) or Path(name).suffix not in ('.pdf','.docx','.md','.jpg','.jpeg','.png','.webp'): raise ValueError()
        paths.add(name)
    return paths


def record(pid):
    with conn() as db:
        db.execute('BEGIN')
        stored = db.execute('SELECT body FROM projects WHERE id=?',(pid,)).fetchone()
        if not stored: raise HTTPException(404,'项目不存在')
        p = json.loads(stored[0])
        if p.get('deleted_at'): raise HTTPException(404,'项目已移入回收站')
        rows = [json.loads(r[0]) for r in db.execute('SELECT body FROM tasks WHERE project_id=? ORDER BY rowid',(pid,))]
        logs = [dict(r) for r in db.execute('SELECT at,action,body FROM audit WHERE project_id=? ORDER BY id',(pid,))]
        packs = [dict(r) for r in db.execute('SELECT code,reviewer,digest,result FROM packages WHERE project_id=?',(pid,))]
    return dict(project=p,tasks=rows,audit=logs,packages=packs)


def backup(pid):
    snapshot = record(pid)
    try:
        files = {n:(DATA/pid/n).read_bytes() for n in required_files(snapshot['project'])}
    except OSError as e:
        raise HTTPException(409,'部分原件或附件缺失，无法生成完整备份') from e
    return encode('backup',snapshot,files)


def checkpoint(pid):
    folder = DATA/pid/'snapshots'
    data = backup(pid)
    folder.mkdir(parents=True,exist_ok=True)
    name = uid()
    tmp = folder/(name+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(folder/(name+'.bioreview'))
    for old in sorted(folder.glob('*.bioreview'),key=lambda f:f.stat().st_mtime,reverse=True)[5:]:
        old.unlink()


def validate_snapshot(snapshot, files):
    p, rows = snapshot['project'], snapshot['tasks']
    if not isinstance(rows,list) or not isinstance(p['version'],int) or not KEY.fullmatch(p['reviewer_key']):
        raise ValueError()
    if not p['reviewer_id'].strip() or not isinstance(p['position'],int) or not isinstance(p['locked'],bool):
        raise ValueError()
    if p.get('mode') not in ('strict','assisted','independent') or not isinstance(p['attachments'],list):
        raise ValueError()
    if not p['name'].strip() or not p['metrics'] or required_files(p)!=set(files):
        raise ValueError()
    if not image_names(rows).issubset(files): raise ValueError()
    for m in p['metrics']:
        if not m['id'] or not m['name'] or not m['scheme']['kind']: raise ValueError()
    if any(not re.match(r'^https?://',b['url'],re.I) for b in p.get('bookmarks',[])):
        raise ValueError()
    if len({t['id'] for t in rows})!=len(rows): raise ValueError()
    for t in rows:
        if not all(isinstance(t[k],str) and t[k] for k in ('sample_id','response_id','question','response')):
            raise ValueError()
        if not isinstance(t['review'],dict) or not isinstance(t['revisions'],list) or not isinstance(t['ai_records'],list):
            raise ValueError()
    if len({row.get('code',row['id']) for row in rows})!=len(rows): raise ValueError()
    for name,content in files.items():
        if name.endswith('.meta'):
            original = json.loads(content)['filename']
            if not original or Path(original).name!=original or ':' in original or original in ('.','..'):
                raise ValueError()


def install(snapshot, files, operation):
    """Restore as a separate project, retaining stable task codes for outstanding assignments."""
    validate_snapshot(snapshot,files)
    p,rows=snapshot['project'],snapshot['tasks']
    for row in rows:
        anonymize_legacy(row)
        row.setdefault('code',row['id'])
        row['id']=uid()
    pid = uid()
    p.update(id=pid,updated_at=now())
    p.pop('deleted_at',None)
    folder = DATA/pid
    folder.mkdir()
    try:
        for name,content in files.items():
            (folder/name).write_bytes(content)
        with conn() as db:
            db.execute('INSERT INTO projects VALUES(?,?)',(pid,dump(p)))
            db.executemany('INSERT INTO tasks VALUES(?,?,?)',[(t['id'],pid,dump(t)) for t in rows])
            for r in snapshot.get('audit',[]):
                db.execute('INSERT INTO audit(project_id,at,action,body) VALUES(?,?,?,?)',(pid,r['at'],r['action'],r['body']))
            for r in snapshot.get('packages',[]):
                db.execute('INSERT INTO packages VALUES(?,?,?,?,?)',(pid,r['code'],r['reviewer'],r['digest'],r['result']))
            db.execute('INSERT INTO audit(project_id,at,action,body) VALUES(?,?,?,?)',(pid,now(),operation,'{}'))
    except Exception:
        shutil.rmtree(folder)
        raise
    return {'id':pid,'count':len(rows)}
