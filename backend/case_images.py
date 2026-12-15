import re
import struct
import zlib
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from .storage import DATA, conn, dump, project, task, uid, conflict

router=APIRouter(prefix='/api/projects')
IMAGE=re.compile(r'[0-9a-f]{32}\.png')

def clean_png(data):
    if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError()
    output=bytearray(data[:8])
    cursor=8
    pixels=False
    while cursor+12<=len(data):
        size,tag=struct.unpack_from('>I4s',data,cursor)
        end=cursor+size+12
        if end>len(data) or zlib.crc32(data[cursor+4:end-4])!=int.from_bytes(data[end-4:end],'big'): raise ValueError()
        if cursor==8:
            if tag!=b'IHDR' or size!=13: raise ValueError()
            width,height=struct.unpack_from('>II',data,cursor+8)
            if not 0<width*height<=40000000: raise ValueError()
        elif tag==b'IHDR': raise ValueError()
        if tag==b'IDAT': pixels=True
        if tag in (b'IHDR',b'IDAT',b'PLTE',b'tRNS',b'IEND'): output.extend(data[cursor:end])
        if tag==b'IEND' and pixels and not size: return bytes(output)
        cursor=end
    raise ValueError()

def image_names(rows):
    names=set()
    for row in rows:
        for name in row.get('images',[]):
            if not isinstance(name,str) or not IMAGE.fullmatch(name): raise ValueError()
            names.add(name)
    return names

def image_files(pid,rows):
    return {name:(DATA/pid/name).read_bytes() for name in image_names(rows)}

@router.post('/{pid}/tasks/{tid}/images')
async def upload_image(pid:str,tid:str,file:UploadFile):
    data=await file.read(16*1024*1024+1)
    if len(data)>16*1024*1024: raise HTTPException(413,'16 MB')
    try: data=clean_png(data)
    except ValueError as exc: raise HTTPException(422,'无效 PNG / Invalid PNG') from exc
    with conn() as db:
        db.execute('BEGIN IMMEDIATE')
        record=project(pid)
        row=task(pid,tid)
        if record.get('assignment') or record.get('locked') or record.get('revealed_at') or len(row.get('images',[]))>=16: conflict()
        name=uid()+'.png'
        folder=DATA/pid
        folder.mkdir(exist_ok=True)
        (folder/name).write_bytes(data)
        row.setdefault('images',[]).append(name)
        record.setdefault('case_images',[]).append(name)
        db.execute('UPDATE projects SET body=? WHERE id=?',(dump(record),pid))
        db.execute('UPDATE tasks SET body=? WHERE id=? AND project_id=?',(dump(row),tid,pid))
    return row['images']

@router.get('/{pid}/tasks/{tid}/images/{name}')
def get_image(pid:str,tid:str,name:str):
    project(pid)
    if not IMAGE.fullmatch(name) or name not in task(pid,tid).get('images',[]): raise HTTPException(404)
    return FileResponse(DATA/pid/name,media_type='image/png',headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})
