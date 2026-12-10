"""Latest controlled provider failure cases: API-17 InquiryFailure and A alpha failure/retry.
Only worker's own localhost QA stacks and own relay. Never reads or logs key values.
"""
import json,os,signal,subprocess,time,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
from jsonschema import Draft7Validator
LIVE='http://127.0.0.1:18100/api/cases/case-1'
DRAFT='http://127.0.0.1:18103/api/cases/case-1/draft'
OUT=Path(__file__).with_name('independent-walk')
ROWS=[]
def record(page,label,screen,expected,observed,ok):
    shot='latest-alpha-fault-'+label+'.png';page.screenshot(path=str(OUT/shot))
    ROWS.append(dict(label=label,screen=screen,expected=expected,observed=observed,status='pass' if ok else 'fail',screenshot=shot))
    (OUT/'latest-alpha-fault.json').write_text(json.dumps(ROWS,ensure_ascii=False,indent=2))
    print(label,ROWS[-1]['status'],flush=True)
def draft():
    return requests.get(DRAFT,headers={'X-Role':'A'},timeout=10).json()
def wait_status(status,limit=90):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        d=draft()
        if d.get('botStatus')==status:return d
        time.sleep(.5)
    return draft()
def iqcount():
    return sum(len(requests.get(LIVE+'/inquiries?status='+status,headers={'X-Role':'C'},timeout=10).json()) for status in ('open','answered'))
schema=json.loads((Path(__file__).resolve().parents[3]/'docs/06-api/openapi.json').read_text())
op17=next(o for ms in schema['paths'].values() for o in ms.values() if o.get('operationId')=='api17')
answer_id=subprocess.check_output(['docker','exec','autorag-qa-independent-latest-1610-server-1','python3','-c','import sqlite3;db=sqlite3.connect("file:/data/handoff.sqlite?mode=ro",uri=True);p=db.execute("select id from answers where status=? and id not in (select answer_id from inquiries) limit 1",("unknown",)).fetchone();print(p[0] if p else "")'],text=True).strip()
assert answer_id and draft()['status']=='draft' and draft()['botStatus']=='ok'
relaysock='/tmp/qa-independent-1610-proxy/relay.sock';pidfile=Path('/tmp/qa-independent-1610-relay.pid')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'))
    page=browser.new_page(viewport={'width':1920,'height':1080},locale='ko-KR')
    page.goto('http://127.0.0.1:18103/draft?mock=0');page.wait_for_timeout(500)
    pid=int(pidfile.read_text());cmd=Path(f'/proc/{pid}/cmdline').read_bytes();assert b'proxy-relay.py' in cmd and relaysock.encode() in cmd
    os.kill(pid,signal.SIGTERM);time.sleep(.5)
    try:
        count=iqcount()
        res=requests.post(LIVE+'/inquiries',headers={'X-Role':'B'},json={'answerId':answer_id},timeout=70)
        a=res.json();schema_ok=Draft7Validator(op17['responses']['200']['content']['application/json']['schema']).is_valid(a)
        evidence={'HTTP':res.status_code,'status':a.get('status'),'reason':a.get('reason'),'traceId':a.get('trace',{}).get('requestTraceId'),'schema':schema_ok,'inquiries_before':count,'inquiries_after':iqcount()}
        evidence['pass']=res.status_code==200 and a.get('status')=='failed' and bool(a.get('reason')) and schema_ok and evidence['inquiries_before']==evidence['inquiries_after']
        Path(__file__).with_name('latest-inquiry-failure-union.json').write_text(json.dumps(evidence,indent=2))
        print('InquiryFailure',evidence['pass'],flush=True)
        start=requests.post(DRAFT,headers={'X-Role':'A'},timeout=15);d=wait_status('failed')
        page.reload();page.wait_for_timeout(450)
        retry=page.locator('[data-act="retry-draft"]')
        record(page,'alpha-failed','SCR-02#error','실제 시작 후 Qwen 장애: botStatus failed, 재시도 표시',{'startHTTP':start.status_code,'botStatus':d.get('botStatus'),'reason':d.get('botReason'),'retryCount':retry.count()},start.status_code==200 and d.get('botStatus')=='failed' and retry.count()==1)
    finally:
        proc=subprocess.Popen(['python3','/tmp/qa1610-latest/server/scripts/proxy-relay.py','host',relaysock],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        pidfile.write_text(str(proc.pid)+'\n');time.sleep(1);assert proc.poll() is None
    retry=page.locator('[data-act="retry-draft"]')
    if retry.count():
        with page.expect_response(lambda r:r.url.endswith('/draft') and r.request.method=='POST',timeout=30000) as result:retry.click()
        obj=result.value.json()
        d=wait_status('ok')
        page.reload();page.wait_for_timeout(500)
        record(page,'alpha-recovered','SCR-02#normal','재시도 정상 완료, 기존 A 값 보존',{'HTTP':result.value.status,'botStatus':d.get('botStatus'),'missing':d.get('missingItems')},result.value.status==200 and d.get('botStatus')=='ok' and not d.get('missingItems'))
    browser.close()
