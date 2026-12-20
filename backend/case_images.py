import json
import re
import stat
import struct
import zipfile
import zlib
from collections import defaultdict
from pathlib import PurePosixPath
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from .storage import DATA, conn, dump, project, task, uid, conflict

router=APIRouter(prefix='/api/projects')
IMAGE=re.compile(r'[0-9a-f]{32}\.(?:png|jpg|webp)')
MEDIA_TYPES={'png':'image/png','jpg':'image/jpeg','webp':'image/webp'}
IMAGE_COLUMNS={'images','image','image_file','影像','病例图'}
ZIP_LIMIT=100*1024*1024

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

def clean_jpeg(data):
    if not data.startswith(b'\xff\xd8'): raise ValueError()
    output=bytearray(data[:2])
    cursor=2
    frame=scan=False
    sof={0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf}
    while cursor<len(data):
        if data[cursor]!=0xff: raise ValueError()
        start=cursor
        while cursor<len(data) and data[cursor]==0xff:
            cursor+=1
        if cursor==len(data): raise ValueError()
        marker=data[cursor]
        cursor+=1
        if marker==0xd9:
            if not frame or not scan: raise ValueError()
            return bytes(output)+b'\xff\xd9'
        if marker==0 or 0xd0<=marker<=0xd8: raise ValueError()
        if marker==1:  # TEM is a standalone marker.
            output.extend(data[start:cursor])
            continue
        if cursor+2>len(data): raise ValueError()
        size=int.from_bytes(data[cursor:cursor+2],'big')
        end=cursor+size
        if size<2 or end>len(data): raise ValueError()
        if marker in sof:
            if size<11 or size!=8+3*data[cursor+7]: raise ValueError()
            height,width=struct.unpack_from('>HH',data,cursor+3)
            if not 0<width*height<=40000000: raise ValueError()
            frame=True
        # Retain JFIF and Adobe color markers; discard other APP and comment segments.
        if not (0xe1<=marker<=0xed or marker in (0xef,0xfe)):
            output.extend(data[start:end])
        if marker==0xda and (not frame or size<8 or size!=6+2*data[cursor+2]): raise ValueError()
        cursor=end
        if marker==0xda:
            scan=True
            # Entropy-coded data may contain stuffed FF bytes and restart markers.
            start=cursor
            while True:
                cursor=data.find(b'\xff',cursor)
                if cursor<0: raise ValueError()
                following=cursor+1
                while following<len(data) and data[following]==0xff:
                    following+=1
                if following==len(data): raise ValueError()
                if data[following]!=0 and not 0xd0<=data[following]<=0xd7:
                    break
                cursor=following+1
            output.extend(data[start:cursor])
    raise ValueError()

def clean_webp(data):
    if len(data)<12 or data[:4]!=b'RIFF' or data[8:12]!=b'WEBP': raise ValueError()
    if int.from_bytes(data[4:8],'little')!=len(data)-8: raise ValueError()
    output=bytearray(data[:12])
    cursor=12
    pixels=False
    while cursor<len(data):
        if cursor+8>len(data): raise ValueError()
        tag,size=struct.unpack_from('<4sI',data,cursor)
        end=cursor+8+size
        next_chunk=end+(size%2)
        if next_chunk>len(data): raise ValueError()
        if tag not in (b'EXIF',b'XMP '):
            chunk=bytearray(data[cursor:end])
            if tag==b'VP8X':
                if size!=10: raise ValueError()
                chunk[8]&=~0x0c  # Clear the EXIF and XMP feature flags.
            output.extend(chunk)
            if size%2: output.append(0)
            if tag in (b'VP8 ',b'VP8L',b'ANMF') and size: pixels=True
        cursor=next_chunk
    if not pixels: raise ValueError()
    struct.pack_into('<I',output,4,len(output)-8)
    return bytes(output)

def clean_image(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return 'png',clean_png(data)
    if data.startswith(b'\xff\xd8'): return 'jpg',clean_jpeg(data)
    if data.startswith(b'RIFF'): return 'webp',clean_webp(data)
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

def check_unlocked(record):
    if record.get('assignment') or record.get('locked') or record.get('revealed_at'): conflict()

def attach_image(folder, ext, data, record, rows, written):
    folder.mkdir(exist_ok=True)
    name=uid()+'.'+ext
    path=folder/name
    written.append(path)
    path.write_bytes(data)
    record.setdefault('case_images',[]).append(name)
    for row in rows:
        row.setdefault('images',[]).append(name)

@router.post('/{pid}/tasks/{tid}/images')
async def upload_image(pid:str,tid:str,file:UploadFile):
    data=await file.read(16*1024*1024+1)
    if len(data)>16*1024*1024: raise HTTPException(413,'16 MB')
    try: ext,data=clean_image(data)
    except ValueError as exc: raise HTTPException(422,'无效影像 / Invalid PNG, JPEG or WebP') from exc
    check_unlocked(project(pid))
    written=[]
    try:
        with conn() as db:
            db.execute('BEGIN IMMEDIATE')
            record=project(pid)
            row=task(pid,tid)
            check_unlocked(record)
            if len(row.get('images',[]))>=16: conflict()
            attach_image(DATA/pid,ext,data,record,[row],written)
            db.execute('UPDATE projects SET body=? WHERE id=?',(dump(record),pid))
            db.execute('UPDATE tasks SET body=? WHERE id=? AND project_id=?',(dump(row),tid,pid))
    except Exception:
        for path in written: path.unlink(missing_ok=True)
        raise
    return row['images']

def zip_image_path(info):
    name=info.orig_filename.replace('\\','/')
    parts=name.split('/')
    if (info.is_dir() or not parts[-1] or name.startswith('/') or ':' in name or '\0' in name
            or '..' in parts or any(part.casefold()=='__macosx' for part in parts)
            or stat.S_ISLNK(info.external_attr>>16)):
        return None
    path=PurePosixPath(name)
    if path.suffix.lower() in ('.png','.jpg','.jpeg','.webp'): return path
    return None

def zip_images(file):
    if PurePosixPath(file.filename or '').suffix.lower()!='.zip':
        raise HTTPException(422,'请选择 ZIP 文件 / Select a ZIP file')
    file.file.seek(0,2)
    if file.file.tell()>ZIP_LIMIT: raise HTTPException(413,'100 MB')
    images=[]
    try:
        with zipfile.ZipFile(file.file) as archive:
            entries=[(info,path) for info in archive.infolist() if (path:=zip_image_path(info)) is not None]
            if len(entries)>500: raise HTTPException(413,'最多 500 张影像 / At most 500 images')
            if sum(info.file_size for info,_ in entries)>ZIP_LIMIT:
                raise HTTPException(413,'解压后影像超过 100 MB / Uncompressed images exceed 100 MB')
            for info,path in entries:
                data=archive.read(info)
                try: cleaned=clean_image(data)
                except ValueError: cleaned=None
                images.append((path,cleaned))
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,OSError,EOFError,ValueError,zlib.error) as exc:
        raise HTTPException(422,'无效 ZIP / Invalid ZIP') from exc
    return images

def image_references(rows):
    names=defaultdict(set)
    basenames=defaultdict(set)
    samples=defaultdict(set)
    for row in rows:
        tid=row['id']
        samples[row['sample_id']].add(tid)
        for key,value in (row.get('raw') or {}).items():
            if key.strip().casefold() not in IMAGE_COLUMNS: continue
            for entry in value if isinstance(value,list) else [value]:
                for name in re.split(r'[,;，；]',str(entry or '')):
                    name=name.strip().strip('"\'').replace('\\','/').casefold()
                    if name:
                        path=PurePosixPath(name)
                        names[path.as_posix()].add(tid)
                        basenames[path.name].add(tid)
    return names,basenames,samples

def match_image(path,names,basenames,samples):
    filename=path.name.casefold()
    stem=path.stem
    explicit=set()
    for reference in (path.as_posix(),path.with_suffix('').as_posix(),filename,stem):
        explicit.update(names.get(reference.casefold(),set()))
    if not explicit:
        explicit=basenames.get(filename,set()) | basenames.get(stem.casefold(),set())
    if explicit: return explicit
    if stem in samples: return samples[stem]
    # Prefer the longest matching sample ID when one ID prefixes another.
    for separator in reversed(list(re.finditer(r'[_\- ]',stem))):
        if stem[:separator.start()] in samples: return samples[stem[:separator.start()]]
    return set()

@router.post('/{pid}/images-zip')
def upload_images_zip(pid:str,file:UploadFile):
    check_unlocked(project(pid))
    images=zip_images(file)
    written=[]
    matched=set()
    unmatched=[]
    try:
        with conn() as db:
            db.execute('BEGIN IMMEDIATE')
            record=project(pid)
            check_unlocked(record)
            rows={row['id']:row for row in (json.loads(r[0]) for r in db.execute(
                'SELECT body FROM tasks WHERE project_id=?',(pid,)))
                if not (row.get('locked') or row.get('human_locked') or row.get('revised_review'))}
            names,basenames,samples=image_references(rows.values())
            for path,cleaned in images:
                targets=[rows[tid] for tid in match_image(path,names,basenames,samples) if len(rows[tid].get('images',[]))<16]
                if not targets or cleaned is None:
                    unmatched.append(path.as_posix())
                    continue
                ext,data=cleaned
                attach_image(DATA/pid,ext,data,record,targets,written)
                matched.update(row['id'] for row in targets)
            if matched:
                db.execute('UPDATE projects SET body=? WHERE id=?',(dump(record),pid))
                db.executemany('UPDATE tasks SET body=? WHERE id=? AND project_id=?',
                               [(dump(rows[tid]),tid,pid) for tid in matched])
    except Exception:
        for path in written: path.unlink(missing_ok=True)
        raise
    return {'matched_tasks':len(matched),'attached_images':len(written),'unmatched':unmatched}

@router.get('/{pid}/tasks/{tid}/images/{name}')
def get_image(pid:str,tid:str,name:str):
    project(pid)
    if not IMAGE.fullmatch(name) or name not in task(pid,tid).get('images',[]): raise HTTPException(404)
    return FileResponse(DATA/pid/name,media_type=MEDIA_TYPES[name.rsplit('.',1)[1]],headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})
