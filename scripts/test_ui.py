"""Optional browser regression test using Playwright, an isolated database and a free loopback port."""
from pathlib import Path
import os
import socket
import subprocess
import tempfile
import time
from urllib.request import ProxyHandler,build_opener
urlopen=build_opener(ProxyHandler({})).open
from playwright.sync_api import sync_playwright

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
            click('用示例数据走一遍')
            page.locator('.workbench-bottom').wait_for()
            page.locator('.task-toolbar input[type=checkbox]').first.check()
            page.locator('textarea[placeholder="记录需要复查的疑点"]').fill('test reason')
            page.wait_for_timeout(1550)
            click('清单')
            page.get_by_text('test reason',exact=False).first.wait_for()
            click('复核')
            page.get_by_text('进入工作台',exact=True).first.click()
            page.locator('.workbench-bottom').wait_for()
            click('返回项目')
            click('评审配置')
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
            click('Report test')
            click('项目管理与协作')
            click('揭盲与报告')
            page.locator('.plot svg').wait_for()
            click('配对比较')
            with page.expect_download() as info:
                click('导出 SVG 图')
            assert b'<svg' in info.value.path().read_bytes()
            assert not errors,errors
            browser.close()
            print('PASS: onboarding, flag and draft, checklist, direct navigation, custom categories, privacy preview, report and SVG')
    finally:
        if os.name=='nt':subprocess.run(['taskkill','/T','/F','/PID',str(process.pid)],capture_output=True)
        else:process.terminate()
        process.wait(timeout=10)
