"""Actual upload-after-reject and v1 package dependency failure/recovery on latest QA fixtures."""
import json,time,subprocess,requests,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).with_name('independent-walk');rows=[]
PHASE=sys.argv[1];assert PHASE in ('upload','package')
BASE='http://127.0.0.1:'+('18101' if PHASE=='upload' else '18102')
ROOT=BASE+'/api/cases/case-1'
C='autorag-qa-independent-latest-review-1610-server-1'
def record(p,label,ref,expected,obs,ok):
    shot='latest-'+PHASE+'-'+label+'.png';p.screenshot(path=str(OUT/shot))
    rows.append(dict(label=label,screen=ref,expected=expected,observed=obs,status='pass' if ok else 'fail',screenshot=shot))
    (OUT/f'latest-{PHASE}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(label,rows[-1]['status'],flush=True)
def get(path,r='A'):return requests.get(ROOT+path,headers={'X-Role':r},timeout=10).json()
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=str(Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'))
 q=b.new_page(viewport={'width':1920,'height':1080},locale='ko-KR');q.goto(BASE+'/?mock=0');q.wait_for_timeout(450)
 if PHASE=='upload':
    assert get('')['status']=='collecting'
    f=Path('/tmp/qa1610-unsupported-second.png');f.write_bytes(b'QA unsupported format')
    q.locator('#files').set_input_files(str(f))
    with q.expect_response(lambda r:r.url.endswith('/files') and r.request.method=='POST') as res:q.get_by_role('button',name='업로드',exact=True).click()
    r=res.value.json();q.wait_for_timeout(200);before=len(get('/files'))
    record(q,'unsupported','SCR-01#error','미지원 재업로드 시 파일별 거절',{'rejected':len(r.get('rejected',[])),'accepted':len(r.get('accepted',[]))},res.value.status==200 and len(r.get('rejected',[]))==1 and not r.get('accepted'))
    src=next(Path('/home/orca/data/bootcamp-dummynator-scale/documents/PJ-018').glob('*.pdf'))
    q.locator('#files').set_input_files(str(src))
    with q.expect_response(lambda r:r.url.endswith('/files') and r.request.method=='POST') as res:q.get_by_role('button',name='업로드',exact=True).click()
    a=res.value.json();q.wait_for_timeout(250)
    record(q,'upload-after-reject','SCR-01#normal','거절 안내에서 다시 정상 파일 업로드',{'accepted':len(a.get('accepted',[])),'fileCountBefore':before,'fileCountAfter':len(get('/files'))},res.value.status==200 and len(a.get('accepted',[]))==1 and len(get('/files'))==before+1)
 else:
    assert get('','C')['latestVersion']==1
    v=get('/versions','C')[0];assert v['packageStatus']=='ready'
    # Prepare a controlled initial failed retry state; then cause the real ZIP builder
    # to fail by making the QA output directory unavailable. Entirely own volume.
    setup="""import sqlite3,pathlib; d=pathlib.Path('/data/packages');backup=pathlib.Path('/data/qa-packages-good');assert d.is_dir() and not backup.exists();d.rename(backup);d.write_text('QA dependency unavailable');db=sqlite3.connect('/data/handoff.sqlite');db.execute("update packages set status='failed',path=NULL,error='QA controlled previous failure' where version=1");db.commit();db.close()"""
    subprocess.check_call(['docker','exec',C,'python3','-c',setup])
    q.locator('[data-role=C]').click();q.wait_for_timeout(350);q.locator('.sidebar [data-route="/versions"]').click();q.wait_for_timeout(350)
    def retry():
        with q.expect_response(lambda r:r.url.endswith('/versions/1/package/retry')) as res:q.locator('.version-card').first.get_by_role('button',name='다시 만들기',exact=True).click()
        return res.value
    def wait_terminal():
        end=time.monotonic()+60
        while time.monotonic()<end:
            v=get('/versions','C')[0]
            if v['packageStatus'] in ('ready','failed'):return v
            q.wait_for_timeout(500)
        return get('/versions','C')[0]
    try:
        res=retry();v=wait_terminal();q.wait_for_timeout(2200)
        record(q,'actual-build-failed','SCR-07#error','실제 패키지 출력 실패, v1 승인 유지',{'retryHTTP':res.status,'packageStatus':v['packageStatus'],'latest':get('','C')['latestVersion']},res.status==200 and v['packageStatus']=='failed' and get('','C')['latestVersion']==1)
    finally:
        restore="import pathlib;d=pathlib.Path('/data/packages');b=pathlib.Path('/data/qa-packages-good');assert d.is_file() and b.is_dir();d.unlink();b.rename(d)"
        subprocess.check_call(['docker','exec',C,'python3','-c',restore])
    q.reload();q.wait_for_timeout(400)
    if get('/versions','C')[0]['packageStatus']=='failed':
        res=retry();v=wait_terminal();q.wait_for_timeout(2200)
        record(q,'actual-build-recovered','SCR-07#stale','출력 의존성 회복 후 다시 만들기, v1 ready·승인 유지',{'retryHTTP':res.status,'packageStatus':v['packageStatus'],'versions':len(get('/versions','C'))},res.status==200 and v['packageStatus']=='ready' and len(get('/versions','C'))==1)
 b.close()
