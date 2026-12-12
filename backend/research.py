"""Offline project lifecycle, distribution, adjudication and release."""
import json
import random
import re
import shutil
import sqlite3

from fastapi import APIRouter, HTTPException, UploadFile

from .agreement import summarize
from .archives import KEY, LIMIT, backup, checkpoint, decode, digest, download, encode, install
from .bookmarks import default_bookmarks, BOOKMARKS_VERSION
from .materials import MATERIAL
from .storage import (DATA, audit, conn, dump, editable, effective, now, pending, project,
                      save_project, tasks, uid, validate_ratings)

router = APIRouter(prefix='/api')


def require(ok, message):
    if not ok: raise HTTPException(409,message)


def owner(pid):
    p = project(pid)
    require(not p.get('assignment'),'分发的任务包不包含研究方权限')
    return p


def packages(pid):
    with conn() as db:
        return [dict(r) for r in db.execute('SELECT * FROM packages WHERE project_id=? ORDER BY rowid',(pid,))]


@router.get('/trash')
def trash():
    with conn() as db:
        return [dict(id=p['id'],name=p['name'],deleted_at=p['deleted_at'])
                for p in (json.loads(r[0]) for r in db.execute('SELECT body FROM projects')) if p.get('deleted_at')]


@router.post('/trash/{pid}')
def manage_trash(pid:str, body:dict):
    with conn() as db:
        row = db.execute('SELECT body FROM projects WHERE id=?',(pid,)).fetchone()
        require(row and KEY.fullmatch(pid),'项目不存在')
        p = json.loads(row[0])
        require(p.get('deleted_at'),'项目未在回收站')
        if body.get('purge'):
            require(body.get('name')==p['name'],'请输入完整项目名称')
            folder = DATA/pid
            require(folder.resolve().parent==DATA.resolve() and folder.resolve().name==pid,'项目目录无效')
            if folder.exists(): shutil.rmtree(folder)
            db.execute('DELETE FROM audit WHERE project_id=?',(pid,))
            db.execute('DELETE FROM projects WHERE id=?',(pid,))
        else:
            del p['deleted_at']
            db.execute('UPDATE projects SET body=? WHERE id=?',(dump(p),pid))
    if not body.get('purge'): audit(pid,'restore_trash')
    return {'ok':True}


@router.get('/projects/{pid}/backup')
def archive(pid:str):
    project(pid)
    return download(backup(pid),f'BioReview-{pid[:8]}.bioreview')


@router.get('/projects/{pid}/snapshots')
def snapshots(pid:str):
    project(pid)
    return sorted([dict(id=f.stem,time=f.stat().st_mtime,size=f.stat().st_size)
                   for f in (DATA/pid/'snapshots').glob('*.bioreview')],key=lambda x:-x['time'])


@router.post('/projects/{pid}/snapshots')
def snapshot(pid:str):
    project(pid)
    checkpoint(pid)
    return snapshots(pid)


@router.post('/projects/{pid}/snapshots/{key}')
def recover(pid:str,key:str):
    project(pid)
    require(KEY.fullmatch(key),'无效备份编号')
    file = DATA/pid/'snapshots'/(key+'.bioreview')
    require(file.is_file(),'该快照已过期')
    return restore(file.read_bytes())


def restore(data):
    kind, record, files = decode(data)
    try:
        if kind=='backup':
            record['project']['name'] += ' · 恢复'
            return install(record,files,'restore_backup')
        require(kind=='assignment','请在原项目的多人评审页合并结果包')
        reviewer = record['reviewer']
        require(KEY.fullmatch(record['code']) and reviewer.strip() and record['tasks'],'任务信息不完整')
        p = dict(name='独立评审 · '+reviewer,description='',reviewer_id=reviewer,reviewer_key=record['code'],
                 assignment=dict(code=record['code'],digest=digest(dump(record).encode()),reviewer=reviewer),
                 metrics=record['metrics'],version=record['version'],mode='strict',locked=True,position=0,
                 created_at=now(),attachments=[],bookmarks=default_bookmarks(),bookmarks_version=BOOKMARKS_VERSION)
        rows = [{**t,'id':t['code'],'raw':{},'review':{},'revisions':[],'ai_records':[]} for t in record['tasks']]
        return install(dict(project=p,tasks=rows),{},'open_assignment')
    except (TypeError,ValueError,KeyError,AttributeError,sqlite3.IntegrityError) as e:
        raise HTTPException(422,'项目内容不完整，未写入任何项目') from e


@router.post('/restore')
def upload(file:UploadFile):
    return restore(file.file.read(LIMIT+2**23))


@router.post('/projects/{pid}/copy')
def copy_project(pid:str, body:dict):
    p = owner(pid)
    mode = body.get('mode')
    require(mode in ('template','materials','pilot'),'请选择复制范围')
    rows = tasks(pid) if mode!='template' else []
    if mode=='pilot':
        n = body.get('count')
        require(isinstance(n,int) and 0<n<=len(rows),'请填写有效的抽样数量')
        rows = random.SystemRandom().sample(rows,n)
    new = {k:p[k] for k in ('name','metrics','reviewer_id','reviewer_key','bookmarks','bookmarks_version')}
    new.update(name=p['name']+(' · 预评审' if mode=='pilot' else ' · 副本'),mode='strict',version=1,
               description='',created_at=now(),position=0,attachments=[],locked=False,pilot=mode=='pilot')
    clean = []
    for t in rows:
        material = {k:t[k] for k in (*MATERIAL,'sample_id','response_id','source_answer','source_answer_b','source_id','raw') if k in t}
        clean.append(dict(**material,id=uid(),review={},revisions=[],ai_records=[]))
    return install(dict(project=new,tasks=clean),{},'copy_'+mode)


@router.post('/projects/{pid}/undo-import')
def undo(pid:str, body:dict):
    p = owner(pid)
    require(not p['locked'] and p.get('imports'),'没有可撤销的导入批次')
    batch = p['imports'][-1]
    require(batch['token']==body.get('token'),'导入批次已变更，请刷新')
    rows = [t for t in tasks(pid) if t.get('source_token')==batch['token']]
    require(not any(t.get('review') for t in rows),'此批次已有草稿，不能撤销')
    checkpoint(pid)
    p['imports'].pop()
    p['position']=0
    with conn() as db:
        db.executemany('DELETE FROM tasks WHERE project_id=? AND id=?',[(pid,t['id']) for t in rows])
        db.execute('UPDATE projects SET body=? WHERE id=?',(dump(p),pid))
    audit(pid,'undo_import',batch['token'])
    return {'count':len(rows)}


def assignment(p, rows, code, reviewer):
    # No source IDs, original column names, reviewer notes or existing scores.
    samples = {}
    output = []
    for t in rows:
        sid = samples.setdefault(t['sample_id'],f'S{len(samples)+1:05}')
        entry = {k:t[k] for k in MATERIAL if k in t}
        entry.update(code=t.get('code',t['id']),sample_id=sid,response_id=f'R{len(output)+1:04}')
        output.append(entry)
    return dict(code=code,reviewer=reviewer,metrics=p['metrics'],version=p['version'],tasks=output)


@router.post('/projects/{pid}/assign')
def distribute(pid:str, body:dict):
    p = owner(pid)
    editable(p)
    rows = tasks(pid)
    name = str(body.get('reviewer','')).strip()
    require(rows and re.fullmatch(r'[\w.-]{1,48}',name),'请先导入材料，编号限 1–48 个字母、数字、汉字、点、下划线或短横线')
    packs = packages(pid)
    old = next((x for x in packs if x['reviewer']==name),None)
    require(not old or not old['result'],'该编号已回收评分')
    require(not p.get('decisions'),'已开始仲裁，不能继续分发')
    code = old['code'] if old else uid()
    data = assignment(p,rows,code,name)
    checksum = digest(dump(data).encode())
    out = encode('assignment',data)
    if old:
        require(checksum==old['digest'],'材料或量表已变化')
    else:
        if not packs: checkpoint(pid)
        p['locked']=True
        with conn() as db:
            db.execute('INSERT INTO packages VALUES(?,?,?,?,NULL)',(pid,code,name,checksum))
            db.execute('UPDATE projects SET body=? WHERE id=?',(dump(p),pid))
        audit(pid,'issue',{'reviewer':name})
    return download(out,'assignment-'+code[:8]+'.brtask')


@router.post('/projects/{pid}/withdraw')
def withdraw(pid:str,body:dict):
    p = owner(pid)
    editable(p)
    name = body.get('reviewer')
    with conn() as db:
        changed = db.execute('DELETE FROM packages WHERE project_id=? AND reviewer=? AND result IS NULL',
                             (pid,name)).rowcount
        require(changed,'仅可撤回尚未合并的任务包')
    audit(pid,'withdraw',name)
    return {'ok':True}


@router.get('/projects/{pid}/return')
def return_results(pid:str):
    p = project(pid)
    require(p.get('assignment'),'请从分发任务项目导出回传包')
    data = dict(p['assignment'])
    data['scores'] = {}
    for t in tasks(pid):
        require(effective(t).get('status')=='completed' and not pending(t),'请先完成所有评分并处理待复核标记')
        data['scores'][t['code']] = effective(t)
    return download(encode('result',data),'results-'+data['code'][:8]+'.brresult')


@router.post('/projects/{pid}/merge')
def merge(pid:str,file:UploadFile):
    p = owner(pid)
    editable(p)
    kind, result, files = decode(file.file.read(LIMIT+2**23))
    require(kind=='result' and not files,'请选择回传的 .brresult 文件')
    pack = next((x for x in packages(pid) if x['code']==result.get('code')),None)
    require(pack and all(pack[k]==result.get(k) for k in ('reviewer','digest')),'项目、评审者或量表不匹配')
    require(not pack['result'],'该评审者的结果已经合并')
    scores = result.get('scores')
    require(isinstance(scores,dict) and set(scores)=={t.get('code',t['id']) for t in tasks(pid)},'任务清单不匹配')
    for r in scores.values():
        require(isinstance(r,dict) and isinstance(r.get('ratings'),dict) and r.get('status')=='completed' and r.get('reviewer_key')==pack['code']
                and r.get('reviewer_id')==pack['reviewer'] and not r.get('flag'),'评分状态或评审者身份异常')
        validate_ratings(p,r.get('ratings'),True)
    checkpoint(pid)
    with conn() as db:
        changed = db.execute('UPDATE packages SET result=? WHERE project_id=? AND code=? AND result IS NULL',
                             (dump(result),pid,pack['code'])).rowcount
        require(changed,'请勿重复合并')
    audit(pid,'merge',pack['reviewer'])
    return {'reviewer':pack['reviewer']}


def report(pid):
    p = owner(pid)
    packs = packages(pid)
    results = [json.loads(r['result']) for r in packs if r['result']]
    data = summarize(p,tasks(pid),results)
    data['reviewers'] = [r['reviewer'] for r in results]
    data['issued'] = [dict(name=r['reviewer'],received=bool(r['result'])) for r in packs]
    return data


@router.get('/projects/{pid}/team')
def team(pid:str):
    data = report(pid)
    data.pop('details')
    data.pop('adopted')
    return data


@router.post('/projects/{pid}/decision')
def decide(pid:str,body:dict):
    p = owner(pid)
    editable(p)
    data = report(pid)
    require(len(data['reviewers'])==len(data['issued']),'请先回收所有已分发的结果')
    item = next((r for r in data['differences'] if r['key']==body.get('key')),None)
    name = body.get('reviewer')
    reason = str(body.get('reason','')).strip()
    require(item and name in data['reviewers'] and reason,'请选择采用的评价并填写理由')
    decision = dict(reviewer=name,value=item['values'][data['reviewers'].index(name)],reason=reason,
                    at=now(),by=p['reviewer_id'])
    p.setdefault('decisions',{})[item['key']]=decision
    save_project(p)
    audit(pid,'adjudicate',dict(key=item['key'],**decision))
    return decision


@router.post('/projects/{pid}/reveal')
def reveal(pid:str,body:dict):
    p = owner(pid)
    editable(p)
    require(body.get('name')==p['name'],'请输入完整项目名称')
    rows = tasks(pid)
    data = report(pid)
    require(rows and len(data['reviewers'])==len(data['issued']),'请先导入数据并回收所有已分发的结果')
    if not data['issued'] or any(t.get('review') for t in rows):
        require(all(effective(t).get('status')=='completed' and not pending(t) for t in rows),'请完成本地评分并处理待复核标记')
    require(all(d.get('decision') for d in data['differences']),'请先完成分歧仲裁')
    checkpoint(pid)
    p.update(revealed_at=now(),locked=True)
    save_project(p)
    audit(pid,'reveal')
    return {'revealed_at':p['revealed_at']}


def mapping_rows(pid):
    p = owner(pid)
    require(p.get('revealed_at'),'尚未揭盲')
    out = []
    for t in tasks(pid):
        raw = t.get('raw',{})
        model = next((v for k,v in raw.items() if re.search(r'model|provider|模型|厂商',str(k),re.I)),None)
        out.append(dict(sample_id=t['sample_id'],response_id=t['response_id'],source_id=t.get('source_id'),
                        A=t.get('source_answer'),B=t.get('source_answer_b'),model=model))
    return out


@router.get('/projects/{pid}/mapping')
def mapping(pid:str):
    return mapping_rows(pid)
