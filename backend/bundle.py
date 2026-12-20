import ast
import csv
import html
import io
import json
from pathlib import Path
from .comparison import source
from .reproduce import analyze
from .storage import effective,dump
from .version import VERSION
from .figures import figures


def inputs(project,rows,team):
    adopted={(item['sample_id'],item['response_id'],item['metric_id']):item['value'] for item in team['adopted']}
    samples={key:index for index,key in enumerate(sorted({row['sample_id'] for row in rows}))}
    records=[];raw=[];marks=[];generation={}
    def values(review):return {key:rating.get('value') for key,rating in review.get('ratings',{}).items()}
    for row in rows:
        if row.get('control') or row.get('is_calibration'):continue
        task=len(records);sample=row['sample_id'];code=row.get('code',row['id'])
        reviews=team['reviews'].get(code,[]) if team['reviewers'] else [effective(row)]
        ratings={metric['id']:adopted.get((sample,row['response_id'],metric['id'])) for metric in project['metrics']} if team['reviewers'] else values(effective(row))
        risks=[review.get('harm') for review in reviews]
        risk=next((value for value in ('severe','potential','none') if value in risks),None)
        ai=next((values(item['result']) for item in reversed(row.get('ai_records',[])) if item['operation']=='independent'),{})
        model=source(row)
        records.append(dict(task=task,specialty=row.get('specialty') or 'All',sample=samples[sample],model=model,other=source(row,'B') if row.get('response_b') else '',
                            ratings=ratings,risk=risk,ai=ai,length=len(row['response'])))
        for index,review in enumerate(reviews):
            reviewer=team['reviewers'].index(review['reviewer_id']) if team['reviewers'] and review.get('reviewer_id') in team['reviewers'] else index
            raw.append(dict(task=task,reviewer=reviewer,ratings=values(review),risk=review.get('harm')))
            for mark in review.get('annotations') or []:
                marks.append(dict(task=task,reviewer=reviewer,type=mark.get('type','Other'),severity=mark.get('severity',''),answer=mark.get('answer','A')))
        details=row.get('raw',{}).get('metadata')
        if isinstance(details,str):
            try:details=json.loads(details)
            except ValueError:details={}
        if isinstance(details,dict) and isinstance(details.get(model),dict):
            generation[str(task)]={key:details[model].get(key) for key in ('model','temperature','at','prompt_sha256')}
    meta=dict(version=VERSION,team_count=len(team['reviewers']),allocation=bool(project.get('allocation')),
              agreement_methods=[{'method':metric['method']} for metric in team['metrics']],metrics=project['metrics'],protocol=project.get('protocol_versions',[]),demo=project.get('demo'),
              mode=project.get('mode'),generation=generation,reviewers=len(team['reviewers']) or 1,
              imports=[{key:batch.get(key) for key in ('seed','randomized','balance_ab')} for batch in project.get('imports',[])])
    return meta,records,raw,marks


def table(rows):
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]) if rows else ['task','reviewer','type','severity','answer'])
    writer.writeheader()
    for row in rows:writer.writerow({key:dump(value) for key,value in row.items()})
    return stream.getvalue().encode('utf-8-sig')


def standalone_source(name):
    source=Path(__file__).with_name(name+'.py').read_text(encoding='utf8')
    lines=source.splitlines()
    for node in reversed(ast.parse(source).body):
        if isinstance(node,ast.If) and isinstance(node.test,ast.Name) and node.test.id=='__package__':
            del lines[node.lineno-1:node.end_lineno]
    return '\n'.join(lines)


def write_bundle(archive,inputs_data,xlsx):
    meta,records,raw,marks=inputs_data
    data=analyze(*inputs_data)
    for name,rows in zip(('adjudicated_ratings','reviewer_raw_ratings','annotations'),(records,raw,marks)):
        archive.writestr('data/'+name+'.csv',table(rows))
    archive.writestr('protocol_and_metadata.json',dump(meta))
    script='\n\n'.join(standalone_source(name) for name in ('advanced','agreement','comparison','reproduce'))
    archive.writestr('analysis/reproduce_analysis.py',script)
    tests=sorted({row['test'] for row in data['pairs']+data['safety_pairs'] if row.get('test')})
    if data['overall']:tests.append('Friedman')
    design=dump(meta['imports'])
    english=f"BioReview {VERSION}: {len(records)} anonymous tasks, {meta['reviewers']} reviewer(s), mode {meta['mode']}. Design: {design}. "
    english+='Adjudicated ratings were used for disagreements; revised local ratings took precedence. Comparisons were paired by case. Means used percentile bootstrap intervals (2,000 resamples; seed 2026); proportions used Wilson intervals. Sign tests excluded ties. Holm adjustment was performed within test families. '
    english+='Additional tests: '+', '.join(tests)+'.'
    chinese=data['methods']+' 设计：'+design+'；模式：'+str(meta['mode'])+'。补充检验：'+'、'.join(tests)+'。'
    archive.writestr('methods_en.md',english);archive.writestr('methods_zh.md',chinese)
    sheets={key:value for key,value in data.items() if isinstance(value,list)}
    archive.writestr('statistics.xlsx',xlsx(sheets))
    content=['<!doctype html><meta charset="utf-8"><title>BioReview</title><style>body{font:15px system-ui;margin:4%}td,th{padding:6px;border-bottom:1px solid #93c5fd}</style><h1>BioReview</h1>',html.escape(english)]
    for key,rows in sheets.items():
        if not rows:continue
        columns=list(dict.fromkeys(column for row in rows for column in row))
        content.append('<h2>'+key+'</h2><table><tr>'+''.join('<th>'+html.escape(column)+'</th>' for column in columns)+'</tr>')
        for row in rows:content.append('<tr>'+''.join('<td>'+html.escape(str(row.get(column,'')))+'</td>' for column in columns)+'</tr>')
        content.append('</table>')
    for key,figure in figures(data,True).items():
        archive.writestr('figures/'+key+'.svg',figure);content.append(figure)
    archive.writestr('report.html',''.join(content))
