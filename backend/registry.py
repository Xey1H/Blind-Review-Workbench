import json
import random
from collections import deque
from traceback import extract_tb
from fastapi import APIRouter, HTTPException
from .archives import download
from .materials import MATERIAL
from .storage import audit, conn, dump, effective, project, tasks, uid
from .version import VERSION

router=APIRouter(prefix='/api')
stacks=deque(maxlen=20)
fields=tuple(key for key in MATERIAL if key not in ('response','response_b'))

async def capture_errors(request,call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        stacks.append([frame.name+':'+str(frame.lineno) for frame in extract_tb(exc.__traceback__)])
        raise

@router.get('/diagnostics')
def diagnostics():
    with conn() as db:
        counts={table:db.execute('SELECT count(*) FROM '+table).fetchone()[0]
                for table in ('projects','tasks','settings','packages','audit','suites')}
        actions=[row[0] for row in db.execute('SELECT DISTINCT action FROM audit')
                 if row[0] in {'create','import','issue','review_save','recheck','project_update','protocol_amend','allocate','ai','generate','trash','snapshot_failed','suite_save'}]
    return download(dump(dict(version=VERSION,counts=counts,actions=actions,stacks=list(stacks))).encode(),'diagnostics.json')

@router.get('/suites')
def suites():
    with conn() as db:
        return [dict(row) for row in db.execute('SELECT id,name,json_array_length(body) AS count FROM suites')]

@router.post('/projects/{pid}/suites')
def save_suite(pid:str,body:dict):
    name=str(body.get('name','')).strip()
    if project(pid).get('assignment') or not 0<len(name)<=100: raise HTTPException(422,'题集名称无效 / Invalid suite name')
    cases={}
    for row in tasks(pid):
        case={key:row[key] for key in ('sample_id',*fields) if row.get(key)}
        if cases.setdefault(row['sample_id'],case)!=case: raise HTTPException(409,'同编号材料不一致 / Inconsistent case IDs')
    if not cases: raise HTTPException(422,'无题目 / No cases')
    code=uid()
    with conn() as db: db.execute('INSERT INTO suites VALUES(?,?,?)',(code,name,dump(list(cases.values()))))
    audit(pid,'suite_save')
    return {'id':code}

@router.get('/suites/{code}')
def load_suite(code:str):
    with conn() as db: row=db.execute('SELECT body FROM suites WHERE id=?',(code,)).fetchone()
    if not row: raise HTTPException(404,'题集不存在 / Suite not found')
    return json.loads(row[0])

def mix_anchors(rows,source,percent,seed):
    history=project(source)
    if not history.get('revealed_at') or history.get('assignment') or not isinstance(percent,int) or not 1<=percent<=100:
        raise HTTPException(422,'锚题设置无效 / Invalid anchor settings')
    def signature(row): return tuple(row.get(key) or '' for key in fields)
    cases={signature(row):row for row in rows}
    candidates={}
    for old in tasks(source):
        key=signature(old)
        if key in cases and effective(old).get('status')=='completed' and not old.get('response_b') and not old.get('anchor'):
            candidates.setdefault(key,[]).append(old)
    count=max(1,round(len(cases)*percent/100))
    if len(candidates)<count or any(row.get('response_b') for row in rows):
        raise HTTPException(422,'同源单回答不足 / Not enough matched single responses')
    rng=random.Random(seed)
    for key in rng.sample(list(candidates),count):
        old=rng.choice(candidates[key])
        rows.append({**cases[key],'id':uid(),'response':old['response'],'source_answer':'Anchor · '+old.get('source_answer',''),
                     'source_id':uid(),'anchor':{'project':source,'task':old['id']},'raw':{}})
    rng.shuffle(rows)
    numbers={}
    for row in rows:
        sample=row['sample_id']
        numbers[sample]=numbers.get(sample,0)+1
        row['response_id']=f'R{numbers[sample]:02}'
