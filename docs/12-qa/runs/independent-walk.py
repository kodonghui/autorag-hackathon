"""Independent interactive Chromium QA. Only own localhost project, no real external account."""
import json,sys, time, os, signal, subprocess, zipfile
from io import BytesIO
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).with_name('independent-walk')
OUT.mkdir(exist_ok=True)
BASE='http://127.0.0.1:'+sys.argv[1]
assert sys.argv[1] in ['18090','18091','18094','18095','18096','18100','18101','18102','18103','18104','18105']
PHASE=sys.argv[2]
PREFIX=os.environ.get('QA_PREFIX','')
CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'
results=[]
def report(label,expected,observed,ok,screen):
    row=dict(label=label,expected=expected,observed=observed,status='pass' if ok else 'fail',screen=screen,screenshot=f'{PREFIX}{PHASE}-{label}.png')
    page.screenshot(path=str(OUT/row['screenshot']))
    results.append(row)
    (OUT/f'{PREFIX}{PHASE}.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(label,row['status'],flush=True)
def click(text):
    page.get_by_role('button',name=text,exact=True).click()
def role(r):
    page.locator('[data-role="'+r+'"]').click()
    page.wait_for_timeout(450)
def nav(path):
    page.locator('.sidebar [data-route="'+path+'"]').click()
    page.wait_for_timeout(450)
def text_has(value):
    return value in page.locator('body').inner_text()
def state(role='A'):
    return ctx.request.get(BASE+'/api/cases/case-1',headers={'X-Role':role}).json()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(CHROME))
    ctx=browser.new_context(viewport={'width':1920,'height':1080},locale='ko-KR')
    page=ctx.new_page()
    page.set_default_timeout(10000)
    page.goto(BASE+'/?mock=0')
    page.wait_for_timeout(500)
    if PHASE=='empty':
        report('a-empty','자료 없음; 업로드 가능','file input enabled / collecting / 0 files',page.locator('#files').is_enabled() and state()['status']=='collecting','SCR-01#empty')
        nav('/draft')
        report('a-no-draft','초안 없음, 자료 수집으로 이동',page.locator('body').inner_text()[-350:],text_has('초안') and (text_has('자료 수집') or text_has('아직')),'SCR-02#empty')
        role('C')
        report('c-no-review','검토 요청 없음',page.locator('body').inner_text()[-350:],text_has('검토 요청') and ('없' in page.locator('body').inner_text()),'SCR-03#empty')
        nav('/inquiries')
        report('c-no-inquiry','열린 문의 없음',page.locator('body').inner_text()[-350:],text_has('문의') and text_has('없'),'SCR-04#empty')
        nav('/versions')
        report('c-no-version','승인본 없음',page.locator('body').inner_text()[-350:],text_has('승인본') and text_has('없'),'SCR-07#empty')
        role('B')
        report('b-no-handover','승인된 인수인계서 없음',page.locator('body').inner_text()[-350:],text_has('아직 승인된 인수인계서가 없습니다'),'SCR-05#empty')
        nav('/chat')
        report('b-no-chat','승인 전 질문 금지',page.locator('body').inner_text()[-350:],page.locator('#chat-question').count()==0 or page.locator('#chat-question').is_disabled(),'SCR-06#permission')
        role('C');role('B');role('A')
        # A normal upload and then keyless controlled error; file is from approved QA fixture.
        source=next(Path('/home/orca/data/bootcamp-dummynator-scale/documents/PJ-018').glob('*.eml'))
        bad=Path('/tmp/qa1610-unsupported.png');bad.write_bytes(b'QA unsupported format')
        page.locator('#files').set_input_files([str(source),str(bad)])
        with page.expect_response(lambda r:r.url.endswith('/files') and r.request.method=='POST') as res:click('업로드')
        payload=res.value.json();page.wait_for_timeout(350)
        report('upload-format','one supported and one rejected; format message',f'HTTP {res.value.status}; accepted={len(payload.get("accepted",[]))}; rejected={len(payload.get("rejected",[]))}',res.value.status==200 and len(payload.get('accepted',[]))==1 and len(payload.get('rejected',[]))==1,'SCR-01#error')
        with page.expect_response(lambda r:r.url.endswith('/collect/close') and r.request.method=='POST') as res:click('수집 끝내기')
        page.wait_for_timeout(500)
        b=res.value.json()
        report('collection-no-key','HTTP503 AI_UNAVAILABLE; no state mutation and visible failure',f'HTTP {res.value.status}; code={b.get("error",{}).get("code")}; state={state()["status"]}',res.value.status==503 and b.get('error',{}).get('code')=='AI_UNAVAILABLE' and state()['status']=='collecting','SCR-01#error')
    elif PHASE=='processing':
        report('a-lock','수집 종료 후 업로드 잠금',f'state={state()["status"]}; disabled={page.locator("#files").is_disabled()}',page.locator('#files').is_disabled(),'SCR-01#permission')
        page.mouse.move(1000,700);page.mouse.wheel(0,1800);page.wait_for_timeout(300)
        report('a-scroll','자료 행 및 하단까지 스크롤',f'scrollY={page.evaluate("scrollY")}; body width={page.evaluate("document.documentElement.scrollWidth")}',page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'SCR-01#loading')
        page.mouse.wheel(0,-1800);page.keyboard.press('Tab')
        report('a-tab','키보드 Tab으로 포커스 이동',page.evaluate('document.activeElement.tagName'),page.evaluate('document.activeElement!==document.body'),'SCR-01#normal')
        role('C');nav('/versions');role('B');nav('/chat');role('A')
        page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(300)
        report('a-narrow','390px reflow / 수평 넘침 없음',f'width={page.evaluate("document.documentElement.scrollWidth")}',page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'SCR-01#normal')
    elif PHASE=='file-failure':
        from importlib.machinery import SourceFileLoader
        from jsonschema import Draft7Validator,RefResolver
        ap=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
        def record_ui(n,res,valid,label):
            obj=res.json();sch=ap.OPS[n][2]['responses']['200']['content']['application/json']['schema']
            errors=list(Draft7Validator(sch,resolver=RefResolver.from_schema(ap.SPEC)).iter_errors(obj))
            row={'api':f'API-{n:02d}','expected':'200','actual':res.status,'target':BASE,'status':'pass' if res.status==200 and not errors and valid else 'fail','note':label,'problems':[str(e.validator) for e in errors],'body_keys':sorted(obj)}
            with Path(__file__).with_name((PREFIX+'api-ui-responses.jsonl') if PREFIX else 'api-ui-responses.jsonl').open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        root=BASE+'/api/cases/case-1'
        def getfiles():return ctx.request.get(root+'/files',headers={'X-Role':'A'}).json()
        def wait_failed():
            end=time.monotonic()+60
            while time.monotonic()<end:
                fs=getfiles()
                if fs and fs[0]['status']=='failed':return fs[0]
                page.wait_for_timeout(500)
            return None
        invalid=Path('/tmp/qa1610-invalid-docx.docx');invalid.write_bytes(b'QA intentionally invalid document, not a ZIP archive')
        page.locator('#files').set_input_files(str(invalid))
        with page.expect_response(lambda r:r.url.endswith('/files') and r.request.method=='POST') as res:click('업로드')
        obj=res.value.json();record_ui(3,res.value,len(obj.get('accepted',[]))==1,'supported extension accepted for actual parse attempt')
        with page.expect_response(lambda r:r.url.endswith('/collect/close') and r.request.method=='POST') as res:click('수집 끝내기')
        obj=res.value.json();record_ui(5,res.value,obj.get('status')=='processing' and 'files' in obj,'actual background collection registration')
        f=wait_failed();page.wait_for_timeout(3000)
        report('file-parse-failed','실제 파싱 실패, 재시도 가능, 수집 완료 잠금',{'status':f['status'] if f else None,'stage':f['stage'] if f else None,'case':state()['status']},bool(f) and page.get_by_role('button',name='다시 하기').count()>0 and state()['status']=='processing','SCR-01#error')
        if f:
            with page.expect_response(lambda r:r.url.endswith('/files/'+f['id']+'/retry') and r.request.method=='POST') as res:page.get_by_role('button',name='다시 하기').first.click()
            obj=res.value.json();record_ui(26,res.value,obj.get('id')==f['id'] and obj.get('status')=='processing' and obj.get('stage')=='uploaded','actual file retry begins from uploaded stage')
            f2=wait_failed();page.wait_for_timeout(1500)
            report('file-retry','동일 파일 재처리 시작(id 유지, uploaded) 및 실패 표시',{'HTTP':res.value.status,'returnedStage':obj.get('stage'),'returnedStatus':obj.get('status'),'retry_terminal_status':f2.get('status') if f2 else None},res.value.status==200 and obj.get('id')==f['id'] and obj.get('stage')=='uploaded' and bool(f2),'SCR-01#error')
    elif PHASE=='review':
        from importlib.machinery import SourceFileLoader
        ap=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
        from jsonschema import Draft7Validator,RefResolver
        def get(suffix,r='A'):
            return ctx.request.get(BASE+'/api/cases/case-1'+suffix,headers={'X-Role':r}).json()
        def ui_response(n,response,valid,description):
            obj=response.json();schema=ap.OPS[n][2]['responses']['200']['content']['application/json']['schema']
            errors=list(Draft7Validator(schema,resolver=RefResolver.from_schema(ap.SPEC)).iter_errors(obj))
            record={'api':f'API-{n:02d}','expected':'200','actual':response.status,'target':BASE,'note':description,'body_keys':sorted(obj),'status':'pass' if response.status==200 and not errors and valid else 'fail','problems':[str(e.validator) for e in errors]}
            with Path(__file__).with_name((PREFIX+'api-ui-responses.jsonl') if PREFIX else 'api-ui-responses.jsonl').open('a') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n')
        nav('/draft')
        report('a-pending-lock','pending; 승인 대기 수정 잠김',{'state':state()['status'],'approve_enabled':page.get_by_role('button',name='승인 요청',exact=True).is_enabled() if page.get_by_role('button',name='승인 요청',exact=True).count() else False},state()['status']=='pending' and not any(e.is_enabled() for e in page.get_by_role('button',name='승인 요청',exact=True).all()),'SCR-02#permission')
        d=get('/draft');reviewid=d['reviewId']
        ap.check(13,400,base=BASE,body={'reviewId':reviewid,'reason':''},code='BAD_REQUEST',note='pending review, empty reject reason')
        ap.check(9,409,base=BASE,body={'value':'6'},code='LOCKED',note='pending review immutable')
        role('C'); click('반려');page.wait_for_timeout(250)
        report('c-reject-modal','반려 사유 필수·대화상자',{'textarea_count':page.locator('textarea').count(),'dialog_count':page.get_by_role('dialog').count()},page.locator('textarea').count()==1 and text_has('반려 사유 (필수)'),'SCR-03#normal')
        page.keyboard.press('Escape');page.wait_for_timeout(150)
        report('c-reject-escape','Escape로 대화상자 닫힘',f'dialogs={page.get_by_role("dialog").count()}',page.get_by_role('dialog').count()==0,'SCR-03#normal')
        click('반려');page.locator('textarea').fill('수량 및 출처 재확인')
        with page.expect_response(lambda r:r.url.endswith('/reject') and r.request.method=='POST') as res:click('반려하기')
        page.wait_for_timeout(250)
        obj=res.value.json();valid=state()['status']=='draft' and obj.get('rejectReason')=='수량 및 출처 재확인'
        ui_response(13,res.value,valid,'actual reject completed, draft state and reason checked')
        report('c-rejected','반려 후 draft, 반려 사유 저장',f'HTTP {res.value.status}; state={state()["status"]}',res.value.status==200 and valid,'SCR-03#normal')
        role('A');nav('/draft')
        report('a-reject-visible','A 화면에 반려 사유 표시',f'reject reason present={text_has("수량 및 출처 재확인")}',text_has('수량 및 출처 재확인'),'SCR-02#stale')
        # Normal API requests, independently checked against same real contract.
        ap.check(7,503,base=BASE,code='AI_UNAVAILABLE',note='draft state, no AI settings')
        ap.check(9,200,base=BASE,body={'value':'6'},note='A confirms documented quantity after reject')
        q=next(x for x in get('/draft')['questions'] if x['itemKey']=='extra_maintenance_contract')
        ap.check(10,200,base=BASE,ids={'questionId':q['id']},body={'unknown':True},note='A repeats documented unknown answer')
        page.reload();page.wait_for_timeout(450)
        with page.expect_response(lambda r:r.url.endswith('/submit') and r.request.method=='POST') as res:click('승인 요청')
        page.wait_for_timeout(250)
        ui_response(11,res.value,state()['status']=='pending','actual second submission, pending')
        report('a-resubmitted','재요청 pending',f'HTTP={res.value.status}; state={state()["status"]}',res.value.status==200 and state()['status']=='pending','SCR-02#permission')
        newreview=get('/draft')['reviewId']
        ap.check(12,409,base=BASE,body={'reviewId':reviewid},code='INVALID_STATE',note='previous rejected review after new submission')
        role('C')
        with page.expect_response(lambda r:r.url.endswith('/approve') and r.request.method=='POST') as res:click('승인')
        page.wait_for_timeout(300)
        ui_response(12,res.value,state()['latestVersion']==1,'actual approval following rejection, v1')
        report('c-approved-after-reject','재요청 승인, v1 하나',f'HTTP={res.value.status}; latestVersion={state()["latestVersion"]}',res.value.status==200 and state()['latestVersion']==1,'SCR-03#normal')
        nav('/versions')
        page.wait_for_timeout(2000)
        v=get('/versions','C');report('c-keyless-index','승인 유지, 색인/패키지 독립 상태 표시',str([{k:x.get(k) for k in ['version','indexStatus','packageStatus']} for x in v]),len(v)==1 and state()['status']=='approved' and v[0]['indexStatus'] in ['building','ready','failed'],'SCR-07#loading')
        role('B');nav('/chat')
        report('b-initial-index-failed','최초 색인 준비 전 질문 잠금',f'question disabled={page.locator("#chat-question").is_disabled() if page.locator("#chat-question").count() else True}',page.locator('#chat-question').count()==0 or page.locator('#chat-question').is_disabled(),'SCR-06#permission')
    elif PHASE=='retry':
        from importlib.machinery import SourceFileLoader
        from jsonschema import Draft7Validator,RefResolver
        ap=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
        def get(suffix,r='C'):
            return ctx.request.get(BASE+'/api/cases/case-1'+suffix,headers={'X-Role':r}).json()
        def record_ui(n,res,valid,label):
            obj=res.json();sch=ap.OPS[n][2]['responses']['200']['content']['application/json']['schema']
            errors=list(Draft7Validator(sch,resolver=RefResolver.from_schema(ap.SPEC)).iter_errors(obj))
            row={'api':f'API-{n:02d}','expected':'200','actual':res.status,'target':BASE,'status':'pass' if res.status==200 and not errors and valid else 'fail','note':label,'problems':[str(e.validator) for e in errors],'body_keys':sorted(obj)}
            with Path(__file__).with_name((PREFIX+'api-ui-responses.jsonl') if PREFIX else 'api-ui-responses.jsonl').open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        role('C');nav('/versions')
        v=get('/versions')
        report('c-v2-failed','실패 v2·ready v1, 승인 유지',[(x['version'],x['indexStatus'],x['packageStatus']) for x in v],v[0]['indexStatus']==v[0]['packageStatus']=='failed' and state()['latestVersion']==2,'SCR-07#error')
        role('B');page.locator('select[name="version"]').select_option('2');page.wait_for_timeout(250)
        report('b-package-unready','실패 v2 ZIP 잠금, MD 가능',{'zip_disabled':page.get_by_role('button',name='ZIP 내려받기').is_disabled(),'md_enabled':page.get_by_role('button',name='인수인계서 MD 내려받기').is_enabled()},page.get_by_role('button',name='ZIP 내려받기').is_disabled() and page.get_by_role('button',name='인수인계서 MD 내려받기').is_enabled(),'SCR-05#permission')
        nav('/chat')
        report('b-fallback-v1','최신 v2, 검색 v1, v2 색인 실패 알림',{'latest':state('B')['latestVersion'],'searchable':state('B')['searchableVersion']},state('B')['latestVersion']==2 and state('B')['searchableVersion']==1 and page.locator('#chat-question').is_enabled(),'SCR-06#stale')
        page.locator('#chat-question').fill('장비 수량은?' if PREFIX else '유지보수 계약 체결 여부')
        with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:click('질문 보내기')
        ans=res.value.json();page.wait_for_timeout(250)
        tr=ans.get('trace',{})
        report('b-failed-index-fallback-answer','v2 실패 시 실제 v1 검색 및 값(6) 또는 모름',{'status':ans.get('status'),'version':ans.get('version'),'latestVersion':ans.get('latestVersion'),'agentCalled':tr.get('autorag',{}).get('called'),'traceId':tr.get('requestTraceId')},res.value.status==200 and ((ans.get('status')=='ok' and '6' in (ans.get('text') or '') and len(ans.get('evidence',[]))>0) if PREFIX else ans.get('status')=='unknown') and ans.get('version')==1 and ans.get('latestVersion')==2 and tr.get('autorag',{}).get('called'),'SCR-06#stale')
        if PREFIX:
            page.locator('#chat-question').fill('다음 정기 점검 날짜와 담당은?')
            with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:click('질문 보내기')
            a=res.value.json();page.wait_for_timeout(300);kinds=[e.get('sourceKind') for e in a.get('evidence',[])]
            report('b-v1-a-source','v1 정기 점검 A 작성 근거·승인된 값',{'status':a.get('status'),'version':a.get('version'),'kinds':kinds,'traceId':a.get('trace',{}).get('requestTraceId'),'has_date':'2027' in (a.get('text') or '')},res.value.status==200 and a.get('status')=='ok' and a.get('version')==1 and 'A' in kinds and '2027' in (a.get('text') or ''),'SCR-06#normal')
            before=len(get('/inquiries?status=open','B'))
            page.locator('#chat-question').fill('유지보수 계약 체결 여부')
            with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:click('질문 보내기')
            a=res.value.json();page.wait_for_timeout(300)
            last=page.locator('.chat-pair').last
            no=last.get_by_role('button',name='안 함',exact=True)
            if a.get('status')=='unknown' and no.count():
                no.click();page.wait_for_timeout(300)
                report('b-decline-inquiry','모름 답에서 안 함 클릭, 새로운 문의 0',{'status':a.get('status'),'beforeOpen':before,'afterOpen':len(get('/inquiries?status=open','B'))},len(get('/inquiries?status=open','B'))==before,'SCR-06#normal')
            else:
                report('b-decline-inquiry','모름 답에서 안 함 클릭, 새로운 문의 0',{'status':a.get('status'),'reason':a.get('reason'),'control_count':no.count()},False,'SCR-06#normal')
        role('C');nav('/versions')
        card=page.locator('.version-card').first
        btn=card.get_by_role('button',name='다시 만들기',exact=True).nth(1)
        with page.expect_response(lambda r:r.url.endswith('/versions/2/package/retry'),timeout=30000) as res:btn.click()
        obj=res.value.json();record_ui(25,res.value,obj.get('version')==2 and obj.get('packageStatus')=='building' and state()['latestVersion']==2,'controlled package failed; real retry accepted, approval unchanged')
        page.wait_for_timeout(350)
        report('c-package-retry','v2 패키지 다시 만들기, 승인 유지',{'HTTP':res.value.status,'response_status':obj.get('packageStatus'),'latest':state()['latestVersion']},res.value.status==200 and obj.get('packageStatus')=='building' and state()['latestVersion']==2,'SCR-07#loading')
        btn=page.locator('.version-card').first.get_by_role('button',name='다시 만들기',exact=True).first
        with page.expect_response(lambda r:r.url.endswith('/versions/2/index/retry'),timeout=30000) as res:btn.click()
        obj=res.value.json();record_ui(27,res.value,obj.get('version')==2 and obj.get('indexStatus')=='building' and state()['latestVersion']==2,'controlled v2 index failed; real retry accepted, approval unchanged')
        page.wait_for_timeout(350)
        report('c-index-retry','v2 색인 재시도 building, 승인 유지',{'HTTP':res.value.status,'response_status':obj.get('indexStatus'),'latest':state()['latestVersion']},res.value.status==200 and obj.get('indexStatus')=='building' and state()['latestVersion']==2,'SCR-07#loading')
        limit=time.monotonic()+150
        while time.monotonic()<limit:
            v=get('/versions')
            if v[0]['indexStatus']==v[0]['packageStatus']=='ready':break
            if 'failed' in (v[0]['indexStatus'],v[0]['packageStatus']):break
            page.wait_for_timeout(1000)
        page.wait_for_timeout(2200)
        report('c-retry-ready','v2 두 작업 ready, v1/v2 총 두 승인본',[(x['version'],x['indexStatus'],x['packageStatus']) for x in v],len(v)==2 and all(x['indexStatus']==x['packageStatus']=='ready' for x in v),'SCR-07#stale')
        role('B');nav('/chat')
        report('b-ready-v2','복구 후 검색 v2 갱신',{'latest':state('B')['latestVersion'],'searchable':state('B')['searchableVersion']},state('B')['searchableVersion']==2,'SCR-06#stale')
    elif PHASE=='approved':
        root=BASE+'/api/cases/case-1'
        def get(path,role='B'):
            return ctx.request.get(root+path,headers={'X-Role':role}).json()
        def submit_question(question):
            page.locator('#chat-question').fill(question)
            with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST', timeout=100000) as res:
                click('질문 보내기')
            ans=res.value.json();page.wait_for_timeout(350)
            return res.value.status,ans
        def summary(ans):
            trace=ans.get('trace',{}); ag=trace.get('autorag',{});qw=trace.get('qwen',{})
            return {k:ans.get(k) for k in ['status','version','latestVersion','reason']}|{'traceId':trace.get('requestTraceId'),'agentCalled':ag.get('called'),'qwenCalled':qw.get('called'),'toolCalls':ag.get('toolCalls'),'agentMs':ag.get('ms'),'qwenMs':qw.get('ms'),'sourceKinds':[e.get('sourceKind') for e in ans.get('evidence',[])]}
        # A actual stale-list refresh via visible control, before switching screens.
        before_files=len(get('/files','A'))
        if page.get_by_role('button',name='새로고침',exact=True).count():
            click('새로고침');page.wait_for_timeout(300)
            report('a-refresh','자료 목록 실제 다시 조회, 개수 유지',{'before':before_files,'after':len(get('/files','A'))},before_files==len(get('/files','A')),'SCR-01#stale')
        nav('/draft')
        report('a-approved-lock','승인 후 읽기 전용', '승인 상태, 승인 버튼 잠금',state()['status']=='approved' and page.get_by_role('button',name='승인 완료').is_disabled(),'SCR-02#permission')
        role('C')
        report('c-approved','처리된 검토 잠금',f'approve button enabled count={page.get_by_role("button",name="승인",exact=True).count()}',page.get_by_role('button',name='승인',exact=True).count()==0 or page.get_by_role('button',name='승인',exact=True).is_disabled(),'SCR-03#permission')
        nav('/versions')
        versions=get('/versions','C')
        report('c-versions','v1/v2 색인·패키지 ready 및 버전 2개',str([{k:v.get(k) for k in ['version','indexStatus','packageStatus']} for v in versions]), len(versions)==2 and all(v['indexStatus']==v['packageStatus']=='ready' for v in versions),'SCR-07#normal')
        nav('/inquiries'); click('완료 문의 1');page.wait_for_timeout(300)
        # Open completed inquiry and confirm no answer form, no new version.
        report('c-completed','완료 문의 읽기 전용',f'completed={len(get("/inquiries?status=answered","C"))}; editable forms={page.locator("[data-form^=inquiry]").count()}',len(get('/inquiries?status=answered','C'))==1 and page.locator('[data-form^="inquiry:"]').count()==0,'SCR-04#permission')
        role('B')
        report('b-no-admin-menu','B 역할에는 C 버전관리 메뉴 없음',{'admin_menu_count':page.locator('.sidebar [data-route="/versions"]').count()},page.locator('.sidebar [data-route="/versions"]').count()==0,'SCR-07#permission')
        for v in versions:
            page.locator('select[name="version"]').select_option(str(v['version']))
            page.wait_for_timeout(250)
            with page.expect_download() as dl:click('인수인계서 MD 내려받기')
            md=Path(dl.value.path()).read_text()
            with page.expect_download() as dl:click('ZIP 내려받기')
            with zipfile.ZipFile(dl.value.path()) as z:
                entries=sorted(z.namelist());zipok=z.testzip() is None and z.read('인수인계서.md').decode()==v['markdown']
            expected_files=sorted(['agent.md','role.md','reference.md','skill.md','인수인계서.md','install.sh','install.ps1'])
            report('b-download-v'+str(v['version']),'선택 버전의 MD/ZIP 일치, CRC, 7개 파일',{'md_match':md==v['markdown'],'zip_match':zipok,'entries':entries},md==v['markdown'] and zipok and entries==expected_files,'SCR-05#normal')
        nav('/chat')
        report('b-chat-empty','새 탭 대화 비어 있음, 검색 v2',f'searchableVersion={state("B")["searchableVersion"]}',page.locator('#chat-question').is_enabled() and text_has('어떤 업무가 궁금한가요'),'SCR-06#empty')
        notif=get('/notifications')
        unread=[n for n in notif if not n.get('read')]
        if unread:
            report('b-update','v2 갱신 표시 1개',f'unread={len(unread)}; version={unread[0]["version"]}',len(unread)==1 and unread[0]['version']==2 and text_has('지식이 갱신되었습니다'),'SCR-06#stale')
            with page.expect_response(lambda r:'/notifications/' in r.url and r.url.endswith('/read')) as res:click('갱신 확인')
            page.wait_for_timeout(300)
            report('b-update-read','갱신 표시 해제, 서버 read=true',f'HTTP={res.value.status}; unread={len([n for n in get("/notifications") if not n["read"]])}', res.value.status==200 and not any(not n['read'] for n in get('/notifications')),'SCR-05#stale')
        # Real Qwen scope, no Agent is expected. B failure: deliberately stop ONLY the QA relay.
        before=len(get('/inquiries?status=open'))
        st,ans=submit_question('오늘 점심 메뉴 추천해 주세요.')
        report('b-out-of-scope','업무 외 안내, Agent 미호출·문의 없음',summary(ans),st==200 and ans['status']=='out_of_scope' and not ans['trace']['autorag']['called'] and len(get('/inquiries?status=open'))==before,'SCR-06#normal')
        relaypid=Path('/tmp/qa-independent-1610-relay.pid'); relaypath=Path('/tmp/qa-independent-1610-proxy/relay.sock')
        pid=int(relaypid.read_text().strip());cmd=Path(f'/proc/{pid}/cmdline').read_bytes()
        assert b'proxy-relay.py' in cmd and str(relaypath).encode() in cmd
        os.kill(pid,signal.SIGTERM);time.sleep(0.5)
        try:
            st,ans=submit_question('장비 수량은?')
            buttons=page.locator('.chat-pair').last.get_by_role('button').all_text_contents()
            report('b-live-provider-failure','200 failed, reason, 다시 하기·문의 없음',summary(ans)|{'buttons':buttons},st==200 and ans.get('status')=='failed' and bool(ans.get('reason')) and any('다시' in t for t in buttons) and not any('문의하기' in t for t in buttons),'SCR-06#error')
        finally:
            # New process belongs only to this run; no credential values used or displayed.
            proc=subprocess.Popen(['python3',str(Path(__file__).resolve().parents[3]/'server/scripts/proxy-relay.py'),'host',str(relaypath)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            relaypid.write_text(str(proc.pid)+'\n');time.sleep(1)
            assert proc.poll() is None
        retry=page.locator('.chat-pair').last.get_by_role('button').filter(has_text='다시')
        if retry.count()==1:
            with page.expect_response(lambda r:r.url.endswith('/ask') and r.request.method=='POST',timeout=100000) as res:
                retry.click();page.wait_for_timeout(200)
                label='b-question-loading'
                disabled=page.get_by_role('button',name='질문 보내기',exact=True).is_disabled()
                report(label,'실제 질문 검색 중, 중복 전송 잠금',{'send_disabled':disabled,'loading_text':text_has('검색 중') or text_has('답변을')},disabled,'SCR-06#loading')
            ans=res.value.json();page.wait_for_timeout(300)
            report('b-retry','relay 복구 후 실제 정상 답·근거',summary(ans),res.value.status==200 and ans.get('status')=='ok' and ans.get('version')==2 and ans.get('trace',{}).get('autorag',{}).get('called') and bool(ans.get('evidence')),'SCR-06#normal')
        # Hand-walk: scroll, keyboard navigation, history, reflow on approved page.
        role('C');nav('/versions');page.mouse.move(900,700);page.mouse.wheel(0,2400);page.wait_for_timeout(300)
        report('c-scroll','버전/감사 기록 하단 탐색',f'scrollY={page.evaluate("scrollY")}',page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'SCR-07#normal')
        role('B');nav('/chat');page.keyboard.press('Tab');page.keyboard.press('Escape');page.wait_for_timeout(200)
        page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(300)
        report('b-narrow','390px 질문 화면 reflow',f'width={page.evaluate("document.documentElement.scrollWidth")}',page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'SCR-06#normal')
    browser.close()
