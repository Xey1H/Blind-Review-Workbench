import io, unittest
from openpyxl import Workbook
from backend.main import parse_file

class ImportFormats(unittest.TestCase):
    def test_chinese_csv_encodings(self):
        text='sample_id, question ,response\n1,中文问题,中文回答\n'
        for encoding in ('utf-8-sig','gb18030'):
            self.assertEqual(parse_file('a.csv',text.encode(encoding))[0]['question'],'中文问题')

    def test_empty_excel_tail_and_duplicate_headers(self):
        wb=Workbook();ws=wb.active
        ws.append([' sample_id ','question','response',None,None]);ws.append(['1','问题','回答',None,None])
        ws.cell(20,10).number_format='0'
        out=io.BytesIO();wb.save(out)
        self.assertEqual(parse_file('a.xlsx',out.getvalue()),[{'sample_id':'1','question':'问题','response':'回答'}])
        ws.cell(1,2).value='sample_id';out=io.BytesIO();wb.save(out)
        with self.assertRaises(ValueError):parse_file('a.xlsx',out.getvalue())

    def test_unnamed_data_column_is_not_silently_lost(self):
        wb=Workbook();ws=wb.active;ws.append(['question',None]);ws.append(['Q','important'])
        out=io.BytesIO();wb.save(out)
        with self.assertRaises(ValueError):parse_file('a.xlsx',out.getvalue())
