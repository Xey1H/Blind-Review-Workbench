import asyncio
import hashlib
import json
import re
import keyring
from fastapi import APIRouter, HTTPException
from .storage import conn, dump, now, project, uid
from .privacy import staged, scan
from .materials import MATERIAL

router=APIRouter(prefix='/api')
workers=set()
with conn() as db:
    db.executescript("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,pid TEXT REFERENCES projects(id) ON DELETE CASCADE,status TEXT,config TEXT);
    CREATE TABLE IF NOT EXISTS outputs(job TEXT REFERENCES jobs(id) ON DELETE CASCADE,idx INTEGER,service TEXT,status TEXT,source TEXT,result TEXT,PRIMARY KEY(job,idx,service));
    CREATE INDEX IF NOT EXISTS output_state ON outputs(job,status);
    UPDATE jobs SET status='paused' WHERE status='running';
    UPDATE outputs SET status='pending' WHERE status='running';""")

@router.get('/services')
def services():
    from .main import settings
    with conn() as db:
        saved=[json.loads(row[0]) for row in db.execute("SELECT body FROM settings WHERE id LIKE 'service:%'")]
    return [dict(settings(),id='api',name='Default',roles=[]),*saved]

def choose(role):
    configs=services()
    return next((item for item in configs if role in item['roles']),configs[0])

def service_config(body):
    config={key:body.get(key) for key in ('name','provider','model','base_url','temperature','timeout','roles')}
    if not all(isinstance(config[key],str) and config[key].strip() for key in ('name','provider','model','base_url')) or not re.match(r'^https?://[^/]+',config['base_url']):
        raise HTTPException(422,'模型服务配置无效')
    if not isinstance(config['roles'],list) or any(role not in ('generate','evidence','independent') for role in config['roles']):
        raise HTTPException(422,'模型服务角色无效')
    try:
        config['timeout']=float(config['timeout'])
        config['temperature']=float(config['temperature'])
    except (ValueError,TypeError,OverflowError):
        raise HTTPException(422,'超时或Temperature无效')
    if not 1<=config['timeout']<=300 or not 0<=config['temperature']<=2:
        raise HTTPException(422,'超时或Temperature无效')
    return config

def save_service_key(sid,body):
    from .main import validate_api_key
    value=body.get('api_key')
    if value is None or value=='':
        return
    key=validate_api_key(value)
    try:
        keyring.set_password('BioReview',sid,key)
    except Exception:
        raise HTTPException(500,'操作系统密钥库不可用，密钥未保存')

@router.post('/services')
def register(body:dict):
    config=service_config(body)
    config['id']='service:'+uid()
    with conn() as db:
        db.execute('INSERT INTO settings VALUES(?,?)',(config['id'],dump(config)))
        save_service_key(config['id'],body)
    return config

@router.put('/services/{sid}')
def update_service(sid:str,body:dict):
    if not sid.startswith('service:'):
        raise HTTPException(404,'模型服务不存在')
    config=service_config(body)
    config['id']=sid
    with conn() as db:
        if not db.execute('UPDATE settings SET body=? WHERE id=?',(dump(config),sid)).rowcount:
            raise HTTPException(404,'模型服务不存在')
        # Roll back the configuration update if saving the key fails.
        save_service_key(sid,body)
    return config

@router.delete('/services/{sid}')
def delete_service(sid:str):
    if not sid.startswith('service:'):
        raise HTTPException(404,'模型服务不存在')
    with conn() as db:
        if not db.execute('DELETE FROM settings WHERE id=?',(sid,)).rowcount:
            raise HTTPException(404,'模型服务不存在')
        try:
            if keyring.get_password('BioReview',sid) is not None:
                keyring.delete_password('BioReview',sid)
        except Exception:
            # Keep the configuration available for retry if keyring cleanup fails.
            raise HTTPException(500,'无法删除模型服务密钥') from None
    return {'ok':True}

@router.post('/services/{code}/test')
async def test_service(code:str):
    from .main import call_model
    config=next((item for item in services() if item['id']==code),None)
    if not config:raise HTTPException(404)
    return await call_model([{'role':'user','content':'Return JSON: {"connected":true}'}],service=config)

async def worker(job,config):
    from .main import call_model
    while True:
        with conn() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM jobs WHERE id=? AND status='running'",(job,)).fetchone():return
            item=db.execute("SELECT * FROM outputs WHERE job=? AND status='pending' LIMIT 1",(job,)).fetchone()
            if not item:
                if not db.execute("SELECT 1 FROM outputs WHERE job=? AND status='running'",(job,)).fetchone():db.execute("UPDATE jobs SET status='finished' WHERE id=?",(job,))
                return
            params=(job,item['idx'],item['service'])
            db.execute("UPDATE outputs SET status='running' WHERE job=? AND idx=? AND service=?",params)
        service=config['services'][item['service']]
        case=json.loads(item['source'])
        prompt=re.sub(r'\{\{(question|context)\}\}',lambda match:str(case.get(match[1]) or ''),config['template'])
        messages=[dict(role='system',content=config['system']),dict(role='user',content=prompt)]
        try:
            answer,usage=await call_model(messages,model=service['model'],service=service,usage=True)
            result=dict(answer=answer,model=service['model'],temperature=service['temperature'],at=now(),
                        prompt_sha256=hashlib.sha256(dump(messages).encode()).hexdigest(),
                        input=int(usage.get('prompt_tokens',0)),output=int(usage.get('completion_tokens',0)))
            status='done'
        except Exception as exc:
            result={'error':type(exc).__name__};status='failed'
        with conn() as db:db.execute('UPDATE outputs SET status=?,result=? WHERE job=? AND idx=? AND service=?',(status,dump(result),*params))

def launch(job,config):
    for _ in range(config['limit']):
        handle=asyncio.create_task(worker(job,config));workers.add(handle);handle.add_done_callback(workers.discard)

@router.post('/projects/{pid}/jobs')
async def start(pid:str,body:dict):
    record=project(pid)
    if record['locked'] or record.get('assignment') or body.get('consent') is not True:raise HTTPException(403)
    if not re.fullmatch('[a-f0-9]{32}',body.get('token','')):raise HTTPException(422)
    rows,_,_=staged(pid,body['token'])
    selected={item['id']:item for item in services() if item['id'] in body.get('services',[])}
    if not selected or len({item['name'] for item in selected.values()})!=len(selected) or any(item['name'] in (*MATERIAL,'sample_id','metadata','__proto__','constructor') for item in selected.values()):raise HTTPException(422,'Invalid service names')
    if any(item['base_url']!=body.get('destinations',{}).get(key) for key,item in selected.items()):raise HTTPException(409,'Confirm destinations')
    config=dict(services=selected,system=body.get('system',''),template=body.get('template','{{context}}\n{{question}}'),limit=int(body.get('limit',2)),price=float(body.get('price',0)))
    if not 1<=config['limit']<=8 or '{{question}}' not in config['template']:raise HTTPException(422,'Invalid template or concurrency')
    mapping=body['mapping'];job=uid();cases=[]
    for index,row in enumerate(rows):
        case={field:row[column] for field,column in mapping.items() if column in row and field in ('sample_id',*MATERIAL) and field not in ('response','response_b')}
        if not case.get('question'):raise HTTPException(422,'Missing question')
        case.setdefault('sample_id',f'Q{index+1}')
        cases.append(case)
    if scan(cases,True)[0]!=cases:raise HTTPException(422,'请先脱敏 / Redact data first')
    with conn() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM jobs WHERE pid=? AND status!='finished'",(pid,)).fetchone():raise HTTPException(409,'Job in progress')
        db.execute("INSERT INTO jobs VALUES(?,?,'running',?)",(job,pid,dump(config)))
        db.executemany("INSERT INTO outputs VALUES(?,?,?,'pending',?,NULL)",((job,index,key,dump(case)) for index,case in enumerate(cases) for key in selected))
    launch(job,config)
    return {'id':job}

@router.get('/projects/{pid}/jobs')
def status(pid:str):
    project(pid)
    with conn() as db:
        job=db.execute('SELECT * FROM jobs WHERE pid=? ORDER BY rowid DESC LIMIT 1',(pid,)).fetchone()
        if not job:return {}
        stats=dict(db.execute("SELECT count(*) total,sum(status='done') done,sum(status='failed') failed,coalesce(sum(json_extract(result,'$.input')),0) input,coalesce(sum(json_extract(result,'$.output')),0) output FROM outputs WHERE job=?",(job['id'],)).fetchone())
        return dict(stats,id=job['id'],status=job['status'],cost=(stats['input']+stats['output'])*json.loads(job['config'])['price']/1000000)

@router.post('/projects/{pid}/jobs/{job}/{operation}')
async def control(pid:str,job:str,operation:str):
    if project(pid)['locked']:raise HTTPException(409)
    with conn() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT * FROM jobs WHERE pid=? AND id=?',(pid,job)).fetchone()
        if not row:raise HTTPException(404)
        config=json.loads(row['config'])
        if operation=='pause':
            db.execute("UPDATE jobs SET status='paused' WHERE id=? AND status='running'",(job,));return {}
        if operation=='preview':
            if db.execute("SELECT 1 FROM outputs WHERE job=? AND status!='done'",(job,)).fetchone():raise HTTPException(409)
            cases={}
            for item in db.execute('SELECT * FROM outputs WHERE job=? ORDER BY idx,rowid',(job,)):
                case=cases.setdefault(item['idx'],json.loads(item['source']))
                result=json.loads(item['result']);name=config['services'][item['service']]['name']
                case[name]=result.pop('answer');case.setdefault('metadata',{})[name]=result
            return dict(rows=list(cases.values()),models=[item['name'] for item in config['services'].values()])
        if operation not in ('resume','retry') or row['status']!='paused' and operation!='retry' or operation=='retry' and row['status']!='finished':raise HTTPException(409)
        if db.execute("SELECT 1 FROM outputs WHERE job=? AND status='running'",(job,)).fetchone():raise HTTPException(409,'Wait for pending requests')
        if operation=='retry':db.execute("UPDATE outputs SET status='pending' WHERE job=? AND status='failed'",(job,))
        db.execute("UPDATE jobs SET status='running' WHERE id=?",(job,))
    launch(job,config)
    return {}
