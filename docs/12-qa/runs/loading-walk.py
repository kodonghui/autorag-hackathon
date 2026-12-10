"""Actual latest UI loading states using controlled Chromium latency, no response stubs."""
import json,time,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:18102'
OUT=Path(__file__).with_name('independent-walk');rows=[]
def snap(page,label,screen,expected,obs,ok):
    file='latest-loading-'+label+'.png';page.screenshot(path=str(OUT/file))
    rows.append(dict(label=label,screen=screen,expected=expected,observed=obs,status='pass' if ok else 'fail',screenshot=file))
    (OUT/'latest-loading.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(label,rows[-1]['status'],flush=True)
def role(page,r):page.locator('[data-role="'+r+'"]').click();page.wait_for_timeout(400)
def nav(page,path):page.locator('.sidebar [data-route="'+path+'"]').click()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=str(Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'))
    ctx=b.new_context(viewport={'width':1920,'height':1080},locale='ko-KR');page=ctx.new_page()
    cdp=ctx.new_cdp_session(page);cdp.send('Network.enable')
    def latency(ms):cdp.send('Network.emulateNetworkConditions',{'offline':False,'latency':ms,'downloadThroughput':-1,'uploadThroughput':-1})
    for role_name,target,other,scr in [('C','/review','/inquiries','SCR-03'),('C','/inquiries','/review','SCR-04'),('B','/handover','/chat','SCR-05')]:
        latency(0);page.goto(BASE+'/?mock=0');page.wait_for_timeout(500);role(page,role_name);nav(page,other);page.wait_for_timeout(500)
        latency(1900);nav(page,target);page.wait_for_timeout(170)
        txt=page.locator('body').inner_text()
        marker=any(s in txt for s in ['불러오는 중','조회 중','불러오고','잠시','확인 중','준비 중'])
        snap(page,scr,scr+'#loading','실제 API 응답 전 로딩 표시',{'loading_marker':marker,'heading':page.get_by_role('heading',level=1).inner_text() if page.get_by_role('heading',level=1).count() else None},marker)
        latency(0);page.wait_for_timeout(2200)
    # Alpha running: the real API starts regeneration and the actual draft page renders it.
    page.goto('http://127.0.0.1:18103/draft?mock=0');page.wait_for_timeout(500)
    api='http://127.0.0.1:18103/api/cases/case-1/draft'
    response=requests.post(api,headers={'X-Role':'A'},timeout=15);obj=response.json()
    page.reload();page.wait_for_timeout(700)
    txt=page.locator('body').inner_text()
    marker=any(s in txt for s in ('만드는 중','검색 중','생성 중','초안을 만들'))
    observed={'HTTP':response.status_code,'botStatus':obj.get('botStatus'),'visibleMarker':marker}
    snap(page,'alpha','SCR-02#loading','실제 botStatus=running, 화면 만드는 중',observed,response.status_code==200 and obj.get('botStatus')=='running' and marker)
    b.close()
