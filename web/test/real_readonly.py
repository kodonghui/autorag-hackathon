"""Actual service route/download/role checks on an already approved test case."""
import argparse
import json
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

def run(base, out):
    assert urlsplit(base).hostname in ("127.0.0.1", "localhost")
    out.mkdir(parents=True,exist_ok=True)
    root=base.rstrip("/")+"/api/cases/case-1"
    results={}
    with sync_playwright() as p:
        browser=p.chromium.launch()
        ctx=browser.new_context(viewport={"width":1920,"height":1080},locale="ko-KR")
        page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        def get(path,role):
            return ctx.request.get(root+path,headers={"X-Role":role})
        case=get("","A").json();assert case["latestVersion"]>=1
        v1=next(v for v in get("/versions","B").json() if v["version"]==1)
        assert v1["packageStatus"]=="ready"
        assert ctx.request.get(root).status==400
        assert ctx.request.get(root,headers={"X-Role":"X"}).status==400
        assert get("/draft","B").status==403
        assert get("/knowledge?version=work","B").status==403
        results["roleBoundary"]="400/403 pass"
        page.goto(base.rstrip("/")+"/?mock=0")
        expect(page.get_by_role("heading",name="자료 수집",exact=True)).to_be_visible()
        assert page.get_by_text("모의 응답",exact=True).count()==0
        expect(page.locator("#files")).to_be_disabled()
        page.locator('.sidebar [data-route="/draft"]').click()
        expect(page.get_by_role("button",name="승인 완료")).to_be_disabled()
        page.screenshot(path=str(out/"A-approved-lock.png"))
        page.locator('[data-role="C"]').click()
        expect(page.get_by_role("heading",name="인수인계 검토")).to_be_visible()
        page.locator('.sidebar [data-route="/inquiries"]').click()
        expect(page.get_by_role("heading",name="문의함")).to_be_visible()
        page.locator('.sidebar [data-route="/versions"]').click()
        expect(page.get_by_role("heading",name="버전 관리")).to_be_visible()
        page.screenshot(path=str(out/"C-versions.png"))
        audit=get("/audit","C").json()
        results["auditActions"]=sorted(set(a["action"] for a in audit))
        page.locator('[data-role="B"]').click()
        expect(page.get_by_role("heading",name="승인본",exact=True)).to_be_visible()
        page.locator('select[name="version"]').select_option("1")
        with page.expect_download() as dl:page.get_by_role("button",name="인수인계서 MD 내려받기").click()
        mdpath=out/dl.value.suggested_filename;dl.value.save_as(str(mdpath))
        assert mdpath.read_text()==v1["markdown"]
        with page.expect_download() as dl:page.get_by_role("button",name="ZIP 내려받기").click()
        zpath=out/dl.value.suggested_filename;dl.value.save_as(str(zpath))
        with zipfile.ZipFile(zpath) as z:
            assert z.testzip() is None
            assert set(z.namelist())=={"agent.md","role.md","reference.md","skill.md","인수인계서.md","install.sh","install.ps1"}
            assert z.read("인수인계서.md").decode()==v1["markdown"]
            results["zipEntries"]=z.namelist()
        page.screenshot(path=str(out/"B-selected-v1-download.png"))
        page.locator('.sidebar [data-route="/chat"]').click()
        expect(page.get_by_role("heading",name="베타봇",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        results["routes"]=7;results["pageErrors"]=errors;assert not errors
        results["selectedV1MarkdownMatches"]=True
        results["publishedCandidateArrays"]=sum(bool(i.get("candidates")) for i in v1["items"])
        (out/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
        print(json.dumps(results,ensure_ascii=False))
        ctx.close();browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args();run(a.base,a.output)
