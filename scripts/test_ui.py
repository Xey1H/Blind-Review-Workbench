"""Optional browser regression test using Playwright, an isolated database and a free loopback port."""
from pathlib import Path
import os
import json
import sqlite3
import uuid
import socket
import subprocess
import tempfile
import time
from urllib.request import ProxyHandler,build_opener
urlopen=build_opener(ProxyHandler({})).open
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
python=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
with socket.socket() as s:
    s.bind(('127.0.0.1',0))
    port=s.getsockname()[1]
url=f'http://127.0.0.1:{port}'
with tempfile.TemporaryDirectory() as tmp:
    process=subprocess.Popen([str(python),'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port),'--log-level','error'],
                             cwd=root,env=dict(os.environ,BIOREVIEW_DATA=tmp))
    try:
        for i in range(24):
            try:
                urlopen(url+'/api/version',timeout=1).close()
                break
            except OSError:time.sleep(.25)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            page=browser.new_page(viewport={'width':1440,'height':950})
            page.set_default_timeout(6000)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url,wait_until='domcontentloaded',timeout=15000)
            def click(text):
                page.get_by_text(text,exact=True).first.click()
            def check_color(selector, prop, value):
                expect(page.locator(selector).first).to_have_css(prop, value)
            def snapshot(label):
                if os.getenv('BIOREVIEW_CAPTURE'):
                    page.screenshot(path=str(root/'build'/(label+'.png')))
                    page.set_viewport_size({'width':390,'height':844})
                    page.wait_for_timeout(200)
                    page.screenshot(path=str(root/'build'/(label+'-mobile.png')))
                    page.set_viewport_size({'width':1440,'height':950})
            page.locator('.hp-create').wait_for()
            starter='从摘要到结论 · 证据盲评'
            page.get_by_text(starter,exact=True).wait_for()
            assert page.locator('.hp-project-card').count()==1
            assert 'moonlit-rooftop.jpg' in page.locator('.hp-background').get_attribute('style')
            check_color('.hp-create','background-color','rgb(37, 99, 235)')
            assert not page.locator('.hp-filter, .hp-card-stats').count()
            snapshot('home')
            click(starter)
            page.locator('.hp-practice').wait_for()
            expect(page.get_by_text('继续练习',exact=True)).to_have_count(1)
            snapshot('starter')
            click('继续练习')
            page.locator('.workbench-bottom').wait_for()
            check_color('.task-toolbar','background-color','rgb(16, 21, 30)')
            check_color('.answer-pane','background-color','rgb(24, 33, 47)')
            check_color('.material-block h3','color','rgb(147, 173, 200)')
            check_color('.metric-step-track button.active','background-color','rgb(37, 99, 235)')
            page.get_by_label('明亮工作区',exact=True).click()
            check_color('.feature-content','background-color','rgb(241, 244, 249)')
            check_color('.source-pane','background-color','rgb(241, 244, 249)')
            check_color('.answer-pane','background-color','rgb(247, 249, 252)')
            check_color('.task-toolbar','background-color','rgb(233, 238, 245)')
            check_color('.metric-reason','background-color','rgb(251, 252, 254)')
            check_color('.metric-step-track button.active','background-color','rgb(29, 78, 216)')
            page.get_by_label('暗色工作区',exact=True).click()
            check_color('.rating-pane','background-color','rgb(20, 27, 38)')
            assert 'DEMO-003' in page.locator('.task-toolbar select').first.locator('option:checked').inner_text()
            click('返回项目')
            click('全部项目')
            click('API 与软件设置')
            page.get_by_text('模型 API',exact=True).wait_for()
            compatibility=page.locator('details.form-panel').filter(has=page.get_by_text('模型 API',exact=True))
            expect(compatibility).not_to_have_attribute('open','')
            click('模型 API')
            expect(compatibility.get_by_role('combobox',name='服务商',exact=True)).to_have_value('DeepSeek')
            expect(page.get_by_label('采样温度')).to_be_hidden()
            snapshot('settings')
            click('高级参数')
            expect(page.get_by_label('采样温度')).to_be_visible()
            assert not page.get_by_text('安装更新包').count()
            click('全部项目')
            page.locator('.hp-create').click()
            check_color('.modal','background-color','rgb(20, 27, 38)')
            assert page.get_by_text('完整盲评练习',exact=True).is_visible()
            click('临床问答')
            page.locator('.workbench-bottom').wait_for()
            page.locator('.task-toolbar input[type=checkbox]').first.check()
            page.locator('textarea[placeholder="记录需要复查的疑点"]').fill('test reason')
            page.wait_for_timeout(1550)
            click('清单')
            page.get_by_text('test reason',exact=False).first.wait_for()
            expect(page.locator('.checklist-caption')).to_have_count(0)
            page.get_by_label('搜索评审清单').fill('DEMO')
            expect(page.locator('.checklist-caption')).to_be_visible()
            click('复核')
            page.get_by_text('进入工作台',exact=True).first.click()
            page.locator('.workbench-bottom').wait_for()
            click('返回项目')
            click('评审配置')
            page.locator('.scale-item').first.wait_for()
            assert not page.locator('.scale-item[open]').count()
            expect(page.locator('.scale-rule')).to_have_count(1)
            snapshot('scale')
            page.locator('.scale-item summary').first.click()
            page.locator('.scale-item .checkbox-row').first.get_by_text('必填',exact=True).click()
            expect(page.locator('.scale-rule-detail').first).to_contain_text('选填')
            page.locator('.scale-item .checkbox-row').first.get_by_text('必填',exact=True).click()
            page.locator('.scale-item summary').first.click()
            click('项目阅读与标注')
            click('错误类型')
            page.locator('textarea[aria-label="错误类型"]').fill('example')
            click('保存分类')
            page.get_by_text('已保存',exact=True).first.wait_for()
            click('返回项目')
            click('材料导入')
            page.locator('.upload-zone input').set_input_files({'name':'example.csv','mimeType':'text/csv',
                'buffer':b'sample_id,question,response\nX01,Example question?,ChatGPT 13800000000'})
            click('脱敏并重新预览')
            page.get_by_text('redacted.json',exact=True).wait_for()
            assert '13800000000' not in page.locator('body').inner_text()
            click('返回项目')
            click('全部项目')
            page.locator('.hp-create').click()
            assert page.get_by_text('A/B 对比',exact=True).is_visible()
            page.locator('.modal input').first.fill('Workflow')
            click('创建项目')
            page.locator('.hp-next').get_by_text('材料导入',exact=True).wait_for()
            snapshot('project')
            assert not page.locator('.hp-project-bookmarks[open]').count()
            page.locator('.hp-edit-title').click()
            page.get_by_label('项目名称',exact=True).fill('Trial')
            page.get_by_label('评审者编号',exact=True).fill('QA1')
            page.get_by_label('项目说明',exact=True).fill('Scope')
            expect(page.get_by_text('历史评价保留原编号',exact=True)).to_be_visible()
            expect(page.get_by_placeholder('再次输入口令')).to_be_hidden()
            click('项目备份')
            expect(page.get_by_placeholder('再次输入口令')).to_be_visible()
            click('项目备份')
            click('保存基本信息')
            page.get_by_text('项目资料已保存',exact=True).first.wait_for()
            click('返回项目')
            page.locator('.hp-edit-title',has_text='Trial').wait_for()
            click('盲评工作台')
            click('前往导入材料')
            click('只有题库 · 生成回答')
            page.locator('.upload-zone input').set_input_files({'name':'quiz.csv','mimeType':'text/csv','buffer':b'question\nTest?'})
            page.locator('.import-panel textarea').wait_for()
            assert not page.get_by_text('确认导入',exact=True).count()
            click('上传已有问答表')
            table={'name':'plain.csv','mimeType':'text/csv','buffer':b'question,response\nExample?,First\nNext?,Second'}
            page.locator('.upload-zone input').set_input_files(table)
            page.get_by_text('plain.csv',exact=True).wait_for()
            snapshot('import')
            click('确认导入')
            expect(page.get_by_label('搜索已导入任务')).to_be_hidden()
            click('查找已导入任务')
            expect(page.get_by_label('搜索已导入任务')).to_be_visible()
            click('撤销最后一批导入')
            click('撤销导入')
            page.locator('.import-success').wait_for(state='hidden')
            page.locator('.upload-zone input').set_input_files(table)
            click('确认导入')
            click('下一步 · 确认评审量表')
            click('确认量表并开始盲评')
            page.locator('.workbench-bottom').wait_for()
            click('清单')
            page.locator('.review-checklist select').first.select_option('original')
            click('报告与成果导出')
            assert page.get_by_label('评价来源').input_value()=='original'
            with page.expect_download() as book:
                click('下载清单 Excel')
            assert book.value.suggested_filename=='review_checklist.xlsx'
            click('原始记录')
            with page.expect_download() as raw:
                click('完整评审工作簿')
            assert raw.value.suggested_filename=='completed_review.xlsx'
            click('多人一致性')
            click('前往多人协作')
            page.locator('input[placeholder*="R002"]').fill('R03')
            with page.expect_download() as assignment:
                click('生成任务包')
                click('锁定并生成')
            packet=assignment.value.path()
            click('返回项目')
            click('全部项目')
            click('导入与回收站')
            page.locator('input[accept*=".brtask"]:enabled').set_input_files(packet)
            page.get_by_text('回传评分',exact=True).wait_for()
            assert not page.get_by_text('报告与成果导出',exact=True).count()
            click('回传评分')
            with page.expect_download() as progress:
                click('导出进度（不含评分）')
            assert progress.value.suggested_filename.endswith('.brprogress')
            # Render the post-release report against a fully scored fixture.
            client=page.request
            p=client.post(url+'/api/projects',data={'name':'Report test'}).json()
            base=url+'/api/projects/'+p['id']
            m=p['metrics'][0]
            client.patch(base,data={'metrics':[m]})
            v=client.post(base+'/preview',multipart={'file':{'name':'q.csv','mimeType':'text/csv',
                'buffer':b'sample_id,question,Red,Blue\n1,Example?,one,two\n2,Example 2?,three,four'}}).json()
            assert client.post(base+'/import',data=dict(token=v['token'],mapping=v['mapping'],answers=['Red','Blue'])).ok
            for t in client.get(base+'/tasks').json():
                assert client.put(base+'/tasks/'+t['id']+'/review',data={'status':'completed','annotations':[],
                    'ratings':{m['id']:{'value':'4','reason':'QA'}}}).ok
            assert client.post(base+'/reveal',data={'name':'Report test'}).ok
            click('返回项目')
            click('全部项目')
            page.reload()
            page.locator('.hp-filter button').last.click()
            click('Report test')
            click('报告与成果导出')
            page.locator('.plot svg').wait_for()
            check_color('.chart-positive','fill','rgb(96, 165, 250)')
            snapshot('report')
            with page.expect_download() as comparison:
                click('下载模型比较 Excel')
            assert comparison.value.suggested_filename.endswith('.xlsx')
            click('配对比较')
            with page.expect_download() as info:
                click('导出 SVG 图')
            svg=info.value.path().read_bytes()
            assert b'<svg' in svg and b'fill="#ffffff"' in svg
            click('返回项目')
            click('全部项目')
            page.locator('.hp-create').click()
            click('A/B 对比')
            page.locator('.workbench-bottom').wait_for()
            if os.getenv('BIOREVIEW_LARGE'):
                database=sqlite3.connect(Path(tmp)/'bioreview.sqlite3')
                try:
                    with database:
                        pid=uuid.uuid4().hex
                        study=json.loads(database.execute('select body from projects order by rowid limit 1').fetchone()[0])
                        study.update(id=pid,name='Scale run',position=0,demo=None,description='',imports=[],locked=False)
                        database.execute('insert into projects values(?,?)',(pid,json.dumps(study)))
                        def synthetic(index):
                            task_id=uuid.uuid4().hex
                            case=dict(id=task_id,sample_id=f'CASE-{index:05}',response_id='R01',question='Synthetic question',response='Synthetic response '*30,review={},raw={},revisions=[],ai_records=[])
                            return task_id,pid,json.dumps(case)
                        database.executemany('insert into tasks values(?,?,?)',map(synthetic,range(10000)))
                finally:database.close()
                page.set_default_timeout(30000)
                page.goto(url)
                page.get_by_text('Scale run',exact=True).first.wait_for()
                start=time.perf_counter()
                click('Scale run')
                page.wait_for_function("document.querySelector('.hp-project-card')===null")
                page.goto(url+'/#/workbench')
                jump=page.get_by_label('跳至任务',exact=True)
                jump.wait_for()
                opened=time.perf_counter()
                jump.fill('10000');jump.press('Enter')
                selector=page.locator('.task-position select')
                expect(selector).to_have_value('9999')
                assert selector.locator('option').count()<=151
                switched=time.perf_counter()
                click('清单')
                search=page.get_by_label('搜索评审清单');search.wait_for()
                rows=page.locator('tr button[title="在工作台打开"]')
                expect(rows).to_have_count(100)
                listed=time.perf_counter()
                search.fill('CASE-09999');expect(rows).to_have_count(1)
                print('PASS: 10000 tasks (seconds): open %.3f, jump %.3f, checklist %.3f, search %.3f' % (opened-start,switched-opened,listed-switched,time.perf_counter()-listed))
            assert not errors,errors
            browser.close()
            print('PASS: onboarding, flag and draft, checklist, direct navigation, custom categories, privacy preview, report and SVG')
    finally:
        if os.name=='nt':subprocess.run(['taskkill','/T','/F','/PID',str(process.pid)],capture_output=True)
        else:process.terminate()
        process.wait(timeout=10)
