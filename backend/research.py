"""Offline project lifecycle, distribution, adjudication and release."""
import io
import zipfile
import json
from datetime import date
import random
import re
import shutil
import sqlite3
from statistics import mean, median
from collections import Counter

from fastapi import APIRouter, HTTPException, UploadFile, Form
from .version import REVIEWER
from .privacy import encrypt, decrypt

from .case_images import image_names, image_files, clean_image
from .quality import safety
from .agreement import summarize
from .archives import validate_snapshot, KEY, LIMIT, backup, checkpoint, decode, digest, download, encode, install
from .bookmarks import default_bookmarks, BOOKMARKS_VERSION
from .materials import MATERIAL
from .storage import freeze_protocol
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


@router.post('/projects/{pid}/backup')
def protected_backup(pid:str,body:dict):
    plain=backup(pid)
    protected=encrypt(plain,body.get('password'))
    restored=decrypt(protected,body.get('password'))
    kind,snapshot_data,files=decode(restored)
    try:
        validate_snapshot(snapshot_data,files)
    except (KeyError,TypeError,ValueError) as exc:
        raise HTTPException(409,'备份结构无效 / Invalid backup structure') from exc
    if digest(restored)!=digest(plain) or kind!='backup':
        raise HTTPException(500,'备份校验失败 / Backup verification failed')
    return download(protected,f'BioReview-{pid[:8]}.bioreview')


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
            require(not REVIEWER or record['project'].get('assignment'),'轻量端只接受评审任务和评审者备份')
            record['project']['name'] += ' · 恢复'
            return install(record,files,'restore_backup')
        require(kind=='assignment','请在原项目的多人评审页合并结果包')
        reviewer = record['reviewer']
        require(KEY.fullmatch(record['code']) and reviewer.strip() and record['tasks'],'任务信息不完整')
        p = dict(name='独立评审 · '+reviewer,description='',reviewer_id=reviewer,reviewer_key=record['code'],
                 assignment=dict(code=record['code'],digest=digest(dump(record).encode()),reviewer=reviewer),
                 metrics=record['metrics'],version=record['version'],mode='strict',locked=True,position=0,
                 created_at=now(),attachments=[],bookmarks=default_bookmarks(),bookmarks_version=BOOKMARKS_VERSION)
        if record.get('calibration'):p['calibration']=record['calibration']
        p['safety_enabled']=record.get('safety_enabled',True)
        if record.get('error_types'): p['error_types']=record['error_types']
        rows = [{**t,'id':t['code'],'raw':{},'review':{},'revisions':[],'ai_records':[]} for t in record['tasks']]
        p['case_images']=sorted(image_names(rows))
        if set(files)!=set(p['case_images']): raise ValueError()
        cleaned={}
        for name,data in files.items():
            ext,content=clean_image(data)
            if not name.endswith('.'+ext): raise ValueError()
            cleaned[name]=content
        return install(dict(project=p,tasks=rows),cleaned,'open_assignment')
    except (TypeError,ValueError,KeyError,AttributeError,sqlite3.IntegrityError) as e:
        raise HTTPException(422,'项目内容不完整，未写入任何项目') from e


@router.post('/restore')
def upload(file:UploadFile,password:str=Form('')):
    return restore(decrypt(file.file.read(LIMIT+2**23),password))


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
    if p.get('error_types'): new['error_types']=p['error_types']
    clean = []
    for t in rows:
        material = {k:t[k] for k in (*MATERIAL,'images','sample_id','response_id','source_answer','source_answer_b','source_id','raw') if k in t}
        clean.append(dict(**material,id=uid(),review={},revisions=[],ai_records=[]))
    new['case_images']=sorted(image_names(clean))
    return install(dict(project=new,tasks=clean),image_files(pid,clean),'copy_'+mode)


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
    plan=p.get('allocation',{}).get(reviewer)
    if plan:
        lookup={t.get('code',t['id']):t for t in rows}
        rows=[dict(lookup[plan['repeat'].get(k,k)],code=k) for k in plan['order']]
    for t in rows:
        sid = samples.setdefault(t['code'] if plan and plan['repeat'] else t['sample_id'],f'S{len(samples)+1:05}')
        entry = {k:t[k] for k in MATERIAL if k in t}
        if t.get('case_items'):entry['case_items']=t['case_items']
        if t.get('images'): entry['images']=t['images']
        entry.update(code=t.get('code',t['id']),sample_id=sid,response_id=f'R{len(output)+1:04}')
        output.append(entry)
    return dict(code=code,reviewer=reviewer,calibration=p.get('calibration',[]),safety_enabled=p.get('safety_enabled',True),metrics=p['metrics'],version=p['version'],tasks=output,**({'error_types':p['error_types']} if p.get('error_types') else {}))


@router.post('/projects/{pid}/allocate')
def allocate(pid:str,body:dict):
    p=owner(pid)
    editable(p)
    rows=tasks(pid)
    require(rows and not p.get('allocation') and not packages(pid) and not p.get('decisions'),'仅可在首次分发前进行均衡分配')
    names=body['names']
    overlap=body.get('overlap',2)
    repeat=body.get('repeat',0)
    require(isinstance(names,list) and 2<=len(names)<=40 and len({str(n).casefold() for n in names})==len(names)
            and all(re.fullmatch(r'[\w-]{1,40}',name) for name in names),'请填写 2–40 个不重复的编号')
    require(isinstance(overlap,int) and 1<=overlap<=len(names) and len(rows)*overlap>=len(names),'请检查每题人数，不能有空任务包')
    require(isinstance(repeat,int) and 0<=repeat<=len(rows)*overlap//len(names),'重复题数量超出单人任务数')
    if body.get('due'):
        try: date.fromisoformat(body['due'])
        except ValueError: raise HTTPException(422,'日期格式错误')
    allocation={name:{'order':[],'repeat':{}} for name in names}
    rng=random.SystemRandom()
    rng.shuffle(rows)
    for i,t in enumerate(rows):
        for j in range(overlap):
            allocation[names[(i*overlap+j)%len(names)]]['order'].append(t.get('code',t['id']))
    p.update(locked=True,allocation=allocation,due=body.get('due'),progress={})
    if body.get('gold'):
        require(not any(pending(t) for t in rows),'请先处理待复核标记')
        p['gold']={t.get('code',t['id']):effective(t)['ratings'] for t in rows if effective(t).get('status')=='completed'}
        require(p['gold'],'请先在本机提交参考评分')
        p['reference_only']=True
    inserts=[]
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:
        for name,plan in allocation.items():
            plan['repeat']={uid():k for k in rng.sample(plan['order'],repeat)}
            plan['order'].extend(plan['repeat'])
            rng.shuffle(plan['order'])
            code=uid()
            data=assignment(p,rows,code,name)
            z.writestr(name+'.brtask',encode('assignment',data,image_files(pid,data['tasks'])))
            inserts.append((pid,code,name,digest(dump(data).encode())))
    checkpoint(pid)
    with conn() as db:
        freeze_protocol(p)
        db.executemany('INSERT INTO packages VALUES(?,?,?,?,NULL)',inserts)
        db.execute('UPDATE projects SET body=? WHERE id=?',(dump(p),pid))
    audit(pid,'allocate',dict(overlap=overlap,repeat=repeat,names=names))
    return download(stream.getvalue(),'assignments.zip')


@router.get('/projects/{pid}/progress')
def progress_packet(pid:str):
    p=project(pid)
    require(p.get('assignment'),'仅适用于分发包')
    done=sum(effective(t).get('status')=='completed' for t in tasks(pid))
    return download(encode('progress',dict(**p['assignment'],done=done)),'progress.brprogress')


@router.post('/projects/{pid}/wording')
def wording(pid:str,body:dict):
    p=owner(pid)
    editable(p)
    require(not packages(pid) and not p.get('allocation'),'任务包已分发，请勿修改评审口径')
    m=next((m for m in p['metrics'] if m['id']==body.get('id')),None)
    text=body.get('definition','').strip()
    require(m and text and len(text)<=4000 and text!=m['definition'] and body.get('reason','').strip(),'请修改指标定义并说明原因')
    old=m['definition']
    m['definition']=text
    p['version']+=1
    change=dict(at=now(),version=p['version'],before=old,after=text,metric=m['id'],reason=body['reason'])
    p.setdefault('wording_history',[]).append(change)
    save_project(p)
    audit(pid,'wording',change)
    return change


@router.post('/projects/{pid}/assign')
def distribute(pid:str, body:dict):
    p = owner(pid)
    editable(p)
    rows = tasks(pid)
    name = str(body.get('reviewer','')).strip()
    require(rows and re.fullmatch(r'[\w.-]{1,48}',name),'请先导入材料，编号限 1–48 个字母、数字、汉字、点、下划线或短横线')
    packs = packages(pid)
    require(not p.get('allocation') or name in p['allocation'],'均衡分配后请沿用原编号')
    old = next((x for x in packs if x['reviewer']==name),None)
    require(not old or not old['result'],'该编号已回收评分')
    require(not p.get('decisions'),'已开始仲裁，不能继续分发')
    code = old['code'] if old else uid()
    data = assignment(p,rows,code,name)
    if old and not data['calibration'] and data['safety_enabled']:
        legacy={key:value for key,value in data.items() if key not in ('calibration','safety_enabled')}
        if digest(dump(legacy).encode())==old['digest']:data=legacy
    checksum = digest(dump(data).encode())
    out = encode('assignment',data,image_files(pid,data['tasks']))
    if old:
        require(checksum==old['digest'],'材料或量表已变化')
    else:
        if not packs: checkpoint(pid)
        p['locked']=True
        with conn() as db:
            freeze_protocol(p)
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
    if p.get('progress',{}).pop(name,None): save_project(p)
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
    require(kind in ('result','progress') and not files,'请选择回传包或进度文件')
    pack = next((x for x in packages(pid) if x['code']==result.get('code')),None)
    require(pack and all(pack[k]==result.get(k) for k in ('reviewer','digest')),'项目、评审者或量表不匹配')
    require(not pack['result'],'该评审者的结果已经合并')
    expert=p.get('experts',{}).get(pack['code'])
    expected=(expert or {}).get('keys') or p.get('allocation',{}).get(pack['reviewer'],{}).get('order') or [t.get('code',t['id']) for t in tasks(pid)]
    if kind=='progress':
        n=result.get('done')
        require(isinstance(n,int) and 0<=n<=len(expected),'无效进度')
        p.setdefault('progress',{})[pack['reviewer']]={'done':n,'time':now()}
        save_project(p)
        return {'reviewer':pack['reviewer'],'progress':True}
    scores = result.get('scores')
    require(isinstance(scores,dict) and set(scores)==set(expected),'任务清单不匹配')
    lookup={row.get('code',row['id']):row for row in tasks(pid)}
    repeat=p.get('allocation',{}).get(pack['reviewer'],{}).get('repeat',{})
    for code,r in scores.items():
        require(isinstance(r,dict) and isinstance(r.get('ratings'),dict) and r.get('status')=='completed' and r.get('reviewer_key')==pack['code']
                and r.get('reviewer_id')==pack['reviewer'] and not r.get('flag'),'评分状态或评审者身份异常')
        safety(p,r)
        validate_ratings(p,r.get('ratings'),True,lookup[repeat.get(code,code)])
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
    experts=[item for item in packs if item['code'] in p.get('experts',{})]
    packs=[item for item in packs if item not in experts]
    results = [json.loads(r['result']) for r in packs if r['result']]
    rows=tasks(pid)
    data = summarize(p,rows,results)
    data['expert_pending']=sum(not item['result'] for item in experts)
    for difference in data['differences']:
        code,metric=difference['key'].split(':',1)
        difference['opinions']=[dict(round=p['experts'][item['code']]['round'],rating=json.loads(item['result'])['scores'][code]['ratings'].get(metric)) for item in experts if item['result'] and code in p['experts'][item['code']]['keys']]
    if p.get('allocation') and len(results)>1:
        from itertools import combinations
        data['metrics']=[]
        for left,right in combinations(results,2):
            for metric in summarize(p,rows,[left,right])['metrics']:
                metric['metric']=left['reviewer']+' / '+right['reviewer']+' · '+metric['metric']
                data['metrics'].append(metric)
    data['reviewers'] = [r['reviewer'] for r in results]
    data['issued']=[]
    for item in packs:
        name=item['reviewer']
        total=len(p.get('allocation',{}).get(name,{}).get('order',rows))
        progress=p.get('progress',{}).get(name,{})
        data['issued'].append(dict(name=name,received=bool(item['result']),total=total,
            done=total if item['result'] else progress.get('done',0),time=progress.get('time')))
    data['quality']=[]
    lookup={row.get('code',row['id']):row for row in rows}
    local={key:effective(row) for key,row in lookup.items() if effective(row).get('status')=='completed'}
    for result in results or ([dict(reviewer=p['reviewer_id'],scores=local)] if local else []):
        name=result['reviewer']
        ratings=result['scores']
        pairs=p.get('allocation',{}).get(name,{}).get('repeat',{})
        seconds=[r['seconds'] for r in ratings.values() if isinstance(r.get('seconds'),int)]
        def compare(links):
            matches=[]
            for key,against in links.items():
                if key not in ratings: continue
                for m in p['metrics']:
                    a=ratings[key]['ratings'].get(m['id'],{}).get('value')
                    b=against.get(m['id'],{}).get('value')
                    if a in ('na','unknown','',None,[]) or b in ('na','unknown','',None,[]): continue
                    norm=lambda v:sorted(map(str,v)) if isinstance(v,list) else str(v)
                    matches.append(norm(a)==norm(b))
            return f'{sum(matches)} / {len(matches)}' if matches else '—'
        repeat=compare({k:ratings[v]['ratings'] for k,v in pairs.items()})
        fast=[];distribution={}
        for key,rating in ratings.items():
            case=lookup.get(pairs.get(key,key),{})
            threshold=p.get('fast_seconds') or max(3,len(case.get('response',''))/60)
            if isinstance(rating.get('seconds'),int) and rating['seconds']<threshold:fast.append(case.get('sample_id'))
        for metric in p['metrics']:
            values=[rating['ratings'].get(metric['id'],{}).get('value') for rating in ratings.values()]
            numeric=[float(value) for value in values if isinstance(value,(str,int,float)) and re.fullmatch(r'-?\d+(?:\.\d+)?',str(value))]
            if numeric:
                high=metric['scheme'].get('max') or len(metric['scheme'].get('options',[]))
                distribution[metric['name']]=dict(mean=mean(numeric),ceiling=numeric.count(high)/len(numeric))
        data['quality'].append(dict(reviewer=name,repeat=repeat,gold=compare(p.get('gold',{})),distribution=distribution,
            seconds=sum(seconds) if seconds else None,fast=len(fast),fast_cases=fast,mean=mean(seconds) if seconds else None,median=median(seconds) if seconds else None))
    for row in data['quality']:
        for name,stats in row['distribution'].items():
            peers=[other['distribution'][name]['mean'] for other in data['quality'] if other is not row and name in other['distribution']]
            if peers:
                stats['offset']=stats['mean']-mean(peers)
                metric=next(item for item in p['metrics'] if item['name']==name)
                scheme=metric['scheme']
                span=float(scheme.get('max') or len(scheme.get('options',[])))-float(scheme.get('min') or 0)
                stats['outlier']=span>0 and abs(stats['offset'])>=span*.2
    return data


@router.get('/projects/{pid}/team')
def team(pid:str):
    data = report(pid)
    data.pop('details')
    data.pop('adopted')
    return data


@router.post('/projects/{pid}/expert')
def expert(pid:str,body:dict):
    record=owner(pid);editable(record)
    kind=body.get('round')
    require(kind in ('tie','delphi'),'Invalid round')
    data=report(pid)
    keys={item['key'].split(':',1)[0] for item in data['differences'] if not item['decision']}
    require(keys and len(data['reviewers'])==len(data['issued']),'No unresolved differences')
    rows=[row for row in tasks(pid) if row.get('code',row['id']) in keys]
    random.SystemRandom().shuffle(rows)
    code=uid();name=kind+'-'+code[:8]
    packet=assignment(record,rows,code,name)
    if kind=='delphi':
        summaries={}
        for difference in data['differences']:
            if difference['decision']:continue
            key=difference['key'].split(':',1)[0]
            counts=Counter(dump(value) for value in difference['values'] if value not in (None,'',[]))
            summaries.setdefault(key,[]).append(dict(metric=difference['metric'],counts=[dict(value=json.loads(value),n=counts[value]) for value in sorted(counts)]))
        for entry in packet['tasks']:entry['delphi']=summaries[entry['code']]
    result=encode('assignment',packet,image_files(pid,rows))
    record.setdefault('experts',{})[code]=dict(keys=sorted(keys),round=kind)
    with conn() as db:
        db.execute('INSERT INTO packages VALUES(?,?,?,?,NULL)',(pid,code,name,digest(dump(packet).encode())))
        db.execute('UPDATE projects SET body=? WHERE id=?',(dump(record),pid))
    audit(pid,'expert_issue',kind)
    return download(result,name+'.brtask')

@router.post('/projects/{pid}/decision')
def decide(pid:str,body:dict):
    p = owner(pid)
    editable(p)
    data = report(pid)
    require(len(data['reviewers'])==len(data['issued']) and (not p.get('allocation') or len(data['issued'])==len(p['allocation'])),'请先回收所有已分发的结果')
    item = next((r for r in data['differences'] if r['key']==body.get('key')),None)
    name = body.get('reviewer')
    reason = str(body.get('reason','')).strip()
    require(item and reason and (name in item['reviewers'] or name=='@consensus'),'请填写仲裁依据 / Explain decision')
    code,key=item['key'].split(':',1)
    if name=='@consensus':
        value=body.get('value')
        metric=next(metric for metric in p['metrics'] if metric['id']==key)
        validate_ratings({'metrics':[{**metric,'condition':None,'case_specific':False,'required':True}]},{key:{'value':value,'reason':reason}},True)
    else:value=item['values'][item['reviewers'].index(name)]
    annotations=[entry for pack in packages(pid) if pack['result'] for entry in json.loads(pack['result'])['scores'].get(code,{}).get('annotations') or []] if body.get('merge_annotations') else []
    decision = dict(reviewer=name,value=value,reason=reason,annotations=annotations,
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
    require(not data.get('expert_pending'),'请先回收裁决 / Await expert review')
    require(rows and len(data['reviewers'])==len(data['issued']),'请先导入数据并回收所有已分发的结果')
    if not data['issued'] or (not p.get('reference_only') and any(t.get('review') for t in rows)):
        require(all(effective(t).get('status')=='completed' and not pending(t) for t in rows),'请完成本地评分并处理待复核标记')
    if p.get('allocation'):
        require(all(x['received'] for x in data['issued']) and len(data['issued'])==len(p['allocation']),'分配未完整回收，撤回的编号请重新分发')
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
        model = next((v for k,v in raw.items() if re.fullmatch(r'model(_name|_id)?|provider|模型(名|名称)?|厂商',str(k),re.I)),None)
        out.append(dict(sample_id=t['sample_id'],response_id=t['response_id'],source_id=t.get('source_id'),
                        A=t.get('source_answer'),B=t.get('source_answer_b'),model=model))
    return out


@router.get('/projects/{pid}/mapping')
def mapping(pid:str):
    return mapping_rows(pid)
