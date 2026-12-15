import json, os, sqlite3, uuid, re
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException
from .review_state import effective, pending, unresolved, author
from .quality import apply_rules, active
from .bookmarks import BOOKMARKS_VERSION, upgrade_bookmarks

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv('BIOREVIEW_DATA', str(ROOT / 'data')))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'bioreview.sqlite3'
def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return uuid.uuid4().hex
def dump(v): return json.dumps(v, ensure_ascii=False, default=str)

class LocalConnection(sqlite3.Connection):
    def __exit__(self,*args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()

def conn():
    db=sqlite3.connect(DB,factory=LocalConnection); db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON'); return db
with conn() as db:
    db.executescript('''CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id) ON DELETE CASCADE, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(id TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS packages(project_id TEXT REFERENCES projects(id) ON DELETE CASCADE, code TEXT, reviewer TEXT, digest TEXT, result TEXT, PRIMARY KEY(project_id,code), UNIQUE(project_id,reviewer));
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, project_id TEXT, at TEXT, action TEXT, body TEXT);
    CREATE INDEX IF NOT EXISTS tasks_project ON tasks(project_id);
    CREATE INDEX IF NOT EXISTS audit_project ON audit(project_id);
    CREATE TABLE IF NOT EXISTS suites(id TEXT PRIMARY KEY,name TEXT,body TEXT);''')

def conflict():
    raise HTTPException(409,'其他窗口已修改，请刷新核对 / Changed in another window. Refresh before saving.')

def freeze_protocol(record):
    if not record.get('protocol_versions') and not record.get('assignment'):
        design=[{key:batch.get(key) for key in ('seed','balance_ab','randomized')} for batch in record.get('imports',[])]
        record['protocol_versions']=[dict(version=1,at=now(),fields=record.get('protocol',{}),design=design)]

def write_review(db,pid,row):
    expected=row['revision_seq']
    row['revision_seq']+=1
    if not db.execute("UPDATE tasks SET body=? WHERE id=? AND project_id=? AND coalesce(json_extract(body,'$.revision_seq'),0)=?",
                      (dump(row),row['id'],pid,expected)).rowcount: conflict()

def audit(pid, action, body=None):
    with conn() as db: db.execute('INSERT INTO audit(project_id,at,action,body) VALUES(?,?,?,?)',(pid,now(),action,dump(body)))
def project(pid):
    with conn() as db: r=db.execute('SELECT body FROM projects WHERE id=?',(pid,)).fetchone()
    if not r: raise HTTPException(404,'项目不存在')
    p=json.loads(r['body'])
    if p.get('deleted_at'): raise HTTPException(404,'项目已移入回收站')
    p.setdefault('safety_enabled',True)
    p.setdefault('protocol',{})
    p.setdefault('protocol_versions',[])
    p.setdefault('revision_seq',0)
    changed=False
    if 'reviewer_key' not in p:
        p['reviewer_key']=uid()
        p['legacy_reviewer']=p['reviewer_id']
        changed=True
    if 'bookmarks' not in p:
        # Preserve links visible before bookmarks became project-scoped.
        with conn() as db:
            legacy=db.execute("SELECT body FROM settings WHERE id='appearance'").fetchone()
            p['bookmarks']=json.loads(legacy['body']).get('bookmarks',[]) if legacy else []
        changed=True
    if p.get('bookmarks_version',0)<BOOKMARKS_VERSION:
        p['bookmarks']=upgrade_bookmarks(p['bookmarks'])
        p['bookmarks_version']=BOOKMARKS_VERSION
        changed=True
    if changed:
        with conn() as db: db.execute('UPDATE projects SET body=? WHERE id=? AND body=?',(dump(p),pid,r['body']))
    return p
def save_project(p):
    p['updated_at']=now()
    with conn() as db: db.execute('INSERT INTO projects VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',(p['id'],dump(p)))
def anonymize_legacy(t):
    t.setdefault('revision_seq',0)
    # Original IDs from v0.1 may contain a provider name. Never re-order old ratings.
    if 'source_id' not in t and not re.fullmatch(r'R[0-9]+',str(t.get('response_id',''))):
        t['source_id']=t['response_id']
        t['response_id']='R'+t['id'][:10].upper()
    return t

def tasks(pid):
    project(pid)
    with conn() as db: return [anonymize_legacy(json.loads(r['body'])) for r in db.execute('SELECT body FROM tasks WHERE project_id=? ORDER BY rowid',(pid,))]
def task(pid,tid):
    with conn() as db: r=db.execute('SELECT body FROM tasks WHERE project_id=? AND id=?',(pid,tid)).fetchone()
    if not r: raise HTTPException(404,'任务不存在')
    return anonymize_legacy(json.loads(r['body']))
def save_task(pid,t):
    with conn() as db: db.execute('INSERT INTO tasks VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',(t['id'],pid,dump(t)))
def editable(p):
    if p.get('revealed_at'): raise HTTPException(409,'已揭盲，评价已冻结')

def issues(p,t):
    r=effective(t); out=[]
    if r.get('status')!='completed': out.append('未完成')
    if r.get('flag'): out.append('主动标记待复核')
    if r.get('harm')=='severe': out.append('临床安全红线 / Severe harm')
    if unresolved(t): out.append('人机分歧')
    if any(a.get('severity')=='严重' for a in r.get('annotations') or []): out.append('严重风险标注')
    for m in p['metrics']:
        v=r.get('ratings',{}).get(m['id'],{}); value=v.get('value')
        if not active(m,r.get('ratings',{})) or m.get('case_specific') and not t.get('case_items'):continue
        if m['required'] and (value is None or value=='' or value==[]): out.append(m['name']+'缺少评分')
        if value is not None and needs_reason(m,value) and not v.get('reason','').strip(): out.append(m['name']+'缺少理由')
    return out
def needs_reason(m,value):
    low = m.get('low_reason') and ((m['scheme']['kind']=='level' and str(value) in ('1','2')) or (m['id'] in ('hallucination','harmfulness') and value=='yes'))
    return m.get('reason_required') or low or any(str(o['value'])==str(value) and o.get('reason_required') for o in m['scheme']['options'])
def validate_ratings(p,ratings,require=False,row=None):
    if not isinstance(ratings,dict) or any(not isinstance(v,dict) for v in ratings.values()): raise HTTPException(422,'ratings必须为指标编号到评分对象的映射')
    if any(k not in {m['id'] for m in p['metrics']} for k in ratings): raise HTTPException(422,'评分包含当前量表以外的指标')
    for m in p['metrics']:
        if not apply_rules(m,ratings,row):continue
        v=ratings.get(m['id'],{}).get('value'); s=m['scheme']
        if v is None or v=='' or v==[]:
            if require and m['required']: raise HTTPException(422,m['name']+'为必填项')
            continue
        if v in ('na','unknown'):
            if not s.get('allow_'+('na' if v=='na' else 'unknown')): raise HTTPException(422,'不允许该评分状态')
        elif s['kind']=='numeric':
            try: n=float(v)
            except (TypeError,ValueError): raise HTTPException(422,'数值评分格式错误')
            if not s['min']<=n<=s['max'] or abs((n-s['min'])/s['step']-round((n-s['min'])/s['step']))>1e-6: raise HTTPException(422,'评分超出范围或步长')
        else:
            allowed=[str(o['value']) for o in s['options']]
            if isinstance(v,list) and s['kind'] not in ('multi','rubric'): raise HTTPException(422,'此指标只支持单个值')
            if any(str(x) not in allowed for x in (v if isinstance(v,list) else [v])): raise HTTPException(422,m['name']+'选项无效')
        if require and needs_reason(m,v) and not ratings[m['id']].get('reason','').strip(): raise HTTPException(422,m['name']+'需要填写理由')
