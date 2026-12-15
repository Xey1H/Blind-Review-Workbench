"""Validate the whole batch before writing any tasks."""
from itertools import combinations
import random
import json
from collections import Counter
from fastapi import HTTPException
from .storage import uid
from .quality import rubric

MATERIAL = ('question','response','response_b','context','reference_answer','evidence',
            'references','specialty','instructions','rubric','conversation','labs')


def text(value):
    return '' if value is None else json.dumps(value,ensure_ascii=False) if isinstance(value,(dict,list)) else str(value)


def prepare_import(project, existing, rows, body):
    token = body['token']
    mapping = body['mapping']
    answers = body.get('answers') or [mapping.get('response')]
    pair = bool(body.get('pairwise'))
    if not mapping.get('question') or not all(answers) or len(set(answers)) != len(answers):
        raise HTTPException(422, '请选择问题和不重复的回答字段')
    if pair and not 2<=len(answers)<=8:
        raise HTTPException(422, 'A/B 比较需要 2–8 个回答字段')
    if not pair and any(m['scheme']['kind']=='ab' for m in project['metrics']):
        raise HTTPException(422, '当前量表包含 A/B 指标，请选择两个回答')
    if not mapping.get('sample_id') and not body.get('generate_ids'):
        raise HTTPException(422, '请确认生成样本编号')
    if any(batch['token']==token for batch in project.get('imports', [])):
        raise HTTPException(409, '该批次已导入')
    seed = body.get('seed') or uid()
    rng = random.Random(seed)
    balance = pair and body.get('balance_ab', True)
    swaps = [bool((i+1)%2) for i in range(len(rows))]
    if rng.getrandbits(1):
        swaps = [not x for x in swaps]
    rng.shuffle(swaps)
    pairs=list(combinations(answers,2)) if pair else []
    orders=[]
    for _ in pairs:
        orders.append(swaps[:])
        rng.shuffle(swaps)
    seen = {(t['sample_id'], t.get('source_id',t['response_id'])) for t in existing}
    counts = Counter(t['sample_id'] for t in existing)
    used = {(t['sample_id'],t['response_id']) for t in existing}
    tasks, errors = [], []
    for i,row in enumerate(rows):
        sid = text(row.get(mapping['sample_id'])).strip() if mapping.get('sample_id') else f'{token[:8]}-{i+1:04}'
        columns = [field for field in answers if text(row.get(field)).strip()] if body.get('skip_blank') else answers
        if not pair and body.get('randomize') and len(columns)>1:
            columns=rng.sample(columns,len(columns))
        required = [mapping['question'], *columns]
        missing = [f for f in required if not text(row.get(f)).strip()]
        if not sid or missing:
            errors.append(f"第 {i+1} 条缺少 {', '.join(missing) or '样本编号'}")
            continue
        choices=[(b,a) if balance and orders[j][i] else (a,b) for j,(a,b) in enumerate(pairs)] if pair else [(col,None) for col in columns]
        if pair and body.get('skip_blank'): choices=[entry for entry in choices if all(field in columns for field in entry)]
        if pair and body.get('randomize'): rng.shuffle(choices)
        for j,(col,second) in enumerate(choices):
            source = text(row.get(mapping['response_id'])).strip() if len(answers)==1 and mapping.get('response_id') else f'R{j+1:02}'
            if not source or (sid,source) in seen:
                errors.append(f'第 {i+1} 条回答编号为空或重复 {sid}/{source}')
                continue
            seen.add((sid,source))
            counts[sid] += 1
            rid = f'R{counts[sid]:02}'
            while (sid,rid) in used:
                counts[sid] += 1
                rid = f'R{counts[sid]:02}'
            used.add((sid,rid))
            t = {key:text(row.get(f)) for key,f in mapping.items() if f and key in MATERIAL and key not in ('response','response_b')}
            t.update(id=uid(),sample_id=sid,response_id=rid,response=text(row[col]),source_token=token,
                     source_row=i+1,source_answer=col,source_id=source,raw=row,review={},revisions=[],ai_records=[])
            if pair:
                t.update(response_b=text(row[second]),source_answer_b=second)
            items=rubric(t.get('rubric'))
            if items:t['case_items']=items
            tasks.append(t)
    if errors:
        raise HTTPException(422, {'message':f'发现 {len(errors)} 处问题，本批未导入','errors':errors})
    if body.get('randomize'):
        rng.shuffle(tasks)
    return tasks, dict(token=token,count=len(tasks),mapping=mapping,answers=answers,
                       randomized=bool(body.get('randomize')),balance_ab=balance,seed=seed)
