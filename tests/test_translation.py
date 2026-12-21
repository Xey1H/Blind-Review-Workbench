import os,tempfile,json,unittest,socket
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='bioreview-translation-')
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock,patch
from backend.main import app,task,save_task
from backend.offline_translation import translate_fields, OfflineTranslationUnavailable

class TranslationFlow(unittest.TestCase):
    def test_scoped_translation(self):
        with TestClient(app) as c:
            p=c.post('/api/projects',json={'name':'翻译隔离验收'}).json();base='/api/projects/'+p['id']
            rows=[{'sample_id':'T1','question':'What does this placeholder mean?','context':'Fictional software test.','response':'This is a fictional answer for UI testing.','model_name':'SECRET_MODEL'}]
            v=c.post(base+'/preview',files={'file':('test.json',json.dumps(rows).encode(),'application/json')}).json()
            self.assertEqual(c.post(base+'/import',json={'token':v['token'],'mapping':v['mapping']}).status_code,200)
            tid=c.get(base+'/tasks').json()[0]['id'];url=base+'/tasks/'+tid+'/translate'
            data={'scope':'source'}
            def concurrent(material):
                self.assertEqual(set(material),{'question','context'});self.assertNotIn('SECRET_MODEL',str(material))
                latest=task(p['id'],tid);latest['review']={'status':'draft','ratings':{},'notes':'翻译等待期间的医生记录'};save_task(p['id'],latest)
                return {'question':'这个占位符是什么意思？','context':'虚构软件测试。'}
            with patch('backend.main.translate_fields',side_effect=concurrent) as model, patch('backend.main.call_model',new=AsyncMock(side_effect=AssertionError('External API forbidden'))) as external:
                result=c.post(url,json=data);self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(c.post(url,json=data).status_code,200);self.assertEqual(model.call_count,1);external.assert_not_called()
                self.assertEqual(result.json()['engine'],'local')
            t=c.get(base+'/tasks').json()[0]
            self.assertEqual(t['question'],rows[0]['question']);self.assertEqual(t['response'],rows[0]['response']);self.assertEqual(t['review']['notes'],'翻译等待期间的医生记录')
            self.assertEqual(c.get(base).json()['mode'],'strict')
            with patch('backend.main.translate_fields',return_value={'response':'这是软件界面测试用的虚构回答。'}):
                self.assertEqual(c.post(url,json={**data,'scope':'answer'}).status_code,200)
            with patch('backend.main.translate_fields',return_value={'question':'缺少字段'}):
                self.assertEqual(c.post(url,json={**data,'refresh':True}).status_code,500)
            with patch('backend.main.translate_fields',side_effect=OfflineTranslationUnavailable('未安装模型')):
                self.assertEqual(c.post(url,json={**data,'refresh':True}).status_code,503)
            t=c.get(base+'/tasks').json()[0];self.assertEqual(t['translations']['source']['fields']['question'],'这个占位符是什么意思？');self.assertEqual(len(t['ai_records']),2)
            self.assertIn('translation',c.get(base+'/export/jsonl').text)
        print('PASS: local engine only, scoped fields, cache, originals, concurrent review, failure and exports.')

    def test_real_inference_without_network(self):
        text='## Study outcome\n\nThe study did not report mortality outcomes.\n\n- Blood pressure was 125/78 mmHg.\n- [Read more](https://example.org/study?x=1)\n\n```python\nprint("Do not translate code")\n```\n中文材料保持原样。\n'
        try:
            with patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')):
                translated=translate_fields({'response':text})['response']
        except OfflineTranslationUnavailable:
            self.skipTest('Offline translation model not installed in this environment')
        self.assertIn('死亡率',translated);self.assertIn('125/78',translated);self.assertIn('mmHg',translated)
        self.assertIn('](https://example.org/study?x=1)',translated);self.assertIn('```python\nprint("Do not translate code")\n```',translated)
        self.assertIn('中文材料保持原样。',translated);self.assertTrue(translated.startswith('## '));self.assertNotIn('▁',translated)
        print('PASS: real CPU translation with all socket connections blocked; Markdown, URLs, code and numeric values retained.')

if __name__=='__main__':unittest.main()
