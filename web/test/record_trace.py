"""Record actual alpha ai_calls telemetry selected from the isolated service DB.

Input JSON must contain only requestTraceId, graph/node/provider/model, token counts,
milliseconds and result. No prompt, output, document text, or credentials.
"""
import argparse
import html
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

def main(source, out):
    data=json.loads(source.read_text())
    rows=data["rows"]
    assert rows and all(r["provider"] in ("qwen","autorag_agent") for r in rows)
    out.mkdir(parents=True,exist_ok=True)
    esc=lambda v:html.escape("—" if v is None else str(v))
    names={"write_draft":"초안 작성","make_question":"보완 질문","search_materials":"자료 검색"}
    trs="".join("<tr><td>"+esc(names.get(r["node"],r["node"]))+"</td><td>"+esc("Qwen" if r["provider"]=="qwen" else "AutoRAG Agent")+"</td><td><strong>"+esc(r["model"])+"</strong></td><td>"+esc(r.get("input_tokens"))+"</td><td>"+esc(r.get("output_tokens"))+"</td><td>"+esc(round(r["ms_total"]/1000,2))+"초</td><td>"+esc(r["result"])+"</td></tr>" for r in rows)
    pagefile=out/"alpha-trace.html"
    pagefile.write_text("""<!doctype html><html lang="ko"><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;background:#f5f7f6;color:#173f3b;font:28px/1.55 'Noto Sans KR','Malgun Gothic',system-ui,sans-serif;word-break:keep-all}
    main{margin:75px 95px;background:white;border:2px solid #dbe5e2;border-radius:24px;padding:54px 60px}
    small{font-size:22px;color:#546c6a}h1{font-size:52px;margin:10px 0 35px;letter-spacing:-.04em}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:20px 14px;border-bottom:1px solid #dbe5e2}th{font-size:22px;background:#e7f4ef}td{font-size:28px}td strong{color:#176c57;font-size:30px}code{font-size:23px;overflow-wrap:anywhere}footer{margin-top:30px;color:#546c6a;font-size:22px}
    </style><main><small>PJ-018 · 알파봇</small><h1>초안 생성 호출 기록</h1><table><thead><tr><th>작업</th><th>호출 대상</th><th>모델</th><th>입력 토큰</th><th>출력 토큰</th><th>소요 시간</th><th>결과</th></tr></thead><tbody>"""+trs+"""</tbody></table><footer>요청 ID <code>"""+esc(data["requestTraceId"])+"""</code></footer></main></html>""",encoding="utf-8")
    with sync_playwright() as p:
        browser=p.chromium.launch()
        context=browser.new_context(viewport={"width":1920,"height":1080},locale="ko-KR",record_video_dir=str(out),record_video_size={"width":1920,"height":1080})
        page=context.new_page();page.goto(pagefile.as_uri());page.wait_for_timeout(4000)
        page.screenshot(path=str(out/"alpha-trace.png"))
        video=page.video
        context.close();print(video.path());browser.close()
        assert pagefile.exists()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("out",type=Path);a=p.parse_args();main(a.source,a.out)
