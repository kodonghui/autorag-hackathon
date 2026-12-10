"""Browser rendering and request-generation guard checks; all API traffic is stubbed."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SPEC = json.loads((Path(__file__).resolve().parents[2] / "docs/06-api/openapi.json").read_text())
EX = {op["operationId"]: {code: {n: v["value"] for n, v in res.get("content", {}).get("application/json", {}).get("examples", {}).items()} for code, res in op["responses"].items()} for ops in SPEC["paths"].values() for op in ops.values() if "operationId" in op}
def fixture(op, name="normal", status="200"):
    return EX[op][status][name]

ROOT = "/api/cases/case-1"
PRE = fixture("api02", "pre_approval")
APPROVED = fixture("api02")
PENDING = dict(PRE, status="pending", collectionClosed=True)
IN_DRAFT = dict(PRE, status="draft", collectionClosed=True)
def data_for(route):
    baseline = {
        ROOT: APPROVED, ROOT+"/files": fixture("api04"), ROOT+"/draft": fixture("api08", "unfilled"),
        ROOT+"/knowledge?version=work": fixture("api06"), ROOT+"/audit": fixture("api24"),
        ROOT+"/versions/latest": fixture("api14"), ROOT+"/versions": fixture("api15"),
        ROOT+"/notifications": fixture("api21"), ROOT+"/inquiries?status=open": fixture("api18"),
        ROOT+"/inquiries?status=answered": []
    }
    if route=="/": baseline[ROOT]=PRE
    elif route=="/draft": baseline[ROOT]=IN_DRAFT
    elif route=="/review":
        baseline[ROOT]=PENDING;baseline[ROOT+"/draft"]=fixture("api11")
    return baseline
ROUTES = [
    ("/","A","자료 수집"),("/draft","A","인수인계 작성"),("/review","C","인수인계 검토"),
    ("/inquiries","C","문의함"),("/handover","B","승인본"),("/chat","B","베타봇"),("/versions","C","버전 관리")
]

def setup(page, role, data, *, fail=False, delay=0, role_guard=False, post_conflict=False, poll_updates=None):
    cfg = json.dumps({"role":role,"data":data,"fail":fail,"delay":delay,
        "roleGuard":role_guard,"postConflict":post_conflict,"pre":PRE,"approved":APPROVED,
        "review":fixture("api11"),"pollUpdates":poll_updates or {}}, ensure_ascii=False)
    page.add_init_script("""(() => {
      const cfg = """+cfg+"""; sessionStorage.setItem('autorag.role',cfg.role);
      window.seenRequests=[]; let first=true,conflict=false; const calls={};
      const oldFetch=window.fetch.bind(window);
      window.fetch=async (path,opts={})=>{
        const u=new URL(path,location.href);if(!u.pathname.startsWith('/api/'))return oldFetch(path,opts);
        const key=u.pathname+u.search,role=opts.headers?.get('X-Role');
        const method=opts.method||'GET';window.seenRequests.push({key,role,method});
        calls[key]=(calls[key]||0)+1;
        if(cfg.fail&&first){first=false;throw new TypeError('offline');}
        if(cfg.roleGuard&&key==='"""+ROOT+"""'){
          await new Promise(r=>setTimeout(r,role==='A'?800:30));
          return Response.json(role==='A'?cfg.pre:cfg.approved);
        }
        if(cfg.delay&&first){first=false;await new Promise(r=>setTimeout(r,cfg.delay));}
        if(cfg.postConflict&&method==='POST'&&key.endsWith('/approve')){
          conflict=true;return Response.json({error:{code:'INVALID_STATE',message:'최신 검토 요청을 다시 확인해 주세요.'}},{status:409});
        }
        if(conflict&&key.endsWith('/draft'))return Response.json({...cfg.review,reviewId:'review-new'});
        if(calls[key]>1&&Object.hasOwn(cfg.pollUpdates,key))return Response.json(cfg.pollUpdates[key]);
        if(Object.hasOwn(cfg.data,key))return Response.json(cfg.data[key]);
        return Response.json({error:{code:'NOT_FOUND',message:'자료 없음'}},{status:404});
      };
    })();""")

def run(base, output):
    output.mkdir(parents=True, exist_ok=True)
    checks=0
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for i,(route,role,title) in enumerate(ROUTES,1):
            for state in ("loading","error","permission","empty"):
                context=browser.new_context(viewport={"width":1920,"height":1080},locale="ko-KR")
                page=context.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                data=data_for(route)
                if state=="empty":
                    data[ROOT]=PRE if route!="/chat" else APPROVED
                    data[ROOT+"/files"]=[];data[ROOT+"/versions"]=[];data[ROOT+"/audit"]=[]
                    data[ROOT+"/inquiries?status=open"]=[];data[ROOT+"/inquiries?status=answered"]=[]
                    data[ROOT+"/notifications"]=[]
                    del data[ROOT+"/draft"]
                test_role=("B" if role!="B" else "A") if state=="permission" else role
                setup(page,test_role,data,fail=state=="error",delay=1800 if state=="loading" else 0)
                page.goto(base.rstrip("/")+route+"?mock=0",wait_until="domcontentloaded")
                if state=="permission":
                    expect(page.get_by_text("접근 권한이 없습니다.",exact=True)).to_be_visible()
                    assert page.evaluate("seenRequests.length") == 0
                elif state=="error":
                    expect(page.get_by_text("정보를 불러오지 못했습니다.",exact=True)).to_be_visible()
                    expect(page.get_by_role("alert")).to_contain_text("서버에 연결하지 못했습니다.")
                    page.screenshot(path=str(output/f"SCR{i:02d}-network-error.png"))
                    page.get_by_role("button",name="다시 조회",exact=True).click()
                    expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible()
                    expect(page.get_by_role("alert")).to_have_count(0)
                elif state=="loading":
                    expect(page.get_by_text("불러오는 중…",exact=False)).to_be_visible()
                    expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible()
                else:
                    expected={
                        "/":"아직 모인 자료가 없습니다.","/draft":"아직 작성할 초안이 없습니다.",
                        "/review":"대기 중인 검토 요청이 없습니다.","/inquiries":"열린 문의가 없습니다.",
                        "/handover":"아직 승인된 인수인계서가 없습니다.","/chat":"어떤 업무가 궁금한가요?",
                        "/versions":"아직 승인된 인수인계서가 없습니다."
                    }[route]
                    expect(page.get_by_text(expected,exact=True)).to_be_visible()
                assert page.get_by_text("모의 응답",exact=True).count()==0
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                checks+=1;context.close()
        # Previous A response is deliberately delayed and ignores AbortSignal; B must stay current.
        context=browser.new_context(viewport={"width":1920,"height":1080})
        page=context.new_page();setup(page,"A",data_for("/handover"),role_guard=True)
        page.goto(base.rstrip("/")+"/?mock=0")
        page.locator('[data-role="B"]').click()
        expect(page.get_by_role("heading",name="승인본",exact=True)).to_be_visible()
        page.wait_for_timeout(1000)
        expect(page.locator("#header-status")).to_contain_text("승인 완료")
        expect(page.locator('[data-role="B"]')).to_have_attribute("aria-pressed","true")
        assert page.evaluate("seenRequests.some(r=>r.role==='A'&&r.key.endsWith('case-1'))")
        checks+=1;context.close()
        # Review write conflict must re-fetch and show the new snapshot, not retain the old ID.
        context=browser.new_context(viewport={"width":1920,"height":1080})
        page=context.new_page();setup(page,"C",data_for("/review"),post_conflict=True)
        page.goto(base.rstrip("/")+"/review?mock=0")
        page.get_by_role("button",name="승인",exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text("최신 검토 요청")
        expect(page.locator(".review-banner")).to_contain_text("review-new")
        checks+=1;context.close()
        # The camelCase bot contract distinguishes running and failed from ordinary draft.
        for name,text in (("running","알파봇이 초안과 보완 질문을 만들고 있습니다."),("bot_failed","알파봇 처리 실패")):
            context=browser.new_context(viewport={"width":1920,"height":1080})
            page=context.new_page();data=data_for("/draft");data[ROOT+"/draft"]=fixture("api08",name)
            setup(page,"A",data);page.goto(base.rstrip("/")+"/draft?mock=0")
            expect(page.get_by_text(text,exact=False)).to_be_visible()
            expect(page.get_by_role("button",name="승인 요청")).to_be_disabled()
            if name=="bot_failed":expect(page.get_by_role("button",name="다시 만들기")).to_be_enabled()
            checks+=1;context.close()
        # A observes a rejection without changing roles or manually reloading.
        context=browser.new_context(viewport={"width":1920,"height":1080})
        page=context.new_page();data=data_for("/draft")
        setup(page,"A",data,poll_updates={ROOT+"/draft":dict(data[ROOT+"/draft"],rejectReason="납품 장소 재확인")})
        page.goto(base.rstrip("/")+"/draft?mock=0")
        expect(page.get_by_role("heading",name="인수인계 작성")).to_be_visible()
        expect(page.get_by_text("반려 사유: 납품 장소 재확인",exact=True)).to_be_visible(timeout=10000)
        checks+=1;context.close()
        # Another C tab completes an inquiry; polling moves it out of the open list.
        context=browser.new_context(viewport={"width":1920,"height":1080})
        page=context.new_page();data=data_for("/inquiries")
        setup(page,"C",data,poll_updates={ROOT+"/inquiries?status=open":[],ROOT+"/inquiries?status=answered":fixture("api18","answered")})
        page.goto(base.rstrip("/")+"/inquiries?mock=0")
        expect(page.locator(".inquiry-card")).to_have_count(1)
        expect(page.get_by_text("열린 문의가 없습니다.",exact=True)).to_be_visible(timeout=10000)
        page.get_by_role("button",name="완료 문의",exact=False).click()
        expect(page.locator(".answer-complete")).to_be_visible()
        checks+=1;context.close()
        # Reflow/keyboard/hover: every screen at 390 and 768; 1920 checked above and in walk.
        for width in (390,768):
            for route,role,title in ROUTES:
                context=browser.new_context(viewport={"width":width,"height":844},locale="ko-KR")
                page=context.new_page();setup(page,role,data_for(route));page.goto(base.rstrip("/")+route+"?mock=0")
                expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width,route)
                checks+=1;context.close()
        context=browser.new_context(viewport={"width":1920,"height":1080})
        page=context.new_page();setup(page,"A",data_for("/handover"));page.goto(base.rstrip("/")+"/?mock=0")
        page.locator('[data-role="C"]').focus();page.keyboard.press("Enter")
        expect(page.locator('[data-role="C"]')).to_have_attribute("aria-pressed","true")
        expect(page.get_by_role("heading",name="인수인계 검토",exact=True)).to_be_visible()
        el=page.locator('[data-role="B"]')
        before=el.evaluate("(e)=>getComputedStyle(e).backgroundColor")
        el.hover();page.wait_for_timeout(200)
        assert el.evaluate("(e)=>getComputedStyle(e).backgroundColor")!=before
        checks+=1;context.close()
        browser.close()
    print(f"PASS: {checks} browser state/reflow checks (7 routes × loading/network recovery/permission/empty, delayed role response, stale 409/role polling, bot running/failed, 390/768 reflow, keyboard/hover); named contract data via stub, not backend")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--base",default="http://127.0.0.1:8765");parser.add_argument("--output",type=Path,default=Path("/tmp/autorag-web-states"));args=parser.parse_args()
    run(args.base,args.output)
