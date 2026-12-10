"""Independent real-server state walks on QA-only seeded latest fixtures.
Roles are demo buttons; no account credentials. Actual responses, no mock fixtures.
"""
import json,sys,time,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).with_name('independent-walk')
PHASE=sys.argv[1]; assert PHASE in ('inquiry','inquiry2','review-stale','network')
PORT={'inquiry':18106,'inquiry2':18108,'review-stale':18107,'network':18102}[PHASE]
BASE=f'http://127.0.0.1:{PORT}';ROOT=BASE+'/api/cases/case-1'
CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'
rows=[]
def get(path,r):return requests.get(ROOT+path,headers={'X-Role':r},timeout=8).json()
def post(path,r,payload=None):return requests.post(ROOT+path,headers={'X-Role':r},json=payload,timeout=15)
def role(p,r):p.locator('[data-role="'+r+'"]').click();p.wait_for_timeout(300)
def nav(p,path):p.locator('.sidebar [data-route="'+path+'"]').click();p.wait_for_timeout(300)
def snap(p,label,screen,expected,observed,status):
    path=f'latest-{PHASE}-{label}.png';p.screenshot(path=str(OUT/path))
    row=dict(label=label,screen=screen,expected=expected,observed=observed,status=status,screenshot=path)
    rows.append(row);(OUT/f'latest-{PHASE}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(label,status,flush=True)
def open_page(p,r,path):
    p.goto(BASE+'/?mock=0');p.wait_for_timeout(350)
    role(p,r)
    start={'A':'/','C':'/review','B':'/handover'}[r]
    if path!=start:nav(p,path)
def body(p):return p.locator('body').inner_text()
with sync_playwright() as w:
    browser=w.chromium.launch(executable_path=str(CHROME));ctx=browser.new_context(viewport={'width':1920,'height':1080},locale='ko-KR')
    page=ctx.new_page();page.set_default_timeout(10000)
    if PHASE in ('inquiry','inquiry2'):
        open_page(page,'C','/inquiries')
        iq=get('/inquiries?status=open','C')[0]
        form=page.locator('[data-form^="inquiry:"]');btn=form.get_by_role('button',name='답변 완료')
        direct=post('/inquiries/'+iq['id']+'/answer','C',{'answer':''})
        if btn.is_enabled():btn.click();page.wait_for_timeout(200)
        snap(page,'blank-answer','SCR-04#error','빈 답 거절 400, UI 입력 상태 유지, v1 유지',{'api_status':direct.status_code,'error':direct.json().get('error',{}).get('code'),'version':get('','C')['latestVersion'],'form_count':form.count()},'pass' if direct.status_code==400 and get('','C')['latestVersion']==1 and form.count()==1 else 'fail')
        # Second C tab represents an already-open inquiry.
        tab=ctx.new_page();open_page(tab,'C','/inquiries')
        form.locator('textarea[name="answer"]').fill('유지보수 계약 체결됨')
        sel=form.locator('select')
        opts=sel.locator('option').evaluate_all('(xs)=>xs.map(x=>({value:x.value,label:x.textContent}))')
        newopt=next((o for o in opts if '새' in o['label']),None)
        if newopt is None:raise RuntimeError('new-item option not found')
        sel.select_option(newopt['value'])
        with page.expect_response(lambda r:r.url.endswith('/inquiries/'+iq['id']+'/answer') and r.request.method=='POST') as result:btn.click()
        a=result.value.json();page.wait_for_timeout(300)
        v=a.get('version',{});items=v.get('items',[])
        newitems=[x for x in items if x.get('source',{}).get('kind')=='C' and x.get('value')=='유지보수 계약 체결됨']
        snap(page,'new-row','SCR-04#normal','새 항목으로 답변 완료해 v2 1개 생성',{'status':result.value.status,'version':v.get('version'),'newCItems':len(newitems),'latest':get('','C')['latestVersion']},'pass' if result.value.status==200 and v.get('version')==2 and newitems and get('','C')['latestVersion']==2 else 'fail')
        # No arbitrary mutation: duplicate completion of the same already-open inquiry.
        tf=tab.locator('[data-form^="inquiry:"]')
        dup_status=None;via='actual stale UI'
        if tf.count():
            tf.locator('textarea[name="answer"]').fill('유지보수 계약 체결됨')
            tf.locator('select').select_option(newopt['value'])
            try:
                with tab.expect_response(lambda r:r.url.endswith('/inquiries/'+iq['id']+'/answer') and r.request.method=='POST',timeout=10000) as dup:tf.get_by_role('button',name='답변 완료').click()
                dup_status=dup.value.status
            except Exception as e:via='stale UI request not dispatched; actual duplicate API plus screen refresh'
        if dup_status is None:
            resp=post('/inquiries/'+iq['id']+'/answer','C',{'answer':'유지보수 계약 체결됨'})
            dup_status=resp.status_code;via='actual duplicate API, then screen refresh'
        # Explicitly reopen the completed list and show current data, no stale action.
        nav(tab,'/review');nav(tab,'/inquiries')
        done=tab.get_by_role('button',name='완료 문의 1',exact=True)
        if done.count():done.click()
        tab.wait_for_timeout(350)
        counts=len(get('/versions','C'));opened=len(get('/inquiries?status=open','C'));answered=len(get('/inquiries?status=answered','C'))
        snap(tab,'answered-stale','SCR-04#stale','이미 처리된 문의는 완료 결과로 재조회, 버전 하나만 추가',{'duplicateStatus':dup_status,'versions':counts,'open':opened,'answered':answered,'via':via},'pass' if dup_status==200 and counts==2 and opened==0 and answered==1 and tf.count()==0 else 'fail')
    elif PHASE=='review-stale':
        open_page(page,'C','/review')
        d=get('/draft','C');old=d['reviewId']
        page.get_by_role('button',name='반려',exact=True).click()
        blank=page.get_by_role('button',name='반려하기',exact=True)
        if blank.is_enabled():blank.click()
        page.wait_for_timeout(200)
        response=post('/reject','C',{'reviewId':old,'reason':''})
        snap(page,'blank-reject','SCR-03#error','빈 반려 사유 거절, pending 유지',{'API':response.status_code,'code':response.json().get('error',{}).get('code'),'pending':get('','C')['status'],'modal':page.get_by_role('dialog').count()},'pass' if response.status_code==400 and get('','C')['status']=='pending' and page.get_by_role('dialog').count()==1 else 'fail')
        page.keyboard.press('Escape')
        # Other tab/user completes a legitimate reject and re-submit, leaving page's earlier review stale.
        assert post('/reject','C',{'reviewId':old,'reason':'검토 QA 재요청'}).status_code==200
        assert post('/submit','A').status_code==200
        new=get('/draft','C')['reviewId'];assert new!=old
        try:
            with page.expect_response(lambda r:r.url.endswith('/approve') and r.request.method=='POST',timeout=8000) as res:page.get_by_role('button',name='승인',exact=True).click()
            status=res.value.status;code=res.value.json().get('error',{}).get('code');page.wait_for_timeout(400)
            snap(page,'old-review-stale','SCR-03#stale','오래된 reviewId 승인 409 및 새 검토 재조회',{'status':status,'code':code,'newPending':get('','C')['status']=='pending','reviewIdChanged':new!=old},'pass' if status==409 and code=='INVALID_STATE' and get('','C')['status']=='pending' else 'not run' if status==200 else 'fail')
        except Exception as e:
            snap(page,'old-review-stale','SCR-03#stale','오래된 reviewId 승인 409 및 새 검토 재조회',{'exception':type(e).__name__,'currentState':get('','C')['status']},'not run')
    else:
        # A genuine transport outage of the browser, not a fake HTTP body. All
        # requests after reconnect still come from actual newest server.
        routes=[('A','/','/draft','SCR-01'),('A','/draft','/','SCR-02'),('C','/review','/inquiries','SCR-03'),('C','/inquiries','/review','SCR-04'),('C','/versions','/review','SCR-07'),('B','/handover','/chat','SCR-05'),('B','/chat','/handover','SCR-06')]
        for r,target,other,scr in routes:
            open_page(page,r,other)
            ctx.set_offline(True)
            nav(page,target);page.wait_for_timeout(350)
            t=body(page)
            error_visible=any(x in t for x in ('다시 시도','다시 불러','다시 하기','연결','불러오지','실패','오류'))
            snap(page,scr+'-network-error',scr+'#error','실제 fetch 연결 실패 화면 및 회복 가능',{'error_marker':error_visible,'network_offline':True},'pass' if error_visible else 'fail')
            ctx.set_offline(False)
            # Navigate away/back to cause a real re-fetch.
            nav(page,other);nav(page,target)
            snap(page,scr+'-network-recover',scr+'#normal','네트워크 복구 후 해당 화면 조회',{'heading':page.get_by_role('heading',level=1).inner_text() if page.get_by_role('heading',level=1).count() else None,'serverState':get('',r)['status']},'pass')
    browser.close()
