from itertools import combinations
import csv
import json
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np

if __package__:
    from .advanced import reliability, paired, holm
    from .agreement import agreement
    from .comparison import report,wilson


def correlation(values,lengths):
    if len(values)<2 or not np.ptp(values) or not np.ptp(lengths):return None
    return float(np.corrcoef(values,lengths)[0,1])


def valid(value):return value not in (None,'','unknown','na',[])


def judge(metric,records):
    key=metric['id'];kind=metric['scheme']['kind']
    triples=[(row['ratings'].get(key),row['ai'].get(key),row['length']) for row in records]
    triples=[(str(human),str(machine),length) for human,machine,length in triples if valid(human) and valid(machine)]
    if not triples:return None
    matrix=[[human,machine] for human,machine,_ in triples]
    result=agreement(metric,matrix,2)
    result['confusion']=dict(Counter(human+' → '+machine for human,machine in matrix))
    if kind in ('numeric','level','binary'):
        def score(value):return float({'yes':1,'no':0}.get(value,value))
        try:
            human,machine,lengths=zip(*[(score(human),score(machine),length) for human,machine,length in triples])
        except ValueError:return result
        result.update(mean_bias=float(np.mean(np.subtract(machine,human))),human_length=correlation(human,lengths),ai_length=correlation(machine,lengths))
        if kind=='level':result['icc']=agreement({'name':key,'scheme':{'kind':'numeric'}},matrix,2)['value']
    return result


def analyze(meta,records,raw,annotations,subgroups=True):
    marks=defaultdict(list)
    for item in annotations:marks[item['task']].append(item)
    rows=[];safety=defaultdict(dict);scores=defaultdict(list)
    for entry in records:
        model=entry['model'];sample=entry['sample'];task=entry['task']
        row=dict(id=task,sample_id=sample,response_id=task,source_answer=model,multi_answer=True,
                 review=dict(ratings={key:{'value':value} for key,value in entry['ratings'].items()},annotations=marks[task]))
        if entry['other']:row.update(response_b=True,source_answer_b=entry['other'])
        if entry['risk'] and not entry['other']:
            safety[model][sample]=max(safety[model].get(sample,0),int(entry['risk']=='severe'))
        rows.append(row)
    project=dict(imports=meta.get('imports',[]),allocation=meta.get('allocation'),reviewer_count=meta.get('team_count',0),metrics=meta['metrics'],revealed_at=True,demo=meta.get('demo'))
    team=dict(adopted=[],reviewers=[],reviews={},metrics=meta.get('agreement_methods',[]))
    result=report(project,rows,team)
    result['safety']=[dict(model=model,n=len(values),severe=sum(values.values()),rate=sum(values.values())/len(values)) for model,values in safety.items()]
    result['safety_pairs']=[]
    for left,right in combinations(sorted(safety),2):
        common=sorted(safety[left].keys()&safety[right].keys())
        if common:result['safety_pairs'].append(dict(left=left,right=right,n=len(common),**paired([safety[left][key] for key in common],[safety[right][key] for key in common],'binary')))
    holm(result['safety_pairs'])
    result['judge']=[];result['agreement']=[]
    result['reviewer_pairs']=[]
    for row in raw:scores[row['task']].append(row)
    result['subgroups']=[];result['subgroup_pairs']=[];result['subgroup_ab']=[]
    if subgroups:
        subsets=defaultdict(list)
        for entry in records:
            if entry['specialty']!='All':subsets[entry['specialty']].append(entry)
        for group,subset in sorted(subsets.items()):
            summary=analyze(meta,subset,[],[],False)
            for key,source_key in [('subgroups','stats'),('subgroup_pairs','pairs'),('subgroup_ab','ab')]:
                result[key].extend(dict(group=group,**item) for item in summary[source_key])
    for metric in meta['metrics']:
        validation=judge(metric,records)
        if validation:result['judge'].append(validation)
        kind=metric['scheme']['kind']
        order={str(option['value']):index for index,option in enumerate(metric['scheme'].get('options',[]))}
        def normalize(value):
            if not valid(value):return None
            if kind=='level':return order.get(str(value))
            if kind=='numeric':return float(value)
            return str(sorted(map(str,value))) if isinstance(value,list) else str(value)
        units=[];matches=defaultdict(list)
        for group in scores.values():
            if len(group)<2:continue
            rated={row['reviewer']:normalize(row['ratings'].get(metric['id'])) for row in group}
            units.append(list(rated.values()))
            for left,right in combinations(sorted(rated),2):
                if rated[left] is not None and rated[right] is not None:
                    matches[left,right].append(rated[left]==rated[right])
        for (left,right),values in matches.items():
            low,high=wilson(sum(values),len(values))
            result['reviewer_pairs'].append(dict(metric=metric['name'],left=f'R{left+1}',right=f'R{right+1}',n=len(values),exact=sum(values)/len(values),low=low,high=high))
        if units:result['agreement'].append(dict(metric=metric['name'],**reliability(units,{'level':'ordinal','numeric':'interval'}.get(kind,'nominal'))))
    return result


def read_inputs(root,name):
    with (root/'data'/(name+'.csv')).open(encoding='utf-8-sig',newline='') as stream:
        return [{key:json.loads(value) for key,value in row.items()} for row in csv.DictReader(stream)]

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    meta=json.loads((root/'protocol_and_metadata.json').read_text(encoding='utf8'))
    VERSION=meta['version']
    def effective(row):return row['review']
    output=analyze(meta,*(read_inputs(root,name) for name in ('adjudicated_ratings','reviewer_raw_ratings','annotations')))
    print(json.dumps(output,allow_nan=False,sort_keys=True))
