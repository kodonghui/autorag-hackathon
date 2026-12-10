"""PJ-018 browser walk against the standalone mock preview, not real AI evidence."""
from pathlib import Path
import argparse
import re
import zipfile
from playwright.sync_api import sync_playwright, expect

def run(base, output):
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, locale="ko-KR")
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        def role(name):
            page.locator(f'[data-role="{name}"]').click()
        def route(path):
            page.locator(f'.sidebar [data-route="{path}"]').click()
            expect(page).to_have_url(re.compile(re.escape(path)+r"(?:\?|$)"))
        def capture(name):
            page.screenshot(path=str(output / f"{name}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
            assert page.evaluate("getComputedStyle(document.body).wordBreak === 'keep-all'"), name
        def ask(question, expected):
            page.locator('#chat-question').fill(question)
            page.get_by_role("button", name="질문 보내기").click()
            last = page.locator(".chat-pair").last
            if expected in ("업무 범위 외", "호출 실패"):
                expect(last.locator(".message-content > .row > div:first-child .badge")).to_have_text(expected)
            else:
                expect(last.locator(".answer-text")).to_have_text(expected)
            return last
        page.goto(base.rstrip("/") + "/?mock=1")
        expect(page.get_by_text("모의 응답", exact=True)).to_be_visible()
        role("B")
        expect(page.get_by_text("아직 승인된 인수인계서가 없습니다.")).to_be_visible()
        route("/chat")
        expect(page.get_by_text("아직 승인된 인수인계서가 없습니다.")).to_be_visible()
        capture("SCR06-permission")
        role("A")
        page.locator("#files").set_input_files([
            {"name": "PJ-018_발주서_최종.xlsx", "mimeType": "application/octet-stream", "buffer": b"x"},
            {"name": "PJ-018_변경협의_v2.eml", "mimeType": "message/rfc822", "buffer": b"x"},
            {"name": "실패.pdf", "mimeType": "application/pdf", "buffer": b"x"},
            {"name": "미지원.png", "mimeType": "image/png", "buffer": b"x"},
        ])
        page.get_by_role("button", name="업로드", exact=True).click()
        expect(page.get_by_text("미지원.png", exact=False)).to_be_visible()
        page.get_by_role("button", name="수집 끝내기").click()
        page.get_by_role("button", name="다시 하기").click()
        expect(page.get_by_role("link", name="인수인계 작성으로 이동")).to_be_visible()
        expect(page.locator("#files")).to_be_disabled()
        capture("SCR01-complete")
        page.get_by_role("link", name="인수인계 작성으로 이동").click()
        page.get_by_role("button", name="승인 요청").click()
        expect(page.get_by_role("alert").get_by_text("필수 항목을 채워 주세요.", exact=False)).to_be_visible()
        capture("SCR02-required")
        page.get_by_role("button", name="최신 값으로 확인").click()
        q1 = page.locator('[data-form="answer:question-1"]')
        q1.locator("textarea").fill("2027-01-15 정기 점검, 담당 C")
        q1.get_by_role("button", name="답변 저장").click()
        page.locator('[data-act="unknown:question-2"]').click()
        page.locator("[data-act=no-issues]").click()
        expect(page.get_by_text("승인 요청 가능", exact=True)).to_be_visible()
        capture("SCR02-ready")
        page.get_by_role("button", name="승인 요청").click()
        expect(page.get_by_role("button", name="승인 대기 중")).to_be_disabled()
        role("C")
        expect(page.get_by_role("button", name="승인", exact=True)).to_be_visible()
        capture("SCR03-review")
        page.get_by_role("button", name="반려", exact=True).click()
        expect(page.locator("#edit-dialog")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#edit-dialog")).not_to_be_visible()
        page.get_by_role("button", name="승인", exact=True).click()
        expect(page.get_by_text("v1 · 승인 완료", exact=True)).to_be_visible()
        role("B")
        expect(page.get_by_role("heading", name="승인본", exact=True)).to_be_visible()
        capture("SCR05-v1")
        route("/chat")
        expect(page.locator("#chat-question")).to_be_enabled(timeout=15000)
        po = ask("발주 번호", "PJ-018-PO")
        expect(po.get_by_text("호출 성공", exact=True)).to_be_visible()
        capture("SCR06-po")
        inspection = ask("정기 점검 날짜와 담당은?", "2027-01-15 정기 점검, 담당 C")
        expect(inspection.get_by_text("A 작성", exact=True)).to_be_visible()
        ask("오늘 날씨", "업무 범위 외")
        failed = ask("검색 실패", "호출 실패")
        expect(failed.get_by_role("button", name="다시 질문하기")).to_be_visible()
        expect(failed.get_by_role("button", name="문의하기")).to_have_count(0)
        unknown = ask("유지보수 계약 체결 여부", "모름")
        expect(unknown.get_by_role("button", name="문의하기")).to_be_visible()
        capture("SCR06-unknown")
        unknown.get_by_role("button", name="문의하기").click()
        expect(unknown.get_by_text("문의 등록 완료", exact=False)).to_be_visible()
        role("C")
        route("/inquiries")
        expect(page.locator(".inquiry-details h2")).to_have_text("유지보수 계약 체결 여부")
        capture("SCR04-open")
        page.locator('[data-form^="inquiry:"] textarea[name="answer"]').fill("유지보수 계약 체결됨")
        page.locator('[data-form^="inquiry:"] select').select_option("extra_maintenance_contract")
        page.locator('[data-form^="inquiry:"] textarea[name="reason"]').fill("계약 체결 확인")
        page.get_by_role("button", name="답변 완료", exact=True).click()
        expect(page.get_by_text("v2 승인본에 반영", exact=False)).to_be_visible()
        capture("SCR04-complete")
        role("B")
        route("/chat")
        expect(page.get_by_text("지식이 갱신되었습니다 · v2")).to_be_visible()
        stale = ask("유지보수 계약 체결 여부", "모름")
        expect(stale.get_by_text("답변 v1", exact=True)).to_be_visible()
        expect(stale.get_by_text("당시 최신 v2", exact=True)).to_be_visible()
        capture("SCR06-stale")
        page.get_by_role("button", name="갱신 확인").click()
        expect(page.get_by_text("지식이 갱신되었습니다 · v2")).to_have_count(0)
        page.get_by_text("최신 지식 검색 가능", exact=True).wait_for(timeout=20000)
        ready = ask("유지보수 계약 체결 여부", "유지보수 계약 체결됨")
        expect(ready.get_by_text("답변 v2", exact=True)).to_be_visible()
        expect(ready.get_by_text("C 답변", exact=True)).to_be_visible()
        capture("SCR06-v2")
        route("/handover")
        expect(page.locator('select[name="version"]')).to_have_value("2")
        expect(page.get_by_role("button", name="ZIP 내려받기")).to_be_enabled()
        with page.expect_download() as dl:
            page.get_by_role("button", name="ZIP 내려받기").click()
        zip_path = output / dl.value.suggested_filename
        dl.value.save_as(str(zip_path))
        with zipfile.ZipFile(zip_path) as z:
            assert z.testzip() is None
            assert set(z.namelist()) == {"agent.md", "role.md", "reference.md", "skill.md", "인수인계서.md", "install.sh", "install.ps1"}
            assert "유지보수 계약 체결됨" in z.read("인수인계서.md").decode()
        page.locator('select[name="version"]').select_option("1")
        with page.expect_download() as dl:
            page.get_by_role("button", name="인수인계서 MD 내려받기").click()
        assert dl.value.suggested_filename == "handover-v1.md"
        md_path = output / dl.value.suggested_filename
        dl.value.save_as(str(md_path))
        assert "모름" in md_path.read_text() and "유지보수 계약 체결됨" not in md_path.read_text()
        capture("SCR05-selected-v1")
        role("C")
        route("/versions")
        expect(page.locator(".version-card")).to_have_count(2)
        capture("SCR07-ready")
        page.evaluate("import('/mock.js').then(m => {m.failMockBuild(2,'index');m.failMockBuild(2,'package')})")
        page.get_by_role("button", name="새로고침").click()
        expect(page.get_by_text("색인 생성 실패", exact=True)).to_be_visible()
        expect(page.get_by_text("패키지 생성 실패", exact=True)).to_be_visible()
        capture("SCR07-failed")
        role("B")
        route("/chat")
        expect(page.get_by_text("v1 검색 중 · 최신 v2 색인 실패", exact=True)).to_be_visible()
        failed_index = ask("유지보수 계약 체결 여부", "모름")
        expect(failed_index.get_by_text("답변 v1", exact=True)).to_be_visible()
        capture("SCR06-v2-index-failed")
        role("C")
        route("/versions")
        page.locator('[data-act="retry-index:2"]').click()
        expect(page.locator('[data-act="retry-index:2"]')).to_have_count(0)
        page.locator('[data-act="retry-package:2"]').click()
        expect(page.locator('[data-act="retry-package:2"]')).to_have_count(0)
        capture("SCR07-retrying")
        expect(page.locator(".version-card").first.get_by_text("준비 완료", exact=True)).to_have_count(2, timeout=20000)
        capture("SCR07-recovered")
        assert not errors, errors
        print("PASS: mock PJ-018 A→C→B→C→B (7 routes); 4 answer states, retry/403 lock, A/C evidence, stale v1→ready v2, v2 index failure→v1 fallback, C build retry, ZIP CRC + 7 names, selected MD, no page errors")
        browser.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, default=Path("/tmp/autorag-web-walk"))
    args = parser.parse_args()
    run(args.base, args.output)
