"""One focused acceptance test, isolated from the user's database."""
import csv, io, json, os, tempfile, unittest, zipfile
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='bioreview-test-')
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from unittest.mock import AsyncMock, patch
from backend.main import app, conn, DB
from backend.presets import scheme
from backend.bookmarks import default_bookmarks

class CoreFlow(unittest.TestCase):
    def test_api_key_format_before_save_or_request(self):
        settings={'provider':'DeepSeek','base_url':'https://example.invalid','model':'test','timeout':60,'temperature':.1}
        with TestClient(app) as c, patch('backend.main.keyring.set_password') as save_key:
            for invalid in ['请填写你的密钥','sk-abc def','sk-abc\ndef','   ']:
                with self.subTest(invalid=invalid):
                    r=c.put('/api/settings',json={**settings,'api_key':invalid})
                    self.assertEqual(r.status_code,422)
                    self.assertIn('API Key',r.json()['detail'])
                    self.assertNotIn(invalid,r.json()['detail'])
            save_key.assert_not_called()
            self.assertEqual(c.put('/api/settings',json={**settings,'api_key':'  sk-example-test  '}).status_code,200)
            save_key.assert_called_once_with('BioReview','api','sk-example-test')
            self.assertEqual(c.put('/api/settings',json={**settings,'api_key':''}).status_code,200)
            self.assertEqual(save_key.call_count,1)
        with TestClient(app) as c, patch('backend.main.get_settings',return_value=settings), patch('backend.main.keyring.get_password',return_value='错误示例密钥'), patch('backend.main.httpx.AsyncClient') as client:
            r=c.post('/api/settings/test')
            self.assertEqual(r.status_code,422)
            self.assertIn('API Key 格式无效',r.json()['detail'])
            self.assertNotIn('JSON',r.json()['detail'])
            client.assert_not_called()

    def test_model_connection_feedback(self):
        import httpx
        settings={'provider':'DeepSeek','base_url':'https://example.invalid','model':'test','timeout':60,'temperature':.1}
        request=httpx.Request('POST','https://example.invalid/chat/completions')
        cases=[(httpx.ReadTimeout('PRIVATE_KEY_MUST_NOT_LEAK'), '超时'),
               (httpx.ConnectError('PRIVATE_KEY_MUST_NOT_LEAK'), '无法连接'),
               (httpx.Response(401,request=request),'API Key'),
               (httpx.Response(402,request=request),'额度不足'),
               (httpx.Response(404,request=request),'模型名称'),
               (httpx.Response(429,request=request),'限制'),
               (httpx.Response(200,request=request,json={'choices':[{'message':{'content':'not json'}}]}),'JSON')]
        with TestClient(app) as c, patch('backend.main.get_settings',return_value=settings), patch('backend.main.keyring.get_password',return_value='mock-key'):
            for outcome,expected in cases:
                with self.subTest(expected=expected), patch('backend.main.httpx.AsyncClient') as factory:
                    post=AsyncMock(side_effect=outcome) if isinstance(outcome,Exception) else AsyncMock(return_value=outcome)
                    factory.return_value.__aenter__.return_value.post=post
                    r=c.post('/api/settings/test')
                    self.assertEqual(r.status_code,502)
                    self.assertIn(expected,r.json()['detail'])
                    self.assertNotIn('PRIVATE_KEY_MUST_NOT_LEAK',r.text)
            with patch('backend.main.httpx.AsyncClient') as factory:
                factory.return_value.__aenter__.return_value.post=AsyncMock(return_value=httpx.Response(200,request=request,json={'choices':[{'message':{'content':'{"connected":true}'}}]}))
                self.assertEqual(c.post('/api/settings/test').json(),{'connected':True})

    def test_checklist_api_and_excel(self):
        from backend.main import save_task
        with TestClient(app) as c:
            p=c.post('/api/projects',json={'name':'清单接口测试'}).json()
            base='/api/projects/'+p['id']
            metric=p['metrics'][0]['id']
            for i,value in enumerate(['1','3']):
                save_task(p['id'],{'id':p['id']+str(i),'sample_id':'S'+str(i),'response_id':'R01','question':'=2+3',
                                 'raw':{'model':'SECRET_IDENTITY'},'review':{'status':'completed','ratings':{metric:{'value':value}}}})
            snapshot=c.get(base+'/checklist').json()
            self.assertEqual(snapshot['statistics'][0]['mean'],2)
            self.assertEqual(snapshot['statistics'][0]['variance'],2)
            self.assertNotIn('SECRET_IDENTITY',str(snapshot))
            wb=load_workbook(io.BytesIO(c.get(base+'/checklist.xlsx').content))
            self.assertEqual(wb.sheetnames,['评审清单','指标统计','统计口径'])
            self.assertEqual(wb['指标统计']['I2'].value,2)
            sheet=wb['评审清单']
            self.assertEqual(sheet['H2'].data_type,'s')
            self.assertEqual(sheet['I2'].value,1)
            self.assertEqual(sheet.freeze_panes,'A2')
            self.assertEqual(c.get(base+'/checklist?basis=bad').status_code,422)
            self.assertEqual(c.get('/api/projects/missing/checklist').status_code,404)
            c.delete(base)

    def test_bookmark_upgrade_preserves_customizations(self):
        with TestClient(app) as c:
            p=c.post('/api/projects',json={'name':'旧版书签迁移'}).json()
            custom={'id':'custom','name':'我的资料','url':'https://example.org/notes'}
            pubmed={'id':'my-pubmed','name':'我的 PubMed','url':'https://pubmed.ncbi.nlm.nih.gov'}
            edited={'id':'quest','name':'自定义 QUEST','url':'https://example.org/quest'}
            p.pop('bookmarks_version')
            p['bookmarks']=[{'id':'quest','name':'QUEST','url':'https://doi.org/10.1038/s41746-024-01258-7'},custom,pubmed,edited]
            with conn() as db:
                db.execute('UPDATE projects SET body=? WHERE id=?',(json.dumps(p),p['id']))
            listed=next(v for v in c.get('/api/projects').json() if v['id']==p['id'])
            links=c.get('/api/projects/'+p['id']).json()['bookmarks']
            self.assertEqual(listed['bookmarks'],links)
            self.assertEqual(len(links),8)
            self.assertEqual(links[1],pubmed)
            self.assertEqual(links[-2:],[custom,edited])
            self.assertEqual(len({b['id'] for b in links}),8)
            c.patch('/api/projects/'+p['id'],json={'bookmarks':[]})
            self.assertEqual(c.get('/api/projects/'+p['id']).json()['bookmarks'],[])

    def test_end_to_end(self):
        with TestClient(app) as c:
            appearance={'theme':'dark','background':'/backgrounds/ridge.svg','widgets':{'resources':False},'columns':4}
            self.assertEqual(c.put('/api/appearance',json=appearance).status_code,200)
            self.assertEqual(c.get('/api/appearance').json(),appearance)
            self.assertEqual(c.post('/api/backgrounds',files={'file':('fake.png',b'not an image','image/png')}).status_code,422)
            import base64
            png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
            url=c.post('/api/backgrounds',files={'file':('background.png',png,'image/png')}).json()['url']
            self.assertEqual(c.get(url).content,png)
            self.assertIn('memory_total',c.get('/api/system').json())
            p=c.post('/api/projects',json={'name':'验收项目','reviewer_id':'R-007'}).json(); base='/api/projects/'+p['id']
            links=[{'id':'paper','name':'参考资料','url':'https://example.org/paper','group':'研究'}]
            self.assertEqual(p['bookmarks'],default_bookmarks())
            self.assertEqual(c.patch(base,json={'bookmarks':links}).status_code,200)
            other=c.post('/api/projects',json={'name':'独立书签项目'}).json()
            self.assertEqual(c.get('/api/projects/'+other['id']).json()['bookmarks'],default_bookmarks())
            self.assertEqual(c.get(base).json()['bookmarks'],links)
            self.assertEqual(c.patch(base,json={'bookmarks':[{**links[0],'url':'javascript:alert(1)'}]}).status_code,422)
            self.assertEqual(c.patch(base,json={'bookmarks':[]}).status_code,200)
            self.assertEqual(c.get(base).json()['bookmarks'],[])
            content='sample_id,question,response_id,response,model_name\nS001,虚构问题,R01,匿名回答,SECRET_MODEL\n'
            r=c.post(base+'/preview',files={'file':('actual_import.csv',content.encode('utf-8'),'text/csv')}); self.assertEqual(r.status_code,200,r.text); prev=r.json()
            self.assertIn('model_name',prev['identity_fields'])
            r=c.post(base+'/import',json={'token':prev['token'],'mapping':prev['mapping']}); self.assertEqual(r.status_code,200,r.text)
            ms=[p['metrics'][0],{'id':'custom_risk','name':'自定义风险','definition':'虚构测试','required':True,'reason_required':True,'low_reason':False,'scheme':scheme('binary')}]
            self.assertEqual(c.patch(base,json={'metrics':ms}).status_code,200)
            ts=c.get(base+'/tasks').json(); self.assertEqual(len(ts),1); self.assertNotIn('SECRET_MODEL',json.dumps(ts)); tid=ts[0]['id']
            rv={'ratings':{ms[0]['id']:{'value':'5','reason':'完整'},'custom_risk':{'value':'no','reason':'未发现'}},'status':'completed','flag':True,'annotations':[{'text':'回答','type':'其他','severity':'一般','reason':'测试'}],'notes':'验收记录'}
            self.assertEqual(c.put(base+f'/tasks/{tid}/review',json=rv).status_code,200)
            self.assertEqual(c.patch(base,json={'metrics':ms}).status_code,409)
            self.assertEqual(c.get(base+'/tasks').json()[0]['review']['notes'],'验收记录')
            self.assertTrue(c.get(base).json()['locked'])
            self.assertEqual(c.post(base+f'/tasks/{tid}/ai',json={'operation':'independent','consent':True}).status_code,403)
            c.patch(base,json={'mode':'assisted'})
            with patch('backend.main.call_model',new=AsyncMock(side_effect=__import__('fastapi').HTTPException(502,'模拟API失败'))):
                self.assertEqual(c.post(base+f'/tasks/{tid}/ai',json={'operation':'evidence','consent':True}).status_code,502)
            rv['notes']='API失败后人工评分继续';self.assertEqual(c.put(base+f'/tasks/{tid}/review',json=rv).status_code,200)
            c.patch(base,json={'mode':'independent'})
            with patch('backend.main.call_model',new=AsyncMock(return_value={'ratings':{ms[0]['id']:{'value':'4','reason':'模拟理由'},'custom_risk':{'value':'no','reason':'模拟理由'}}})):
                self.assertEqual(c.post(base+f'/tasks/{tid}/ai',json={'operation':'independent','consent':True}).status_code,200)
            self.assertEqual(c.put(base+f'/tasks/{tid}/review',json=rv).status_code,409)
            self.assertEqual(c.post(base+f'/tasks/{tid}/revision',json={**rv,'flag':False,'opinion':'复核意见'}).status_code,200)
            self.assertEqual(c.get(base+'/checks').json()[0]['issues'],[])
            csvrows=list(csv.DictReader(io.StringIO(c.get(base+'/export/csv').content.decode('utf-8-sig'))));self.assertEqual(len(csvrows),4);self.assertEqual(csvrows[0]['sample_id'],'S001');self.assertEqual(csvrows[1]['metric_id'],'custom_risk');self.assertEqual(csvrows[0]['reviewer_id'],'R-007')
            wb=load_workbook(io.BytesIO(c.get(base+'/export/xlsx').content));self.assertEqual(len(wb.sheetnames),6);self.assertIn('custom_risk',[x.value for x in wb['评审结果'][1]])
            line=json.loads(c.get(base+'/export/jsonl').content.decode());self.assertEqual(line['sample_id'],'S001');self.assertEqual(line['review']['ratings']['custom_risk']['value'],'no');self.assertEqual(line['revised_review']['opinion'],'复核意见');self.assertTrue(line['disagreement'])
            self.assertEqual(c.get(base+'/export/zip?include_raw=true').status_code,409)
            self.assertEqual(c.post(base+'/reveal',json={'name':p['name']}).status_code,200)
            z=zipfile.ZipFile(io.BytesIO(c.get(base+'/export/zip?include_raw=true').content));self.assertIn('review_report.html',z.namelist());self.assertTrue(any(n.startswith('originals/') for n in z.namelist()));self.assertNotIn('api_key',z.read('review_config.json').decode())
            with conn() as db:self.assertEqual(db.execute('SELECT count(*) FROM tasks WHERE project_id=?',(p['id'],)).fetchone()[0],1)
            # Blank, unknown and not applicable remain distinct in exports.
            for kind in ('clinical','evidence','pairwise','smart_ckd','llm_dx_rct'):self.assertEqual(c.post('/api/demo/'+kind).status_code,200)
            for kind in ('smart_ckd','llm_dx_rct'):
                jdemo=c.post('/api/demo/'+kind).json();jtasks=c.get('/api/projects/'+jdemo['id']+'/tasks').json()
                self.assertEqual(len(jtasks),6);self.assertNotIn('示例模型',json.dumps(jtasks,ensure_ascii=False))
            demo=c.post('/api/demo/clinical').json();demo_base='/api/projects/'+demo['id'];before=c.get(demo_base+'/tasks').json()
            c.put(demo_base+'/tasks/'+before[0]['id']+'/review',json={'ratings':{},'notes':'顺序稳定性','status':'draft','annotations':[],'flag':False})
            self.assertEqual([t['id'] for t in c.get(demo_base+'/tasks').json()],[t['id'] for t in before])
            # Every required input parser is exercised with real bytes.
            from backend.main import parse_file
            self.assertEqual(parse_file('x.json',b'[{"question":"q","response":"r"}]')[0]['response'],'r')
            self.assertEqual(len(parse_file('x.jsonl',b'{"question":"q","response":"r"}\n')),1)
            from openpyxl import Workbook
            sheet=Workbook();sheet.active.append(['question','response']);sheet.active.append(['q','r']);out=io.BytesIO();sheet.save(out)
            self.assertEqual(parse_file('x.xlsx',out.getvalue())[0]['response'],'r')
            self.assertEqual(parse_file('x.md',b'# answer')[0]['response'],'# answer')
        print('PASS: import -> custom scale -> submit -> reopen -> API failure -> independent AI mock -> revision -> XLSX/CSV/JSONL/ZIP')

if __name__=='__main__': unittest.main()
