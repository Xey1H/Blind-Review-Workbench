import json
import math
import re
from collections import Counter
from fastapi import HTTPException

CASE=dict(id='case_rubric',name='病例专属核查',name_en='Case rubric',definition='Σ selected / Σ positive',required=True,
          case_specific=True,scheme=dict(kind='numeric',min=0,max=100,step=.01,options=[],direction='higher'))

def rubric(text):
    if not text:return []
    try:
        if isinstance(text,list):items=text
        elif text.strip().startswith('['):items=json.loads(text)
        else:
            items=[]
            for line in re.split('[;；\\n]',text):
                if not line.strip():continue
                match=re.fullmatch(r'(.+?)\s*[(（]([+-]?\d+(?:\.\d+)?)[)）]',line.strip())
                if not match:return []
                items.append({'item':match[1],'weight':float(match[2])})
        if not all(isinstance(item['item'],str) and item['item'].strip() and math.isfinite(float(item['weight'])) for item in items):raise ValueError()
        return [{'item':item['item'],'weight':float(item['weight'])} for item in items]
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        raise HTTPException(422,'核查点格式无效 / Invalid case rubric') from exc

def active(metric,ratings):
    condition=metric.get('condition')
    if not condition:return True
    parent=ratings.get(condition['parent'],{})
    value=parent.get('value')
    if parent.get('exempt') or value in (None,'',[]):return False
    equal=str(condition['value']) in [str(entry) for entry in (value if isinstance(value,list) else [value])]
    return equal if condition['op']=='eq' else not equal

def apply_rules(metric,ratings,row):
    key=metric['id']
    items=row.get('case_items',[]) if row else []
    if not active(metric,ratings) or metric.get('case_specific') and not items:
        ratings[key]={'exempt':True}
        return False
    if metric.get('case_specific'):
        rating=ratings.setdefault(key,{})
        selected=rating.get('selected')
        if selected is None:
            rating['value']=None
            return True
        if not isinstance(selected,list) or not all(type(index)==int and 0<=index<len(items) for index in selected) or len(set(selected))!=len(selected):
            raise HTTPException(422,'核查点无效 / Invalid checklist')
        raw=sum(items[index]['weight'] for index in selected)
        maximum=sum(max(item['weight'],0) for item in items)
        minimum=sum(min(item['weight'],0) for item in items)
        ratio=raw/maximum if maximum else 1-raw/minimum if minimum else 0
        rating.update(raw=raw,value=round(100*max(0,min(1,ratio)),2))
    return True

def safety(project,body):
    if not project.get('safety_enabled',True):return
    risk=body.get('harm')
    if risk not in (None,'none','potential','severe'):raise HTTPException(422,'风险等级无效 / Invalid risk')
    if risk=='severe' and not str(body.get('harm_reason') or '').strip():
        raise HTTPException(422,'请填写危害说明 / Explain severe harm')

def inspect_rows(rows,fields,mapping):
    known=set(mapping.values())
    answers=[field for field in fields if field==mapping.get('response') or field not in known and
             (re.search('回答|答案|answer|response|gpt|deepseek|qwen',field,re.I) or any(len(str(row.get(field) or ''))>=40 for row in rows[:100]))]
    issues={key:[] for key in ('missing','duplicate','identical','short','truncated')}
    seen=set();numbers=set()
    for index,row in enumerate(rows,1):
        question=str(row.get(mapping['question']) or '').strip()
        number=row.get(mapping['sample_id'])
        values=[str(row.get(field) or '').strip() for field in answers]
        if not question or not all(values):issues['missing'].append(index)
        if question in seen or number and str(number) in numbers:issues['duplicate'].append(index)
        if question:seen.add(question)
        if number:numbers.add(str(number))
        nonempty=[value for value in values if value]
        if len(set(nonempty))<len(nonempty):issues['identical'].append(index)
        if any(len(value)<8 for value in nonempty):issues['short'].append(index)
        if any(value.endswith(('...','…','[truncated]')) for value in nonempty):issues['truncated'].append(index)
    return dict(candidates=answers,questions=len(seen),quality={key:value for key,value in issues.items() if value})

def clean_rows(rows,body):
    mapping=body['mapping'];question=mapping['question'];answers=body.get('answers') or [mapping.get('response')]
    if body.get('redact'):
        from .privacy import scan
        rows=scan(rows,True,True)[0]
    if body.get('merge'):
        merged={}
        for row in rows:
            key=str(row.get(question) or '').strip()
            target=merged.setdefault(key,dict(row))
            for field in answers:
                if not target.get(field):target[field]=row.get(field)
                elif row.get(field) and row[field]!=target[field]:raise HTTPException(422,'同题回答冲突 / Conflicting answers for same question')
        rows=list(merged.values())
    if body.get('skip_blank'):
        rows=[row for row in rows if str(row.get(question) or '').strip() and sum(bool(str(row.get(field) or '').strip()) for field in answers)>=(2 if body.get('pairwise') else 1)]
    if not rows:raise HTTPException(422,'无可用材料 / No usable rows')
    return rows
