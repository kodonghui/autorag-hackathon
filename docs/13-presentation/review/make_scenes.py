# 장면 검토 페이지(review/scenes.html) 만들기. 캡처는 같은 폴더의 p00~p24.png(1920×1080, deck/index.html#pN).
# 대사: 새 대사(T1~T8)는 tts-lines.md 표에서 읽고, 원본 조각은 cut-plan.md SCENE 표의 [원본 sN-K] 글을 씀.
# 초: 원본 음성은 boundary-metrics.tsv의 duration_s + 넘김 간격 0.35초(덱 min이 더 길면 min), 새 대사는 덱 SEQ의 무음 길이.
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DUR = {"s1-0": 11.65, "s1-3": 10.30, "s2-1": 3.84, "s2-2": 3.76, "s2-3": 7.54, "s2-4": 6.44, "s3-4": 4.86,
       "s1-5": 4.00, "s5-1": 3.82, "s5-2": 6.66, "s5-3": 5.77, "s6-1": 5.92, "s6-2": 5.36, "s6-3": 3.04,
       "s7-3": 6.64, "s11-0": 9.12}  # '/home/orca/work/nagalge-verify/out/audio/boundary-metrics.tsv' duration_s
SCN = {1: "문제 제기", 2: "원인", 3: "시장", 4: "해결 방법", 5: "오늘 만든 것", 6: "시연", 7: "마무리"}

# build_final.py SEQ와 같은 순서(25단계, W = 대사 없는 흐름 장면)
SEQ = [(1, "", "s1-0", 0), (1, "", "s1-3", 0),
       (2, "", "s2-1", 0), (2, "", "s2-2", 0), (2, "", "s2-3", 0), (2, "", "s2-4", 0), (2, "", "T1", 7000),
       (3, "", "s3-4", 0),
       (4, "", "s1-5", 0), (4, "", "s5-1", 0), (4, "", "s5-2", 0), (4, "", "s5-3", 0),
       (5, "① 검색 실험", "T2", 12000), (5, "② 검색 설계", "T3", 5000), (5, "흐름 ①~⑩", "W", 4000), (5, "③ 알파봇", "T4", 7000), (5, "④ 베타봇", "T5", 6000),
       (6, "컷 1 자료 올리기", "s6-1", 7000), (6, "컷 2 알파봇 초안", "s6-2", 5400), (6, "컷 2 알파봇 초안", "T6", 3600),
       (6, "컷 3 승인", "s6-3", 5000), (6, "컷 4 질문과 답", "T7", 9000), (6, "컷 5 모름 → 문의 → 새 버전", "s7-3", 12000),
       (6, "컷 6 패키지", "T8", 6000),
       (7, "", "s11-0", 0)]

cut = (ROOT / "cut-plan.md").read_text(encoding="utf-8")
orig = {m.group(1): m.group(2) for m in re.finditer(r"\[(?:원본|고침) (s\d+-\d+)\] \"([^\"]+)\"", cut)}
tts = {}
for line in (ROOT / "tts-lines.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\| (T\d)\b[^|]*\| [^|]*\| ([^|]+) \| (\d+) \|", line)
    if m:
        tts[m.group(1)] = m.group(2).strip()

cards, total = [], 0.0
for k, (sc, step, cid, ms) in enumerate(SEQ):
    if cid == "W":
        sec, text, tag = ms / 1000, "(대사 없음) 나, 갈게 흐름 ①~⑩ → ④ 알파봇 초안·⑧ 베타봇 답 강조 → ④ 쪽으로 확대", "대사 없음"
    elif cid.startswith("T"):
        sec, text, tag = ms / 1000, tts[cid], f"새 대사 {cid} · TTS 승인 전(무음 자리)"
    else:
        sec, text, tag = max(DUR[cid] + 0.35, ms / 1000), orig[cid], f"원본 음성 {cid} · {DUR[cid]:.2f}초"
    total += sec
    head = f"{sc}장 · {SCN[sc]}" + (f" · {step}" if step else "")
    cards.append(f"""<article id="p{k:02d}">
<a href="p{k:02d}.png"><img src="p{k:02d}.png" alt="p{k:02d} {html.escape(head)}" width="1920" height="1080"></a>
<div class="meta"><div class="top"><span class="pos">p{k:02d}</span><b>{html.escape(head)}</b><span class="sec">{sec:.1f}초</span></div>
<p class="line">{html.escape(text)}</p><p class="tag">SCENE-{sc:03d} · {html.escape(tag)}</p></div></article>""")

page = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>장면 검토</title><style>
:root{{--bg:#EFE9DC;--card:#faf7f0;--ink:#1d1b17;--sub:#5f584c;--red:#C8321E;--line:#d8d0bf}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Pretendard,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;word-break:keep-all}}
header{{max-width:1240px;margin:0 auto;padding:32px 16px 8px}}h1{{margin:0;font-size:28px}}header p{{margin:4px 0 0;color:var(--sub)}}
main{{max-width:1240px;margin:0 auto;padding:16px;display:grid;gap:20px}}
article{{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr)}}
img{{display:block;width:100%;height:auto;border-right:1px solid var(--line)}}.meta{{padding:16px 20px}}
.top{{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}}.pos{{font:700 14px/1 ui-monospace,monospace;color:var(--sub)}}.sec{{margin-left:auto;font-weight:800;color:var(--red)}}
.line{{font-size:19px;margin:12px 0}}.tag{{margin:0;font-size:14px;color:var(--sub)}}
@media (max-width:820px){{article{{grid-template-columns:1fr}}img{{border-right:0;border-bottom:1px solid var(--line)}}}}
</style></head><body><header><h1>장면 검토 · 25단계</h1>
<p>1920×1080 캡처 · 대사는 새 대사 tts-lines.md, 원본 조각 cut-plan.md 기준 · 합계 {total:.1f}초({int(total//60)}분 {total%60:.0f}초)</p>
<p>초: 원본 음성 길이 + 넘김 간격 0.35초(시연 컷은 컷 최소 길이가 더 길면 그 값), 새 대사는 무음 자리 길이</p></header>
<main>
{chr(10).join(cards)}
</main></body></html>
"""
(HERE / "scenes.html").write_text(page, encoding="utf-8")
print(len(cards), f"{total:.2f}")
