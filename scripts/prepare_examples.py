"""Generate distributable spreadsheet/long-table examples from fictional source data."""
import csv,json
from pathlib import Path
from openpyxl import Workbook
root=Path(__file__).resolve().parent.parent/'examples'
clinical=json.loads((root/'clinical.json').read_text(encoding='utf-8'))
wb=Workbook();ws=wb.active;ws.title='虚构医学问答'
fields=['sample_id','question','response_id','response','context','reference_answer','evidence','specialty','instructions'];ws.append(fields)
for i,row in enumerate(clinical):ws.append([f'S{i+1:03}' if f=='sample_id' else 'R01' if f=='response_id' else row.get(f,'') for f in fields])
ws.freeze_panes='A2';wb.save(root/'clinical_qa.xlsx')
evidence=json.loads((root/'evidence.json').read_text(encoding='utf-8'))
(root/'evidence_review.jsonl').write_text('\n'.join(json.dumps({'sample_id':f'E{i+1:03}','response_id':'R01',**r},ensure_ascii=False) for i,r in enumerate(evidence)),encoding='utf-8')
pairwise=json.loads((root/'pairwise.json').read_text(encoding='utf-8'))
with (root/'pairwise_review.csv').open('w',encoding='utf-8-sig',newline='') as out:
    w=csv.DictWriter(out,fieldnames=['sample_id','question','answer_A','answer_B','context','instructions']);w.writeheader()
    for i,r in enumerate(pairwise):w.writerow({'sample_id':f'P{i+1:03}','question':r['question'],'answer_A':r['response'],'answer_B':r['response_b'],'context':r.get('context',''),'instructions':r.get('instructions','')})
wb=Workbook();wb.active.append(fields);wb.save(root/'import_template.xlsx')
print('Generated XLSX, JSONL, CSV and blank XLSX template.')
