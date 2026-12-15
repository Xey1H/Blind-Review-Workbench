import os,tempfile,unittest
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='quality-')
from fastapi import HTTPException
from backend.quality import CASE,rubric,safety,inspect_rows,clean_rows
from backend.storage import validate_ratings

class Quality(unittest.TestCase):
    def test_rubric(self):
        row={'case_items':rubric('A(+3); B(-2)')}
        ratings={'case_rubric':{'selected':[0,1],'value':99}}
        validate_ratings({'metrics':[CASE]},ratings,True,row)
        self.assertEqual(ratings['case_rubric']['value'],33.33)
        self.assertEqual(ratings['case_rubric']['raw'],1)
        with self.assertRaises(HTTPException):safety({},dict(harm='severe'))

    def test_skip(self):
        parent=dict(CASE,id='parent',case_specific=False)
        child=dict(parent,id='child',condition=dict(parent='parent',op='ne',value='0'))
        values={'parent':{'value':0},'child':{'value':3}}
        validate_ratings({'metrics':[parent,child]},values,True)
        self.assertEqual(values['child'],{'exempt':True})

    def test_merge(self):
        rows=[dict(question='Q',GPT回答='one',Qwen回答=''),dict(question='Q',GPT回答='',Qwen回答='two')]
        mapping=dict(question='question',sample_id='')
        preview=inspect_rows(rows,list(rows[0]),mapping)
        self.assertEqual(len(preview['candidates']),2)
        self.assertEqual(preview['quality']['duplicate'],[2])
        self.assertEqual(len(clean_rows(rows,dict(mapping=mapping,answers=preview['candidates'],merge=True))),1)
