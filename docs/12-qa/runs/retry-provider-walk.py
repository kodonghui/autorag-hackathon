"""Actual latest B provider outage and retry with the worker's own relay only."""
import json,os,signal,subprocess,time
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:18100'
OUT=Path(__file__).with_name('independent-walk')
rows=[]
relaysock=Path('/tmp/qa-independent-1610-proxy/relay.sock')
pidfile=Path('/tmp/qa-independent-1610-relay.pid')
def report(page,label,screen,expected,observed,ok):
    shot='latest-provider-'+label+'.png';page.screenshot(path=str(OUT/shot))
    rows.append({'label':label,'screen':screen,'expected':expected,'observed':observed,'status':'pass' if ok else 'fail','screenshot':shot})
    (OUT/'latest-provider.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(label,rows[-1]['status'],flush=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=str(Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'))
    page=b.new_page(viewport={'width':1920,'height':1080},locale='ko-KR')
    page.goto(BASE+'/?mock=0');page.wait_for_timeout(350);page.locator('[data-role=B]').click();page.wait_for_timeout(350);page.locator('.sidebar [data-route="/chat"]').click();page.wait_for_timeout(350)
    page.locator('#chat-question').fill('장비 수량은?')
    pid=int(pidfile.read_text());cmd=Path(f'/proc/{pid}/cmdline').read_bytes()
    assert b'proxy-relay.py' in cmd and str(relaysock).encode() in cmd
    os.kill(pid,signal.SIGTERM);time.sleep(.5)
    try:
        with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:page.get_by_role('button',name='질문 보내기',exact=True).click()
        a=res.value.json();page.wait_for_timeout(250)
        retry=page.locator('.chat-pair').last.get_by_role('button').filter(has_text='다시')
        report(page,'failed','SCR-06#error','실제 통신 실패 200 failed, 재시도, 문의 없음',{'HTTP':res.value.status,'status':a.get('status'),'reason':a.get('reason'),'traceId':a.get('trace',{}).get('requestTraceId'),'retryCount':retry.count()},res.value.status==200 and a.get('status')=='failed' and retry.count()==1)
    finally:
        relay=Path('/tmp/qa1610-latest/server/scripts/proxy-relay.py')
        proc=subprocess.Popen(['python3',str(relay),'host',str(relaysock)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        pidfile.write_text(str(proc.pid)+'\n');time.sleep(1);assert proc.poll() is None
    with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:
        retry.click();page.wait_for_timeout(250)
        send=page.get_by_role('button',name='질문 보내기',exact=True);enabled=send.count()>0 and send.is_enabled()
        txt=page.locator('body').inner_text();loading=any(x in txt for x in ('검색 중','답변 중','검색하고','답변을 만들','답변을 기다'))
        report(page,'loading','SCR-06#loading','실제 응답 대기 중 중복 전송 불가',{'sendEnabled':enabled,'loadingMarker':loading},not enabled)
    a=res.value.json();page.wait_for_timeout(300);tr=a.get('trace',{})
    report(page,'retry-ok','SCR-06#normal','relay 복구 후 실제 응답 ok v2 / Agent 근거',{'status':a.get('status'),'version':a.get('version'),'traceId':tr.get('requestTraceId'),'agentCalled':tr.get('autorag',{}).get('called'),'evidenceCount':len(a.get('evidence',[])),'hasQuantity6':'6' in (a.get('text') or '')},res.value.status==200 and a.get('status')=='ok' and a.get('version')==2 and tr.get('autorag',{}).get('called') and len(a.get('evidence',[]))>0 and '6' in (a.get('text') or ''))
    page.mouse.move(900,700);page.mouse.wheel(0,1850);page.keyboard.press('Tab');page.keyboard.press('Escape');page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(250)
    report(page,'narrow','SCR-06#normal','390px / 가로 오버플로 없음',{'width':page.evaluate('document.documentElement.scrollWidth')},page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    b.close()
