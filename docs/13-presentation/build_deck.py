"""멘토링 덱(12/9)에서 3분 영상용 덱을 만든다.
실행: python3 -I docs/13-presentation/build_deck.py  (저장소 루트에서)
결과: docs/13-presentation/deck/index.html
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source" / "mentoring-deck-2026-12-09.html"
import os
OUT = Path(os.environ["DECK_OUT"]) if os.environ.get("DECK_OUT") else ROOT / "deck" / "index.html"  # 시험 빌드는 DECK_OUT으로 다른 곳에(커밋하지 않음)

s = SRC.read_text(encoding="utf-8")


def rep(a, b, count=1):
    global s
    n = s.count(a)
    assert n >= 1, f"not found: {a[:60]}"
    s = s.replace(a, b, count)


# 장 번호(새 순서)
rep('<b>다섯 번째 장</b> · 해결 방법', '<b>네 번째 장</b> · 해결 방법')
rep('<b>열한 번째 장</b> · 마무리', '<b>일곱 번째 장</b> · 마무리')
# [화면 맞춤] 동희님 의견(15:54~15:55): 봇 그림 앞에 멘토링 덱 '여섯 번째 장 · 흐름'(①~⑩)을 그대로 쓰고, 오늘 바뀐 것만 고침.
rep('<b>여섯 번째 장</b> · 흐름', '<b>다섯 번째 장</b> · 오늘 만든 것')
rep('>⑥ 승인</text>', '>⑥ 승인 → v1</text>')
rep('>승인 → 새 버전</text>', '>승인 → 새 버전 v2</text>')
rep('>⑩ 한 달 뒤 · 패키지 → 드라이브 · 후임자 AI</text>', '>⑩ 패키지 → Claude Code</text>')
rep('<span style="color:#E8732A">읽고 묻는 건 AI</span>', '<span style="color:#B4521A">읽고 묻는 건 AI</span>')  # [화면 맞춤] 대비 4.5:1

# 2장 'AI도 같이 퇴사' 단계: 원래 23초 대사에 맞춘 움직임을 줄인 대사(약 8초)에 맞춤
rep("[[300,'a20'],[3100,'a21'],[7700,'a22'],[12700,'a23'],[15500,'a24']]",
    "[[200,'a20'],[900,'a21'],[2000,'a22'],[3300,'a23'],[4200,'a24']]")
rep("},19600));T2.push(setTimeout(()=>$('a25').classList.add('on'),20600))",
    "},5400));T2.push(setTimeout(()=>$('a25').classList.add('on'),6000))")

# 원래 시작 코드(해시로 장 열기)는 새 재생 목록이 대신함
i0 = s.index("const m=(location.hash||'')")
i1 = s.index("</script></body></html>")
s = s[:i0] + s[i1:]


# ───────── 동작 줄이기: 이동만 뺌(CORTHEX AX 규칙 7) ─────────
# 원본 규칙은 모든 움직임을 0.25초로 줄이고 단계 안 지연을 0으로 만들어 쌓는 순서가 무너짐.
# 바꾼 규칙: 이동(transform·top·left 등)만 전환에서 빼고, 흐려졌다 나타나기·순서·지연·강조·선 그리기는 그대로 둠.
OLD_RM = "@media (prefers-reduced-motion:reduce){*{transition-duration:.25s!important;animation-duration:.25s!important;animation-delay:0s!important;animation-iteration-count:1!important}}"
rep(OLD_RM, "")
MOVE = {"transform", "translate", "scale", "rotate", "top", "left", "right", "bottom"}
SAFE_ALL = ["opacity", "color", "background-color", "border-color", "box-shadow", "filter", "stroke", "fill", "stroke-dashoffset", "width", "height"]


def split_top(v):
    out, depth, cur = [], 0, ""
    for ch in v:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def still(v):
    keep = []
    for ent in split_top(v):
        tok = ent.split()
        if not tok:
            continue
        if re.match(r"^[\d.]+m?s$", tok[0]):
            prop, rest = "all", ent
        else:
            prop, rest = tok[0], ent[len(tok[0]):].strip()
        if prop == "all":
            keep += [f"{q} {rest}" for q in SAFE_ALL]
        elif prop not in MOVE:
            keep.append(ent)
    return ", ".join(keep) if keep else "none"


css_all = "".join(re.findall(r"<style[^>]*>(.*?)</style>", s, re.S))
css_all = re.sub(r"/\*.*?\*/", "", css_all, flags=re.S)
rm_rules = []
for sel, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", css_all):
    t = re.search(r"(?:^|;)\s*transition\s*:([^;]*)", body)
    if not t:
        continue
    v = t.group(1).strip()
    nv = still(v)
    if nv != v:
        rm_rules.append(f"{sel.strip()}{{transition:{nv}}}")
RM_CSS = ("@media (prefers-reduced-motion:reduce){" + "".join(rm_rules)
          + "@keyframes tk{from{opacity:0}to{opacity:1}}"
          + "@keyframes up{from{opacity:0}to{opacity:1}}"
          + "@keyframes slam{from{opacity:0;transform:rotate(-12deg)}to{opacity:1;transform:rotate(-12deg)}}"
          + "@keyframes slam4{from{opacity:0;transform:rotate(-12deg)}to{opacity:1;transform:rotate(-12deg)}}"
          + "@keyframes push{from{transform:none}to{transform:none}}"
          + "@keyframes drop{from{opacity:0;transform:translateY(0) rotate(var(--r))}to{opacity:1;transform:translateY(0) rotate(var(--r))}}"
          + "@keyframes ring{from{transform:none}to{transform:none}}"
          + "@keyframes blink8{from{transform:none}to{transform:none}}"
          + "@keyframes sweep{0%{opacity:.8;left:950px}90%{opacity:.8}100%{opacity:0;left:950px}}"
          + "}")

# ───────── 새 장면 CSS ─────────
CSS = r"""
/* ===== 5장 오늘 만든 것 · 6장 시연 ===== */
#sc12,#sc13{background:#EFE9DC;color:#1d1b17}
#sc12 .pn{position:absolute;inset:0;opacity:0;transition:opacity .6s}
#sc12 .pn.on{opacity:1}
#sc12 h2,#sc13 h2{position:absolute;left:110px;top:130px;font:900 64px/1.25 "Noto Serif KR",serif;letter-spacing:-1px}
#sc12 .lead{position:absolute;left:110px;top:225px;font:600 32px Pretendard;color:#6b6457}
#sc6.hl48 #n4 rect,#sc6.hl48 #n8 rect{stroke:#C8321E!important;stroke-width:6!important;transition:stroke 300ms cubic-bezier(.23,1,.32,1)}
#sc6 svg.flow6{transition:transform 900ms cubic-bezier(.23,1,.32,1),opacity 900ms cubic-bezier(.23,1,.32,1);transform-origin:1094px 635px}
#sc6.zoom6 svg.flow6{transform:scale(1.8);opacity:.15}
@media (prefers-reduced-motion:reduce){#sc6 svg.flow6{transition:opacity 900ms cubic-bezier(.23,1,.32,1)}#sc6.zoom6 svg.flow6{transform:none}}
.bars12{position:absolute;left:110px;top:286px;width:1700px} /* [화면 맞춤] 실험 칸 전부, 한 칸 한 줄 */
.bars12 .gh{font:800 24px/28px Pretendard;color:#1d1b17;padding-top:6px;border-bottom:2px solid #b9b09d}
.bars12.many{top:276px} .bars12.many .row{min-height:26px} .bars12.many .nm{line-height:1.05;padding:0} .bars12.many .gh{line-height:26px;padding-top:2px} /* [화면 맞춤] 2차 실험처럼 칸이 많을 때 */
.bars12 .row{display:grid;grid-template-columns:960px 470px 230px;column-gap:20px;align-items:center;min-height:32px;border-bottom:1px solid #ddd5c4}
.bars12 .nm{font:700 24px/1.2 Pretendard;color:#3a362f;word-break:keep-all;padding:1px 0}
.bars12 .nm .cd{display:inline-block;min-width:86px;font:800 24px Pretendard;color:#6b6457}
.bars12 .nm .cp{font-weight:600;color:#6b6457}
.bars12 .nm .cmp{display:block;font:800 24px Pretendard;color:#C8321E}
.bars12 .tr{height:18px;background:rgba(255,253,247,.7);border:2px dashed #cfc6b4;position:relative}
.bars12 .fl{position:absolute;left:0;top:0;bottom:0;width:0;background:#E8732A;transition:width 1.2s cubic-bezier(.23,1,.32,1)}
.bars12 .row.g .fl{background:#8a8170}
.bars12 .row.k .fl{background:#b8936e}
.bars12 .ci{position:absolute;top:-5px;bottom:-5px;border-left:3px solid #1d1b17;border-right:3px solid #1d1b17}
.bars12 .ci::after{content:'';position:absolute;left:0;right:0;top:50%;height:3px;margin-top:-1.5px;background:#1d1b17}
.bars12 .v{font:800 26px/1.1 Pretendard;text-align:right;color:#6b6457;white-space:nowrap}
.bars12 .v small{font:700 24px Pretendard}
.bars12 .row.best .nm,.bars12 .row.best .v{color:#A82A17} /* [화면 맞춤] 1366 폭 대비 4.5:1 */
.bars12 .row.best .fl{background:#C8321E}
.bars12 .row.base .v{color:#1d1b17}
.bars12 .dts{float:right;display:inline-flex;font-style:normal} .bars12 .dts i{display:inline-block;text-align:center;font:700 24px/1.2 Pretendard;font-style:normal;color:#3a362f}
.bars12 .dts .rs{text-align:right;font-weight:800} .bars12 .dh{display:grid;grid-template-columns:960px 470px 230px;column-gap:20px;align-items:end;padding-bottom:4px}
.bars12 .dh .dts{float:none;justify-self:end} .bars12 .dh .dts i{font:800 24px/1.1 Pretendard;color:#6b6457} .bars12 .dh .dv{grid-column:3;text-align:right;font:800 24px Pretendard;color:#6b6457}
.bars12 .row.s2{margin-top:12px;border-top:3px solid #C8321E}
.bars12 .row.s2 .fl{background:#C8321E}
.bars12 .row.s2 .v{color:#C8321E}
.bars12 .base12{position:absolute;top:30px;bottom:52px;border-left:3px dashed #1d1b17;pointer-events:none}
.bars12 .base12 span{position:absolute;top:-34px;left:-60px;width:120px;text-align:center;font:800 24px Pretendard;color:#1d1b17}
.big12{position:absolute;right:110px;top:112px;text-align:right;font:800 34px Pretendard;color:#3a362f}
.big12 b{font:900 76px/1 Pretendard;color:#C8321E}
.big12 span{display:block;font:800 26px Pretendard;color:#A82A17;margin-top:6px}
.src12{position:absolute;left:110px;bottom:24px;font:600 24px/1.5 Pretendard;color:#6b6457}
svg.g12{position:absolute;left:0;top:0;width:1920px;height:1080px}
svg.g12 .nd rect{fill:#fffdf7;stroke:#1d1b17;stroke-width:3}
svg.g12 .nd.ai rect{stroke:#E8732A;stroke-width:4}
svg.g12 .nd.hu rect{stroke:#2D5BD3;stroke-width:4}
svg.g12 .nd.se rect{fill:#1d1b17}
svg.g12 .nd.se text{fill:#fffdf7}
svg.g12 .nd.dc rect{fill:#f6efe0;stroke-dasharray:10 6}
svg.g12 text{font-family:Pretendard;font-weight:800;font-size:30px;fill:#1d1b17;text-anchor:middle;dominant-baseline:central}
svg.g12 text.sm{font-size:24px;font-weight:700;fill:#6b6457}
svg.g12 text.cd{font-size:24px;font-weight:700;fill:#6b6457}
svg.g12 text.chipt{font-size:24px;font-weight:800;fill:#fffdf7}
svg.g12 .nd.se text.cd{fill:#d8d0bf}
svg.g12 .pc rect{fill:#fffdf7;stroke:#b9b09d;stroke-width:2}
svg.g12 .pc text{font-size:24px;font-weight:800;fill:#1d1b17;dominant-baseline:central}
svg.g12 .pc.on rect{fill:#C8321E;stroke:#C8321E}
svg.g12 .pc.on text{fill:#fffdf7}
svg.g12 .pc.off{opacity:.45}
svg.g12 path.e{fill:none;stroke:#1d1b17;stroke-width:3;marker-end:url(#ah12)}
svg.g12 path.e.c{stroke-dasharray:12 8}
svg.g12 text.el{font-size:24px;font-weight:800;fill:#C8321E}
#sc12 [data-at]{opacity:0;transform:translateY(8px);transition:opacity 350ms cubic-bezier(.23,1,.32,1),transform 350ms cubic-bezier(.23,1,.32,1)}
#sc12 [data-at].in{opacity:1;transform:none}
svg.g12 .nd rect,svg.g12 path.e{transition:stroke 300ms cubic-bezier(.23,1,.32,1)}
svg.g12 .nd.hl rect{stroke:#C8321E;stroke-width:6}
svg.g12 .eg.hl path.e{stroke:#C8321E;stroke-width:5;marker-end:url(#ah12r)}
@media (prefers-reduced-motion:reduce){#sc12 [data-at]{transform:none}}
body.idle #ctrl,body.idle #chap{opacity:0!important;pointer-events:none}
/* 작은 화면(1366·1536)에서 글자가 24px 아래로 줄어 4.5:1이 필요해 회색·칩 색을 진하게 */
#stage .no,#stage .no1,#stage .lbl4{color:#6b6457}
#sc5 .draft{color:#736b5f}
body.idle{cursor:none}
.leg12{position:absolute;right:110px;top:150px;display:flex;gap:28px;font:700 26px Pretendard;color:#6b6457}
.leg12 i{display:inline-block;width:34px;height:22px;border:4px solid;vertical-align:-3px;margin-right:10px;background:#fffdf7}
#sc13 .steps{position:absolute;left:110px;top:250px;width:560px;list-style:none}
#sc13 .steps li{position:relative;padding:16px 20px 16px 28px;border-left:8px solid #d6cfbf;margin-bottom:10px;transition:border-color .4s,background .4s,color .4s}
#sc13 .steps li b{display:block;font:800 34px/1.3 Pretendard;color:#857e72}
#sc13 .steps li span{display:block;font:600 24px Pretendard;color:#6b6457;margin-top:2px}
#sc13 .steps li.done b{color:#4a453d}
#sc13 .steps li:not(.done):not(.now) .who{background:#6f685c}
#sc13 .steps li.now{opacity:1;border-left-color:#C8321E;background:#fffdf7;box-shadow:0 14px 30px rgba(60,40,10,.12)}
#sc13 .steps li.now b{color:#C8321E}
#sc13 .who{display:inline-block;font:800 20px Pretendard;color:#fff;padding:2px 10px;margin-right:8px;vertical-align:4px}
#sc13 .who.h{background:#2D5BD3}#sc13 .who.a{background:#B4521A}
#sc13 .vid{position:absolute;left:740px;top:250px;width:1070px;height:602px;background:#1d1b17;box-shadow:0 30px 60px rgba(60,40,10,.22);overflow:hidden}
#sc13 .vid video{width:100%;height:100%;object-fit:contain;display:block}
#sc13 .cnt{position:absolute;left:740px;top:880px;font:900 40px Pretendard;color:#C8321E}
#sc13 .cnt small{font:700 28px Pretendard;color:#6b6457;margin-left:6px}
"""
rep("</style></head>", CSS + RM_CSS + "</style></head>")


# ───────── 그래프 도우미(직선·직각 연결) ─────────
ORD = [0]


def attrs(hl):
    ORD[0] += 1
    return f' data-at="{(ORD[0]-1)*90}"' + (f' data-hl="{hl}"' if hl is not None else "")


def node(x, y, w, h, label, kind="", sub="", hl=None):
    t = f'<g class="nd {kind}"{attrs(hl)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{8 if kind!="se" else h//2}"/>'
    if "|" in sub:
        a, b = sub.split("|")
        t += f'<text x="{x+w/2}" y="{y+h/2-30}" font-size="30">{label}</text><text class="sm" x="{x+w/2}" y="{y+h/2+8}" font-size="24">{a}</text><text class="sm" x="{x+w/2}" y="{y+h/2+40}" font-size="24">{b}</text>'
    elif sub:
        t += f'<text x="{x+w/2}" y="{y+h/2-16}" font-size="30">{label}</text><text class="sm" x="{x+w/2}" y="{y+h/2+20}" font-size="24">{sub}</text>'
    else:
        t += f'<text x="{x+w/2}" y="{y+h/2}" font-size="30">{label}</text>'
    return t + "</g>"


def edge(d, cond=False, label="", lx=0, ly=0, hl=None):
    t = f'<g class="eg"{attrs(hl)}><path class="e{" c" if cond else ""}" d="{d}"/>'
    if label:
        t += f'<text class="el" x="{lx}" y="{ly}" font-size="24">{label}</text>'
    return t + "</g>"


DEFS = '<defs><marker id="ah12" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#1d1b17"/></marker><marker id="ah12r" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#C8321E"/></marker></defs>'

# 알파봇·베타봇 그래프 [화면 맞춤] 동희님 결정(15:53) "그림 자세히": 기준은 dev/server-wip 624762d의
# docs/10-wbs/graphs/alpha.mmd·beta.mmd(getGraphAsync().drawMermaid()). 노드·분기 이름은 코드 그대로(작게), 한국어 이름은 크게.
# 노드 스티커는 server/src/alpha.ts·beta.ts(624762d)에서 확인한 것만: Qwen 호출(ai.model), AutoRAG Agent 호출(ai.search,
# 작업본 색인 files.workScope / 승인본 색인 versions.scope), 지식 표 읽기(rowsFor·items_json)·쓰기(knowledge_items INSERT), 사람 차례(A 답).
# 명세 기준의 '빈칸 검사 루프'는 코드에 없어 그리지 않음. __end__로 가는 엣지는 아래 넓은 __end__ 한 칸으로 모임.
CHIPC = {"q": "#B4521A", "ag": "#B4521A", "kt": "#6b6457", "hu": "#2D5BD3"}


def chipw(t):
    return sum(24 if ord(ch) > 0x3000 else 14 for ch in t) + 24


def bnode(x, y, w, ko, code, chips=(), kind="", hl=None):
    h = 150
    t = f'<g class="nd {kind}"{attrs(hl)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
    t += f'<text x="{x+w/2}" y="{y+36}" font-size="30">{ko}</text><text class="cd" x="{x+w/2}" y="{y+72}" font-size="24">{code}</text>'
    tw = sum(chipw(c) for c, _ in chips) + 10 * (len(chips) - 1)
    cx = x + (w - tw) / 2
    for c, k in chips:
        cw = chipw(c)
        t += (f'<rect class="chip" x="{cx:.0f}" y="{y+96}" width="{cw}" height="38" rx="19" style="fill:{CHIPC[k]};stroke:none"/>'
              f'<text class="chipt" x="{cx+cw/2:.0f}" y="{y+115}" font-size="24">{c}</text>')
        cx += cw + 10
    return t + "</g>"


def pill(x, y, w, h, ko, code):
    return (f'<g class="nd se"{attrs(None)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h//2}"/>'
            f'<text x="{x+w/2}" y="{y+h/2-14}" font-size="30">{ko}</text><text class="cd" x="{x+w/2}" y="{y+h/2+20}" font-size="24">{code}</text></g>')


ORD[0] = 0
ga = DEFS
ga += pill(110, 280, 160, 150, "시작", "__start__")
ga += bnode(340, 280, 300, "지식 표 읽기", "read_knowledge", [("지식 표 읽기", "kt")])
ga += bnode(710, 280, 350, "후보 비교", "compare_candidates", [("지식 표", "kt")])
ga += bnode(1130, 280, 300, "초안 쓰기", "write_draft", [("Qwen", "q")], "ai")
ga += bnode(1130, 560, 300, "자료 검색", "search_materials", [("Agent · 작업본 색인", "ag")], "ai", hl=3000)
ga += bnode(1510, 560, 300, "보완 질문 만들기", "make_question", [("Qwen", "q"), ("지식 표 쓰기", "kt")], "ai", hl=5000)
ga += bnode(110, 560, 300, "답변 반영", "apply_reply", [("사람 차례 A", "hu")], "hu")
ga += pill(110, 820, 1700, 90, "끝", "__end__")
ga += edge("M270 355H340", True, "generate", 305, 255)
ga += edge("M640 355H710") + edge("M1060 355H1130")
ga += edge("M1280 430V560", True, "draft_ready", 1185, 495, hl=3000)
ga += edge("M1400 560V500H1660V560", True, "evidence_or_A_confirmation", 1530, 475, hl=5000)
ga += edge("M190 430V560", True, "a_reply", 255, 495)
ga += edge("M1130 400H1095V820", True, "failed", 1045, 700)
ga += edge("M1280 710V820", True, "none_or_failed", 1385, 765)
ga += edge("M1660 710V820") + edge("M260 710V820")

ORD[0] = 0
gb = DEFS
gb += pill(110, 280, 160, 150, "시작", "__start__")
gb += bnode(340, 280, 280, "업무 범위 확인", "classify_scope", [("Qwen", "q")], "ai")
gb += bnode(690, 280, 300, "승인본 검색", "search_approved", [("Agent · 승인본 색인", "ag")], "ai", hl=1200)
gb += bnode(1060, 280, 300, "승인본 지식 표", "read_knowledge", [("지식 표 읽기", "kt")])
gb += bnode(1430, 280, 280, "모름 판단", "decide_unknown", [], "", hl=3500)
gb += bnode(1430, 560, 280, "답 쓰기", "compose_answer", [("Qwen", "q")], "ai")
gb += bnode(110, 560, 300, "문의 초안 쓰기", "compose_inquiry", [("Qwen", "q")], "ai", hl=3500)
gb += pill(110, 820, 1700, 90, "끝", "__end__")
gb += edge("M270 355H340", True, "ask", 305, 255)
gb += edge("M620 355H690", True, "in_scope", 655, 255)
gb += edge("M990 355H1060", True, "retrieved", 1025, 255)
gb += edge("M1360 355H1430", True, "valid_scope", 1395, 255)
gb += edge("M1570 430V560", True, "answerable", 1650, 495)
gb += edge("M190 430V560", True, "inquiry_selected", 305, 495, hl=3500)
gb += edge("M480 430V820", True, "outside_or_failed", 615, 640)
gb += edge("M840 430V820", True, "failed", 885, 640)
gb += edge("M1210 430V820", True, "failed", 1255, 640)
gb += edge("M1710 355H1780V820", True, "unknown_or_failed", 1650, 765, hl=3500)
gb += edge("M1460 710V820") + edge("M260 710V820")

LEG = '<div class="leg12"><span><i style="border-color:#E8732A"></i>AI</span><span><i style="border-color:#2D5BD3"></i>사람</span><span><i style="border-color:#1d1b17;border-style:dashed"></i>조건 분기</span></div>'
LEG2 = '<div class="leg12"><span><i style="border-color:#1d1b17;border-style:dashed"></i>조건 분기</span><span><i style="background:#B4521A;border-color:#B4521A"></i>AI 호출</span><span><i style="background:#6b6457;border-color:#6b6457"></i>지식 표</span><span><i style="background:#2D5BD3;border-color:#2D5BD3"></i>사람</span></div>'  # [화면 맞춤] 그래프 장 범례

# 검색 실험 값은 exp-results.json에서만 읽음(aggregate.json은 exp_from_aggregate.py로 옮김). 비어 있으면 '—'와 빈 막대. 숫자를 여기서 만들지 않음.
# [화면 맞춤] 동희님 의견(15:47~15:50) 반영: 실험 칸을 모두 넣음(줄 고르기 없음), 칸 이름 뒤 괄호에 구성(components 글 그대로),
#   한 칸에 가로 막대 한 줄, 일반 RAG / AutoRAG Agent / Kiwi 세 묶음, 기준(G2) 자리에 세로선, 최고 칸 강조, 95% 구간은 가는 선.
#   기준보다 나쁜 칸도 그대로 둠. 오른쪽 위 큰 숫자 'N가지 검색 구성 × M문항'(N = 문항 집합을 다 끝낸 칸 수, M = 문항 수).
# 비교 규칙(덱 검토 B-2·H-1·H-2): 같은 문항 집합(select.question_set, 기본 all 300문항)의 값만 씀. 못 끝낸 칸은 n을 함께 씀.
#   기준 대비 차이는 주 비교 한 쌍(기준 대 최고 칸)만, 결과표의 짝(같은 문항 ID) 차이·95% 구간·McNemar p로 씀.
#   ② 줄(답변 qwen4-max)은 같은 칸(from_arm)·같은 문항의 1단계와만 비교.
import json
import math
import sys
EXP = json.loads(Path(os.environ.get("DECK_EXP") or ROOT / "exp-results.json").read_text(encoding="utf-8"))  # v1·v2 모두 이 파일 하나만 바꿈
S1, S2, US, SEL = EXP["stage1"], EXP["stage2"], EXP["usage"], EXP["select"]
SETN = SEL.get("question_set_n")


def wilson(c, n):
    p, z = c / n, 1.96
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p * 100, [(mid - half) * 100, (mid + half) * 100]


def stat(a):
    """그 칸의 (정답률 %, 95% 구간, n)."""
    if not a:
        return None, None, None
    n = a.get("n")
    if a.get("correct") is not None and n:
        p, ci = wilson(a["correct"], n)
        return p, ci, n
    if a.get("acc") is not None:
        return float(a["acc"]), a.get("ci"), n
    return None, None, n


def diff(pr):
    """같은 문항 짝 차이: (delta %p, 95% 구간, p)."""
    if not pr or pr.get("delta_pp") is None:
        return None
    n, ci = pr.get("n"), pr.get("ci95")
    if not ci and n and pr.get("up") is not None and pr.get("down") is not None:
        b, c = pr["up"], pr["down"]
        d = (b - c) / n
        se = math.sqrt(max(b + c - (b - c) ** 2 / n, 0)) / n
        ci = [(d - 1.96 * se) * 100, (d + 1.96 * se) * 100]
    return float(pr["delta_pp"]), ci, pr.get("p")


def dtext(dd, ref):
    d, ci, p = dd
    pt = None if p is None else ("p<0.001" if p < 0.001 else f"p={p:.3f}")
    return " · ".join(x for x in [f"{ref} {d:+.1f}%p", f"95% {ci[0]:.1f}–{ci[1]:.1f}" if ci else None, pt] if x)


ARMS = {a["arm"]: a for a in S1["arms"]}
BASE12 = ARMS.get(S1["baseline_arm"])
for a in S1["arms"]:
    a["_acc"], a["_ci"], a["_n"] = stat(a)
full = [a for a in S1["arms"] if a["_acc"] is not None and a.get("n") == a.get("target_n")]
BEST12 = max(full, key=lambda a: a["_acc"]) if full else None
NDONE = sum(1 for a in S1["arms"] if a.get("status") == "완료")
GRP = [("g", "일반 RAG"), ("r", "AutoRAG Agent"), ("k", "Kiwi 형태소 비교")]


def esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# [화면 맞춤] 동희님 17:26 '구성 요소 동그라미 표': 2차 실험이면 칸마다 쓴 구성 요소에 ●, 이유까지 맞힘 점수를 줄에 같이 둠
DOTCOL = [("BM25", 82), ("임베딩", 86), ("희소 KURE", 128), ("리랭커", 86), ("Kiwi", 70), ("Agent", 86), ("지식 표", 92), ("지식 그래프", 132)]
PARTCOL = {"bm25": ["BM25"], "bm25-kiwi": ["BM25", "Kiwi"], "bm25-kure": ["BM25", "희소 KURE"], "bm25-embedding": ["BM25", "임베딩"],
           "embedding": ["임베딩"], "kure": ["희소 KURE"], "rerank": ["리랭커"], "qwen3-rerank": ["리랭커"], "Agent": ["Agent"],
           "kg-table": ["지식 표"], "kg-graph": ["지식 그래프"]}
V2DOT = EXP.get("extra_fmt") == "v2" and all(a.get("parts") is not None for a in S1["arms"])


def cols_of(a):
    return {c for x in (a.get("parts") or []) for c in PARTCOL.get(x, [])}


USEDCOL = [(c, w) for c, w in DOTCOL if any(c in cols_of(a) for a in S1["arms"] if a.get("status") == "완료")] if V2DOT else []
RSW = 150


def dots(a):
    have = cols_of(a)
    cells = "".join(f'<i style="width:{w}px">{"●" if c in have else "·"}</i>' for c, w in USEDCOL)
    rs = f'{a["reason"]:.1f}%' if a.get("reason") is not None else "—"
    return f'<span class="dts">{cells}<i class="rs" style="width:{RSW}px">{rs}</i></span>'


def dot_head():
    cells = "".join(f'<i style="width:{w}px">{c}</i>' for c, w in USEDCOL)
    return f'<div class="dh"><span class="dts">{cells}<i class="rs" style="width:{RSW}px">이유까지 맞힘</i></span><span class="dv">값 맞힘</span></div>'


def label(a):
    comp = a.get("components") or ""
    name = "일반 RAG" if a["group"] == "g" or comp.startswith("일반 RAG") else "AutoRAG Agent"
    for pre in ("일반 RAG: ", "Agent: "):
        if comp.startswith(pre):
            comp = comp[len(pre):]
    nm = name if a["group"] == "k" else ""  # 일반 RAG·Agent 묶음은 묶음 제목이 이름을 말함
    if V2DOT:
        return f'<span class="cd">{esc(a["code"])}</span>' + (f' <span class="cp">({esc(comp)})</span>' if comp else "") + dots(a)
    return f'<span class="cd">{esc(a["code"])}</span>{nm}' + (f' <span class="cp">({esc(comp)})</span>' if comp else "")


def pos(v):
    return max(0.0, min(100.0, v))


def row_html(a, lab, acc, ci, n, tn, cls, at):
    w = 0 if acc is None else pos(acc)
    ci_html = f'<i class="ci" style="left:{pos(ci[0]):.2f}%;width:{pos(ci[1]) - pos(ci[0]):.2f}%"></i>' if (acc is not None and ci) else ""
    val = "—" if acc is None else f"{acc:.1f}%"
    if n is not None and tn and n != tn:
        val += f' <small>n={n}/{tn}</small>'
    return (f'<div class="row {cls}" data-at="{at}" data-w="{w:.1f}"><div class="nm">{lab}</div>'
            f'<div class="tr"><div class="fl"></div>{ci_html}</div><div class="v">{val}</div></div>')


bars, k = (dot_head() if V2DOT else ""), 0
for g, gname in GRP:
    rows = [a for a in S1["arms"] if a["group"] == g and a.get("status") == "완료"]  # [화면 맞춤] 300문항을 끝낸 칸만 줄로
    if not rows:
        continue
    bars += f'<div class="gh" data-at="{k * 70}" data-w="0">{gname}</div>'
    for a in rows:
        k += 1
        cls = a["group"] + (" best" if a is BEST12 else "") + (" base" if a is BASE12 else "")
        bars += row_html(a, label(a), a["_acc"], a["_ci"], a["_n"], a.get("target_n"), cls, k * 70)
basel = ""
if BASE12 is not None and BASE12["_acc"] is not None:
    basel = f'<div class="base12" style="left:calc(980px + 470px * {pos(BASE12["_acc"]) / 100:.4f})"><span>{esc(BASE12["code"])} 기준</span></div>'
# ② 줄: 같은 칸(from_arm)·같은 문항의 1단계와만 비교
src = ARMS.get(S2.get("from_arm") or "")
if src is not None and BEST12 is not None and src is not BEST12:
    print(f"경고: stage2.from_arm({src['arm']})이 1단계 최고 칸({BEST12['arm']})과 다름", file=sys.stderr)
s2acc, s2ci, s2n = stat(S2)
s2dd = diff(S2.get("paired"))
s2lab = (label(src) if src else '<span class="cd"></span>AutoRAG Agent') + f' <b>· 답변 {esc(S2["answer_model"])}</b>'
if s2dd and s2acc is not None:
    s2lab += f'<span class="cmp">{dtext(s2dd, "같은 검색 대비")}</span>'
    if s2dd[0] <= 0:  # [화면 맞춤] 2단계 결론(추천안, 동희님 판단 오면 이 문장만 바꿈)
        s2lab += '<span class="cmp">같은 검색에 답변 모델만 키워도 나아지지 않음</span>'
# [화면 맞춤] 동희님 결정(16:20) "답변 모델을 키우는 거는 그냥 발표하지 말고": 2단계 줄을 장표에 넣지 않음(결과는 exp-results.json·실험 보고서에 남김)
SHOW_S2 = False
if SHOW_S2:
    bars += row_html(None, s2lab, s2acc, s2ci, s2n, S2.get("target_n"), "s2", k * 70 + 900)
big12 = f'<b>{NDONE}</b>가지 검색 구성 × <b>{SETN}</b>문항' if NDONE and SETN else ""
NSHOW = sum(1 for a in S1["arms"] if a.get("status") == "완료")
cmp12 = ""
if BEST12 is not None and BEST12 is not BASE12 and diff(BEST12.get("paired")):
    cmp12 = f'{esc(BASE12["code"]) if BASE12 else "기준"} 대비 최고 {esc(BEST12["code"])}: ' + dtext(diff(BEST12["paired"]), "").strip()
if BEST12 is not None and EXP.get("extra_fmt") == "v2":  # 2차 실험: 값 맞힘 · 이유까지 · 근거 문서 다/하나라도
    ex = [("값 맞힘", BEST12.get("_acc")), ("이유까지 맞힘", BEST12.get("reason")), ("근거 문서 다 찾음", BEST12.get("hit_all")), ("하나라도", BEST12.get("hit_any"))]
    cmp12 += f'<br>{esc(BEST12["code"])}: ' + " · ".join(f"{k} {v:.1f}%" for k, v in ex if v is not None)
elif BEST12 is not None and BEST12.get("partial_incl") is not None:
    cmp12 += (f'<br>{esc(BEST12["code"])}: 정답 {BEST12["_acc"]:.1f}% · 부분 정답 포함 {BEST12["partial_incl"]:.1f}%'
              + (f' · 근거 문서 찾음 {BEST12["hit_any"]:.1f}%' if BEST12.get("hit_any") is not None else ""))
lead12 = f"{EXP['dataset']} · 같은 질문 · 답변 {S1['answer_model']} · 채점 {S1['judge_model']}"
UNDONE = [a["code"] for a in S1["arms"] if a.get("status") != "완료"]
undone12 = f"미완 {len(UNDONE)}칸({' · '.join(map(esc, UNDONE))})" if UNDONE else None  # [화면 맞춤] 못 끝낸 칸은 줄에서 빼고 근거 줄에
MDEF = EXP.get("metric_def") or f"정답률: 채점 모델 {S1['judge_model']}이 완전히 맞다고 판정한 비율"  # [화면 맞춤] 정합성 검토 16:24 ④
foot1 = " · ".join(x for x in [lead12, MDEF if EXP.get("metric") else None, undone12, f"출처 {EXP['source']}" if EXP.get("source") else None] if x)
use = [f"호출 {US['calls']:,}회" if US.get("calls") is not None else None,
       f"토큰 {US['tokens']:,}" if US.get("tokens") is not None else None,
       f"추정 비용 US${US['cost_usd']:,.2f}({US['price_basis']})" if US.get("cost_usd") is not None else None]
foot2 = " · ".join(x for x in use if x)
if foot2:
    foot2 += f" · {US['source']}"
# [화면 맞춤] 16:29 지시: 비용은 콘솔 기준만 씀(report.py 추정 비용·사용량은 장표에 쓰지 않음)
if US.get("console_note"):
    foot2 = US["console_note"]
foot = "<br>".join(x for x in [foot1, foot2] if x)

# 검색 설계 그림 [화면 맞춤] 동희님 의견(15:51): 공통 뼈대 자료 → 형식별 파서 → 개인정보 가리기 → 청킹 → 색인 → AutoRAG Agent → 근거 판단 → Qwen 답.
# 색인·Agent 칸의 부품 칩은 실험에서 바꿔 본 것. 칩마다 그 부품을 쓴 실험 칸 코드를 aggregate.json components에서 찾아 붙임.
# 1단계 최고 칸(exp-results.json 값 기준)의 components에 있는 부품만 강조하고 나머지는 흐리게. 값이 없으면 모두 보통.
# 단계 숫자는 data-stats.json에서만 읽음(없으면 비움). 키: files, total_mb, parsed, masked, chunks, chunk_note, index_mb.
# [화면 맞춤] data-stats.json(R0 담당 실측, 6915462)의 최상위 키를 그대로 읽음. 지식 표 행 수만 knowledge_table에서 읽음.
DS = json.loads((ROOT / "data-stats.json").read_text(encoding="utf-8")) if (ROOT / "data-stats.json").exists() else {}


def dget(path):
    v = DS
    for k in path.split("."):
        v = v.get(k) if isinstance(v, dict) else None
    return v


STATS = {k: DS.get(k) for k in ("files", "total_mb", "parsed", "masked", "chunks", "chunk_note", "index_mb") if DS.get(k) is not None}
if dget("knowledge_table.experiment_used.rows_n") is not None:
    STATS["kt_rows"] = dget("knowledge_table.experiment_used.rows_n")  # R3·R5가 쓴 지식 표 행 수
WHEN = DS.get("measured_at_kst") or ""
SRC_STATS = (f"규모: data-stats.json({int(WHEN[5:7])}/{int(WHEN[8:10])} {WHEN[11:16]} 측정) · 색인 크기는 BM25 + 희소 KURE 저장소"
             if len(WHEN) >= 16 else "")


def sv(key, fmt):
    v = STATS.get(key)
    return fmt.format(v) if v is not None else ""


PARTS = [("BM25", "BM25", "ix"), ("희소 KURE", "희소 KURE", "ix"), ("밀집 임베딩", "text-embedding-v4", "ix"),
         ("Kiwi 형태소", "Kiwi", "ix"), ("원문 미러", "원문 미러", "ix"),
         ("리랭커 qwen3-rerank", "qwen3-rerank", "ag"), ("지식 그래프 RRF · Agent 밖", "지식 그래프|RRF", "ag")]
# [화면 맞춤] 정합성 검토 16:24 ③: 빨강은 제품 검색 구성(R0 = BM25 + 희소 KURE). 실험 최고 칸(R3)과 구분
PROD = next((a for a in S1["arms"] if a["code"] == "R0"), None)
BESTC = (PROD or {}).get("components") or "Agent: BM25 + 희소 KURE"  # 제품 검색 구성은 실험 판과 상관없이 같음
SRC_PROD = "빨강: 제품 검색(BM25 + 희소 KURE-Sparse-nano) · 칸 코드: 그 부품을 쓴 실험 칸<br>" if BESTC else ""


def part_chip(x, y, w, label, key):
    has = lambda c: all(t in c for t in key.split("|"))  # '|'로 나눈 말이 모두 있으면 그 부품을 쓴 칸
    codes = [a["code"] for a in S1["arms"] if a.get("status") == "완료" and has(a.get("components") or "")]
    on = "on" if (BESTC and has(BESTC)) else ("off" if BESTC else "")
    t = f'<g class="pc {on}"{attrs(None)}><rect x="{x}" y="{y}" width="{w}" height="44" rx="8"/>'
    t += f'<text x="{x+14}" y="{y+22}" font-size="24" text-anchor="start" style="text-anchor:start">{label}</text>'
    codes = list(dict.fromkeys(codes))
    if codes:
        ct = " ".join(codes) if len(codes) <= 3 else f"{len(codes)}칸"
        t += f'<text class="cd" x="{x+w-14}" y="{y+22}" font-size="24" text-anchor="end" style="text-anchor:end">{ct}</text>'
    return t + "</g>"


def cbox(x, y, w, h, title, sub="", kind="", hl=None):
    t = f'<g class="nd {kind}"{attrs(hl)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/><text x="{x+w/2}" y="{y+40}" font-size="30">{title}</text>'
    if sub:
        t += f'<text class="sm" x="{x+w/2}" y="{y+76}" font-size="24">{sub}</text>'
    return t + "</g>"


ORD[0] = 0
g_rag = DEFS
row1 = [("자료", "hu", sv("files", "{:,}개") + (" · " + sv("total_mb", "{:,} MB") if STATS.get("total_mb") is not None else "")),
        ("형식별 파서", "", sv("parsed", "{:,}개 읽음") if STATS.get("parsed") is not None else "xlsx · docx · pdf · eml"),
        ("개인정보 가리기", "", "정규식" + (" · " + sv("masked", "{:,}개") if STATS.get("masked") is not None else "")),
        ("청킹", "", " · ".join(x for x in [sv("chunks", "{:,}청크"), STATS.get("chunk_note") or ""] if x))]
x = 110
for k, (lb, kd, sb) in enumerate(row1):
    g_rag += node(x, 270, 380, 130, lb, kd, sb)
    if k < 3:
        g_rag += edge(f"M{x+380} 335H{x+440}")
    x += 440
g_rag += edge("M1650 400V450H300V500")
# 색인(부품 칩) → AutoRAG Agent(부품 칩) → 근거 판단 → Qwen 답
g_rag += cbox(110, 500, 520, 390, "색인", sv("index_mb", "{:,} MB"))
for k, (lb, key, grp) in enumerate([p for p in PARTS if p[2] == "ix"]):
    g_rag += part_chip(140, 600 + k * 54, 460, lb, key)
g_rag += edge("M630 695H700")
g_rag += cbox(700, 500, 520, 390, "AutoRAG Agent", "검색 · 근거 병합", "ai", hl=600)
for k, (lb, key, grp) in enumerate([p for p in PARTS if p[2] == "ag"]):
    g_rag += part_chip(730, 600 + k * 54, 460, lb, key)
if STATS.get("kt_rows") is not None:  # [화면 맞춤] 지식 그래프 입력 지식 표 행 수(data-stats.json)
    g_rag += f'<text class="sm" x="744" y="740" font-size="24" text-anchor="start" style="text-anchor:start">지식 표 {STATS["kt_rows"]:,}행</text>'
g_rag += edge("M1220 695H1290")
g_rag += node(1290, 630, 230, 130, "근거 판단", "dc")
g_rag += edge("M1520 695H1580")
g_rag += node(1580, 610, 230, 170, "Qwen 답", "ai", "근거 · 승인본 버전", hl=2600)

SC12 = f"""
 <div class="scene off" id="sc12"><div class="grain" style="position:absolute;inset:0;opacity:.18;pointer-events:none"></div>
  <div class="lbl4"><b>다섯 번째 장</b> · 오늘 만든 것</div>
  <div class="pn" id="p120"><h2>검색 실험</h2><div class="big12">{big12}<span>{cmp12}</span></div><div class="bars12{' many' if NSHOW > 14 else ''}">{bars}{basel}</div><div class="src12">{foot}</div></div>
  <div class="pn" id="p121"><h2>검색 설계</h2><svg class="g12" viewBox="0 0 1920 1080" text-anchor="middle">{g_rag}</svg>{LEG}<div class="src12">{SRC_PROD}{SRC_STATS}</div></div>
  <div class="pn" id="p122"><h2>알파봇 · LangGraph</h2><svg class="g12" viewBox="0 0 1920 1080" text-anchor="middle">{ga}</svg>{LEG2}</div>
  <div class="pn" id="p123"><h2>베타봇 · LangGraph</h2><svg class="g12" viewBox="0 0 1920 1080" text-anchor="middle">{gb}</svg>{LEG2}</div>
 </div>"""

STEPS = [("자료 올리기", "h", "떠나는 사람", "개인정보 가리기 · 원본 삭제"),
         ("알파봇 초안", "a", "Qwen", "값 추출·검증, 빠진 것만 질문"),  # [화면 맞춤] 정합성 검토 16:24 ①
         ("승인", "h", "팀장", "승인본만 후임자에게"),
         ("질문과 답", "a", "AutoRAG Agent · Qwen", "근거와 함께 답"),
         ("모름 → 문의 → 새 버전", "h", "팀장", "답이 인수인계서 v2로"),
         ("패키지", "h", "후임자", "Claude Code에 바로")]
lis = "".join(f'<li id="d13{k}"><b>{t}</b><span><em class="who {c}">{w}</em>{d}</span></li>' for k, (t, c, w, d) in enumerate(STEPS))
SC13 = f"""
 <div class="scene off" id="sc13"><div class="grain" style="position:absolute;inset:0;opacity:.18;pointer-events:none"></div>
  <div class="lbl4"><b>여섯 번째 장</b> · 시연</div>
  <h2 style="top:130px">떠나는 사람에서 팀장을 거쳐 후임자까지</h2>
  <ol class="steps">{lis}</ol>
  <div class="vid"><video id="v13" src="media/demo.mp4" muted playsinline preload="auto"></video></div>
  <div class="cnt" id="cnt13">1<small>/ 6</small></div>
 </div>"""
NOTES = ('<aside class="notes" hidden>'  # [화면 맞춤] 16:41 정리: 옛 '무음 대기' 문장 뺌
         '<p>다섯 번째 장 검색 실험: 값은 exp-results.json에서 읽는다. 1차 실험 기준(v1)은 exp_from_aggregate.py, 2차 실험 기준(v2)은 exp_from_v2.py로 만든다. 300문항을 끝낸 칸만 줄로 두고, 못 끝낸 칸은 근거 줄에 적는다.</p>'
         '<p>다섯 번째 장 알파봇·베타봇 그림: 백엔드 S12가 내보낸 LangGraph 그래프(alpha.mmd, beta.mmd)의 노드·엣지 그대로다. 검색 설계 그림의 빨강은 제품 검색(BM25 + 희소 KURE)이다.</p>'
         '<p>여섯 번째 장 시연: 오른쪽 칸은 실제 화면 녹화(media/demo.mp4)이고, 컷 길이 7/9/5/9/12/6초에 맞춰 단계와 함께 넘어간다.</p>'
         '<p>새 대사 T1~T8: 고동희 목소리(ElevenLabs) 음성 audio/T1.mp3~T8.mp3를 재생한다. 단계 길이는 음성 길이 + 넘김 간격이다.</p>'
         '</aside>')
rep('</div></div></div>\n </div>\n</div>\n<div id="gate">', '</div></div></div>\n </div>' + SC12 + SC13 + NOTES + '\n</div>\n<div id="gate">')

# [화면 맞춤] 새 대사 T1~T8 음성(고동희 복제 음성, ElevenLabs eleven_multilingual_v2, 16:20 승인)을 deck/audio/T*.mp3에서 읽어 넣음
import base64
_T = {f"audio/T{k}.mp3": base64.b64encode((ROOT / "deck" / "audio" / f"T{k}.mp3").read_bytes()).decode() for k in range(1, 9)}
rep('const AUDB64={', 'const AUDB64={' + "".join(f'"{k}": "{v}", ' for k, v in _T.items()))

# ───────── 재생 목록(3분) ─────────
JS = r"""
<script>
/* SEQ: s=장면, st=단계, a=원본 음성, t=새 음성 자리(무음, ms), min=최소 길이(ms), ch=장 시작 */
const SEQ=[
 {ch:1,s:1,st:0,a:'s1-0'},{s:1,st:3,a:'s1-3'},
 {ch:2,s:2,st:1,a:'s2-1'},{s:2,st:2,a:'s2-2'},{s:2,st:3,a:'s2-3'},{s:2,st:4,a:'s2-4'},{s:2,st:5,a:'T1'},
 {ch:3,s:3,st:4,a:'s3-4'},
 {ch:4,s:5,st:0,a:'s1-5'},{s:5,st:1,a:'s5-1'},{s:5,st:2,a:'s5-2'},{s:5,st:3,a:'s5-3'},
 {ch:5,s:12,st:0,a:'T2'},{s:12,st:1,a:'T3'},{s:6,st:6,t:4000,n:'W'},{s:12,st:2,a:'T4'},{s:12,st:3,a:'T5'},
 {ch:6,s:13,st:0,a:'s6-1',min:7000},{s:13,st:1,a:'s6-2',min:5400},{s:13,st:1,a:'T6',min:3600},{s:13,st:2,a:'s6-3',min:5000},
 {s:13,st:3,a:'T7',min:9000},{s:13,st:4,a:'s7-3',min:12000},{s:13,st:5,a:'T8',min:6000},
 {ch:7,s:11,st:0,a:'s11-0'}
];
const CH2=['문제 제기','원인','시장','해결 방법','오늘 만든 것','시연','마무리'];
let POS=0,TM2=null,T0=0,REM=0,LASTK='';
function vis(n){document.querySelectorAll('#stage > .scene').forEach(el=>el.classList.toggle('off',el.id!=='sc'+n));if(n!==13){try{v13.pause()}catch(err){}}scene=n}
/* [화면 맞춤] 흐름 ①~⑩: 1.2초에 ④ 알파봇·⑧ 베타봇 강조, 3초에 ④ 쪽으로 확대하며 알파봇 그림으로 넘어감 */
let T6=[];function flow6(){T6.forEach(clearTimeout);T6=[];sc6.classList.remove('hl48','zoom6');T6.push(setTimeout(()=>sc6.classList.add('hl48'),1200));T6.push(setTimeout(()=>sc6.classList.add('zoom6'),3000))}
let T12=[];
function render12(h){T12.forEach(clearTimeout);T12=[];
 for(let j=0;j<4;j++){const P=$('p12'+j),on=j===h;P.classList.toggle('on',on);
  P.querySelectorAll('[data-at]').forEach(el=>{el.classList.toggle('in',!on);const f=el.querySelector('.fl');if(f)f.style.width=on?'0%':el.dataset.w+'%';if(on)T12.push(setTimeout(()=>{el.classList.add('in');if(f)T12.push(setTimeout(()=>f.style.width=el.dataset.w+'%',200))},+el.dataset.at))});
  P.querySelectorAll('[data-hl]').forEach(el=>{el.classList.remove('hl');if(on)T12.push(setTimeout(()=>el.classList.add('hl'),+el.dataset.hl))});}}
/* 6장 영상 컷 맞춤(덱 검토 H-5): 컷 길이 7/9/5/9/12/6초(cut-plan 6장), 영상은 deck/media/demo.mp4. 단계가 바뀌면 그 컷 시작으로 옮겨 재생하고 컷 끝에서 멈춤. 파일이 없으면 검은 칸 그대로 */
const CUT13=[7,9,5,9,12,6],CUE13=CUT13.map((x,k)=>CUT13.slice(0,k).reduce((a,b)=>a+b,0));let H13=-1;const v13=$('v13');
function vid13(){return v13&&v13.readyState>=1&&!v13.error}
function cue13(){if(!vid13()||H13<0)return;try{v13.currentTime=CUE13[H13]}catch(err){}if(!paused)v13.play().catch(()=>{});else v13.pause()}
v13.addEventListener('loadedmetadata',()=>{if(scene===13)cue13()});
v13.addEventListener('timeupdate',()=>{if(H13>=0&&v13.currentTime>=CUE13[H13]+CUT13[H13]-0.05)v13.pause()});
function render13(h){H13=h;cue13();for(let j=0;j<6;j++){const li=$('d13'+j);li.classList.toggle('now',j===h);li.classList.toggle('done',j<h)}$('cnt13').innerHTML=(h+1)+'<small>/ 6</small>'}
function draw(it){const key=it.s+':'+it.st;if(key===LASTK)return;LASTK=key;if(it.s!==scene)vis(it.s);
 if(it.s===1){i=it.st;sc1.innerHTML=`<div class="no1"><b>첫 번째 장</b> · 문제 제기</div><div class="shot">${shotsA[i]()}</div>`}
 else if(it.s===2){b=it.st;render2()}else if(it.s===3){c=it.st;render3()}else if(it.s===5){e=it.st;render5()}
 else if(it.s===11){k11=it.st;render11()}else if(it.s===12){render12(it.st)}else if(it.s===13){render13(it.st)}else if(it.s===6){f=it.st;render6();flow6()}
 markChap()}
function prog(){pg.style.transition='none';pg.style.opacity=.6;pg.style.width=(POS/(SEQ.length-1)*100)+'%'}
let RAUTO=true,HELD=false;try{RAUTO=sessionStorage.getItem('deck-auto')!=='click'}catch(err){}
function wait(ms){clearTimeout(TM2);TM2=null;REM=ms;T0=Date.now();if(paused)return;if(!RAUTO){HELD=true;return}TM2=setTimeout(()=>{TM2=null;if(POS<SEQ.length-1)play(POS+1)},ms)}
function markAuto(){document.body.dataset.reveal=RAUTO?'auto':'click';try{$('ctrl').setAttribute('aria-label',RAUTO?'자동 넘김':'수동 넘김')}catch(err){}}
function toggleAuto(){RAUTO=!RAUTO;try{sessionStorage.setItem('deck-auto',RAUTO?'auto':'click')}catch(err){}markAuto();
 if(!RAUTO){if(TM2){clearTimeout(TM2);TM2=null;HELD=true}}else if(HELD){HELD=false;wait(350)}}
let IDLE=0;function poke(){document.body.classList.remove('idle');clearTimeout(IDLE);IDLE=setTimeout(()=>document.body.classList.add('idle'),2500)}
['mousemove','pointerdown','touchstart'].forEach(ev=>document.addEventListener(ev,poke,{passive:true}));poke();
document.addEventListener('keydown',e=>{if(e.key==='m'||e.key==='M'){e.preventDefault();toggleAuto()}});markAuto();
function play(k){clearTimeout(TM2);TM2=null;HELD=false;clearTimeout(tm);clearTimeout(tm2);POS=k;const it=SEQ[k];draw(it);prog();const st0=Date.now();
 if(it.a){const pid=++PID;au.onended=()=>{if(pid!==PID||paused)return;wait(Math.max(350,(it.min||0)-(Date.now()-st0)))};
  au.src=A('audio/'+it.a+'.mp3');au.currentTime=0;if(paused)return;au.play().catch(err=>{if(pid!==PID||err.name==='AbortError')return;blocked()})}
 else{++PID;au.onended=null;au.pause();wait(it.t)}}
function next(){if(POS<SEQ.length-1)play(POS+1)}
function prev(){if(POS>0){LASTK='';play(POS-1)}}
function goScene(ch){const k=SEQ.findIndex(x=>x.ch===ch);if(k>=0){LASTK='';play(k)}}
function setScene(){goScene(1)}
function show(){}
function hash(){}
function autoNext(){}
function chapNow(){let ch=1;for(let k=0;k<=POS;k++)if(SEQ[k].ch)ch=SEQ[k].ch;return ch}
function markChap(){const cn=chapNow();[...chap.children].forEach((x,k)=>x.classList.toggle('cur',k+1===cn))}
function unblock(){BLK=false;$('gate').classList.remove('on');paused=false;try{ppIcon()}catch(err){}LASTK='';play(POS)}
function togglePause(){if(BLK){unblock();return}paused=!paused;try{ppIcon()}catch(err){}
 if(paused){au.pause();try{v13.pause()}catch(err){}clearTimeout(TM2);REM=Math.max(0,REM-(Date.now()-T0))}
 else{const it=SEQ[POS];if(scene===13&&vid13()&&v13.currentTime<CUE13[H13]+CUT13[H13]-0.05)v13.play().catch(()=>{});if(it.a&&au.src&&!au.ended){au.play().catch(()=>{})}else{wait(REM)}}}
chap.innerHTML='';CH2.forEach((t,k)=>{const bt=document.createElement('button');bt.textContent=(k+1)+' '+t;bt.onclick=ev=>{ev.stopPropagation();goScene(k+1)};chap.appendChild(bt)});
['cPs','cNs'].forEach(id=>{const o=$(id),n=o.cloneNode(true);o.replaceWith(n);n.addEventListener('click',ev=>{ev.stopPropagation();const c0=chapNow();goScene(id==='cPs'?Math.max(1,c0-1):Math.min(7,c0+1))})});
(function(){const m=(location.hash||'').match(/^#p(\d+)$/);if(m){paused=true;try{ppIcon()}catch(err){}const k=Math.min(SEQ.length-1,+m[1]);POS=k;LASTK='';vis(SEQ[k].s);draw(SEQ[k]);prog()}else{play(0)}})();
</script>"""
rep("</script></body></html>", "</script>" + JS + "</body></html>")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(s, encoding="utf-8")
print(OUT, len(s))
