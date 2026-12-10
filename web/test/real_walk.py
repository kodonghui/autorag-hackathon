"""W07 actual integrated service browser walk; use only a fresh test case."""
import argparse
import json
import time
import zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

def run(base, data_dir, out, resume=False, resume_beta=False, resume_v2=False):
    if urlsplit(base).hostname not in ("127.0.0.1","localhost"):
        raise ValueError("Use an isolated local integration server.")
    out.mkdir(parents=True, exist_ok=True)
    root=base.rstrip("/")+"/api/cases/case-1"
    events=[];marks={};start=time.monotonic();errors=[]
    def log(name,**fields):
        row={"at_s":round(time.monotonic()-start,3),"event":name,**fields}
        events.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"events.json").write_text(json.dumps(events,ensure_ascii=False,indent=2))
    with sync_playwright() as p:
        browser=p.chromium.launch()
        context=browser.new_context(viewport={"width":1920,"height":1080},locale="ko-KR",
            record_video_dir=str(out/"raw"),record_video_size={"width":1920,"height":1080})
        page=context.new_page();page.set_default_timeout(15000);page.on("pageerror",lambda e:errors.append(str(e)))
        def get(suffix="",role="A"):
            res=context.request.get(root+suffix,headers={"X-Role":role},timeout=15000)
            return (res.status,res.json())
        def mark(name,seconds=1):
            marks[name]=round(time.monotonic()-start,3)
            (out/"marks.json").write_text(json.dumps(marks,indent=2))
            page.screenshot(path=str(out/(name+".png")))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.wait_for_timeout(int(seconds*1000))
        def role(r):
            page.locator(f'[data-role="{r}"]').click()
        def route(path):
            page.locator(f'.sidebar [data-route="{path}"]').click()
        def wait_until(fn,limit=600,label="wait"):
            begin=time.monotonic()
            while time.monotonic()-begin<limit:
                x=fn()
                if x:return x
                page.wait_for_timeout(3000)
            raise RuntimeError(label+" timed out")
        def post_capture(suffix,action,limit=120000):
            with page.expect_response(lambda r: r.url.split("?")[0]==root+suffix and r.request.method in ("POST","PATCH"),timeout=limit) as pending:
                action()
            res=pending.value;payload=res.json()
            log("api_write",path=suffix,status=res.status,requestTraceId=res.headers.get("x-trace-id"))
            return res.status,payload,res.headers.get("x-trace-id")
        def ask(question,label):
            begin=time.monotonic()
            page.locator("#chat-question").fill(question)
            status,a,_=post_capture("/ask",lambda:page.get_by_role("button",name="질문 보내기").click())
            if status!=200:
                log(label,status=status,error=a.get("error",{}).get("code"));return None,None
            trace=a.get("trace",{});agent=trace.get("autorag",{});qwen=trace.get("qwen",{})
            log(label,status=a.get("status"),version=a.get("version"),latestVersion=a.get("latestVersion"),reason=a.get("reason"),
                requestTraceId=trace.get("requestTraceId"),agentCalled=agent.get("called"),agentOK=agent.get("ok"),toolCalls=agent.get("toolCalls"),agentMs=agent.get("ms"),
                hits=agent.get("hits"),qwenCalled=qwen.get("called"),model=qwen.get("model"),qwenMs=qwen.get("ms"),elapsed_s=round(time.monotonic()-begin,3),evidenceKinds=[e.get("sourceKind") for e in a.get("evidence",[])])
            last=page.locator(".chat-pair").last
            expect(last.locator(".answer-text")).to_be_visible(timeout=30000)
            return a,last
        try:
            if not resume_beta and not resume_v2:
                if not resume:
                    status,c=get()
                    assert status==200 and c["status"]=="collecting" and get("/files")[1]==[], "Fresh isolated case required"
                    for suffix in ("/versions","/versions/latest","/knowledge?version=1","/inquiries?status=open","/notifications","/package?version=1","/handover.md?version=1"):
                        r=context.request.get(root+suffix,headers={"X-Role":"B"})
                        assert r.status==403,(suffix,r.status)
                    log("preapproval_403",count=7)
                    page.goto(base.rstrip("/")+"/?mock=0")
                    expect(page.get_by_role("heading",name="자료 수집",exact=True)).to_be_visible()
                    assert page.get_by_text("모의 응답",exact=True).count()==0
                    role("B");expect(page.get_by_text("아직 승인된 인수인계서가 없습니다.")).to_be_visible()
                    role("A");expect(page.locator("#files")).to_be_enabled()
                    files=sorted(str(x) for x in data_dir.iterdir() if x.is_file())
                    assert files
                    page.locator("#files").set_input_files(files)
                    mark("01-upload-selected",2)
                    s,u,_=post_capture("/files",lambda:page.get_by_role("button",name="업로드",exact=True).click())
                    assert s==200 and u["accepted"] and u["rejected"]
                    log("uploaded",accepted=len(u["accepted"]),rejected=len(u["rejected"]))
                    expect(page.get_by_text("지원하지 않는 파일 형식",exact=False)).to_be_visible()
                    mark("01-uploaded",2)
                    s,_,collect_trace=post_capture("/collect/close",lambda:page.get_by_role("button",name="수집 끝내기").click())
                    assert s==200
                    log("collection_start",requestTraceId=collect_trace)
                    page.wait_for_timeout(3500);mark("01-processing",2)
                    last_count=None
                    def file_finished():
                        nonlocal last_count
                        status,files=get("/files");assert status==200
                        counts=dict(Counter(x["status"] for x in files))
                        if counts!=last_count:log("file_progress",counts=counts);last_count=counts
                        return files if all(x["status"] in ("done","failed") for x in files) else False
                    terminal=wait_until(file_finished,900,"file processing")
                    for f in [x for x in terminal if x["status"]=="failed"]:
                        log("file_failure",file=f["name"],stage=f["stage"],reason=f.get("error"))
                        page.wait_for_timeout(4000)
                        s,_,_=post_capture("/files/"+f["id"]+"/retry",lambda:page.locator('[data-act="retry-file:'+f["id"]+'"]').click())
                        if s!=200:raise RuntimeError("file retry rejected")
                        wait_until(file_finished,240,"file retry")
                    terminal=get("/files")[1]
                    if any(x["status"]!="done" for x in terminal):raise RuntimeError("files not all processed")
                    log("all_files_done",count=len(terminal))
                else:
                    status,c=get()
                    assert status==200 and c["status"] in ("processing","draft") and all(f["status"]=="done" for f in get("/files")[1]), "Completed collection required to resume"
                    page.goto(base.rstrip("/")+"/?mock=0")
                    expect(page.get_by_role("heading",name="자료 수집",exact=True)).to_be_visible()
                    log("resume_existing_collection")
                def draft_done():
                    s,d=get("/draft")
                    return d if s==200 and d.get("botStatus") in ("ok","failed") and get()[1]["status"]=="draft" else False
                draft=wait_until(draft_done,600,"alpha draft")
                log("alpha_result",botStatus=draft["botStatus"],botReason=draft.get("botReason"),missing=draft["missingItems"],questions=[{"key":q["itemKey"],"state":q["state"]} for q in draft["questions"]])
                if draft["botStatus"]=="failed":
                    s,_,retry_trace=post_capture("/draft",lambda:page.locator('[data-act="retry-draft"]').click())
                    assert s==200
                    log("alpha_retry",requestTraceId=retry_trace)
                    draft=wait_until(draft_done,600,"alpha retry")
                    log("alpha_retry_result",botStatus=draft["botStatus"],botReason=draft.get("botReason"))
                assert draft["botStatus"]=="ok"
                expect(page.get_by_role("link",name="인수인계 작성으로 이동")).to_be_visible(timeout=15000)
                mark("01-processed",2)
                page.get_by_role("link",name="인수인계 작성으로 이동").click()
                expect(page.get_by_role("heading",name="인수인계 작성",exact=True)).to_be_visible()
                mark("02-draft",3)
                by_key={i["key"]:i for i in draft["items"]}
                quantity=by_key["quantity"]
                log("quantity_candidate",value=quantity.get("value"),candidates=len(quantity.get("candidates",[])),previous=[c.get("previousValue") for c in quantity.get("candidates",[]) if c.get("previousValue")])
                card=page.locator(".candidate-card").filter(has_text="장비 수량").first
                if card.count():
                    b=card.get_by_role("button",name="최신 값으로 확인")
                    if b.count():b.click();page.wait_for_timeout(1000)
                    elif quantity["state"]!="filled":
                        verified=next((c for c in quantity.get("candidates",[]) if c["value"]=="6" and c.get("previousValue")=="5" and "변경협의_v2" in c["source"].get("file","")),None)
                        if verified:
                            page.locator('[data-act="confirm:quantity:'+verified["id"]+'"]').click();page.wait_for_timeout(1000)
                            log("quantity_A_confirmation",source="PJ-018_변경협의_v2.eml",previous="5",value="6")
                spec_item=by_key.get("spec",{})
                if spec_item.get("state")!="filled":
                    verified=next((c for c in spec_item.get("candidates",[]) if "CPU 48" in (c.get("value") or "") and "512GB" in (c.get("value") or "") and "총판견적_최종" in c["source"].get("file","")),None)
                    if verified:
                        page.locator('[data-act="confirm:spec:'+verified["id"]+'"]').click();page.wait_for_timeout(1000)
                        log("spec_A_confirmation",source="PJ-018_총판견적_최종.xlsx")
                # Confirm only the documented PJ-018 answers; never fabricate missing source values.
                for q in draft["questions"]:
                    if q["itemKey"]=="extra_next_inspection" and q["state"]=="open":
                        form=page.locator('[data-form="answer:'+q["id"]+'"]')
                        form.locator("textarea").fill("2027-01-15 정기 점검, 담당 C")
                        s,_,_=post_capture("/questions/"+q["id"]+"/answer",lambda:form.get_by_role("button",name="답변 저장").click());assert s==200
                    if q["itemKey"]=="extra_maintenance_contract" and q["state"]=="open":
                        s,_,_=post_capture("/questions/"+q["id"]+"/answer",lambda:page.locator('[data-act="unknown:'+q["id"]+'"]').click());assert s==200
                s,_,_=post_capture("/draft/items/open_issues",lambda:page.locator("[data-act=no-issues]").click());assert s==200
                current=get("/draft")[1]
                log("draft_ready_check",canSubmit=current["canSubmit"],missing=current["missingItems"],po=next((i["value"] for i in current["items"] if i["key"]=="po_number"),None),quantity=next((i["value"] for i in current["items"] if i["key"]=="quantity"),None))
                mark("02-answered",3)
                if current["missingItems"]:raise RuntimeError("required items remain; need source-grounded A confirmation")
                s,pending,_=post_capture("/submit",lambda:page.get_by_role("button",name="승인 요청",exact=True).click());assert s==200
                role("C");expect(page.get_by_role("button",name="승인",exact=True)).to_be_enabled()
                mark("03-review",2)
                s,v1,_=post_capture("/approve",lambda:page.get_by_role("button",name="승인",exact=True).click());assert s==200 and v1["version"]==1
                log("approved",version=1,index=v1["indexStatus"],package=v1["packageStatus"])
                role("B");expect(page.get_by_role("heading",name="승인본",exact=True)).to_be_visible();mark("03-approved",2)
            else:
                status,c=get(role="B")
                assert status==200 and c["latestVersion"]==(2 if resume_v2 else 1), "Existing requested approval required"
                page.goto(base.rstrip("/")+"/handover?mock=0")
                expect(page.get_by_role("heading",name="승인본",exact=True)).to_be_visible()
                log("resume_v2" if resume_v2 else "resume_v1",searchableVersion=c["searchableVersion"])
            route("/chat")
            if not resume_v2:
                wait_until(lambda:get("", "B")[1]["searchableVersion"]==1,240,"v1 ready")
                expect(page.locator("#chat-question")).to_be_enabled(timeout=15000)
                normal,last=ask("장비 수량은?","quantity_answer")
                mark("04-answer",4)
                if not normal or normal["status"]!="ok" or "6" not in (normal.get("text") or "") or not normal["trace"]["autorag"]["called"] or not normal["trace"]["qwen"]["called"]:raise RuntimeError("normal Agent/Qwen answer did not pass")
                unknown,last=ask("유지보수 계약 체결 여부","maintenance_unknown")
                mark("05-unknown",2)
                if not unknown or unknown["status"]!="unknown" or not unknown["trace"]["autorag"]["called"]:raise RuntimeError("unknown Agent answer did not pass")
                s,iq,_=post_capture("/inquiries",lambda:last.get_by_role("button",name="문의하기").click());assert s==200
                if iq.get("status")=="failed":
                    s,iq,_=post_capture("/inquiries",lambda:last.get_by_role("button",name="문의 다시 하기").click());assert s==200 and iq["status"]=="open"
                mark("05-inquired",2)
                role("C");route("/inquiries");expect(page.locator(".inquiry-details h2")).to_be_visible()
                form=page.locator('[data-form^="inquiry:"]');form.locator('textarea[name="answer"]').fill("유지보수 계약 체결됨")
                if form.locator('select option[value="extra_maintenance_contract"]').count():
                    form.locator("select").select_option("extra_maintenance_contract");form.locator('textarea[name="reason"]').fill("계약 체결 확인")
                mark("05-c-answer",2)
                s,updated,_=post_capture("/inquiries/"+iq["id"]+"/answer",lambda:form.get_by_role("button",name="답변 완료").click());assert s==200 and updated["version"]["version"]==2
                role("B");route("/chat")
                if get("","B")[1]["searchableVersion"]==1:
                    old,_=ask("유지보수 계약 체결 여부","v2_building_v1_answer")
                    mark("05-stale",1)
            wait_until(lambda:get("","B")[1]["searchableVersion"]==2,240,"v2 ready")
            new,last=ask("유지보수 계약 체결 여부","v2_answer")
            mark("05-v2",3)
            assert new and new["status"]=="ok" and new["version"]==2 and any(e["sourceKind"]=="C" for e in new["evidence"]) and new["trace"]["autorag"]["called"]
            route("/handover");expect(page.get_by_role("heading",name="승인본",exact=True)).to_be_visible()
            expect(page.get_by_role("button",name="ZIP 내려받기")).to_be_enabled(timeout=120000)
            mark("06-package-ready",2)
            with page.expect_download() as dl:page.get_by_role("button",name="ZIP 내려받기").click()
            path=out/dl.value.suggested_filename;dl.value.save_as(str(path))
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None and len(z.namelist())==7
                log("package_verified",entries=z.namelist(),version=2)
            mark("06-package-download",3)
            role("C");route("/versions");expect(page.locator(".version-card")).to_have_count(2)
            mark("07-versions",1)
            log("complete",pageErrors=errors)
        except Exception as e:
            log("blocked",reason=str(e)[:400],pageErrors=errors)
            try:mark("blocked",1)
            except Exception:pass
            raise
        finally:
            video=page.video
            context.close()
            if video:print("raw video:",video.path(),flush=True)
            browser.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",required=True)
    parser.add_argument("--data",type=Path,default=Path("/home/orca/data/bootcamp-dummynator-scale/documents/PJ-018"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--resume-beta",action="store_true")
    parser.add_argument("--resume-v2",action="store_true")
    args=parser.parse_args();run(args.base,args.data,args.output,args.resume,args.resume_beta,args.resume_v2)
