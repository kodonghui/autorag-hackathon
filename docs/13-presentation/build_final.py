"""멘토링 덱(12/9)에서 3분 영상용 덱을 만든다.
실행: python3 -I docs/13-presentation/build_final.py  (저장소 루트에서)
결과: docs/13-presentation/deck/index.html
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source" / "mentoring-deck-2026-12-09.html"
OUT = ROOT / "deck" / "index.html"

s = SRC.read_text(encoding="utf-8")


def rep(a, b, count=1):
    global s
    n = s.count(a)
    assert n >= 1, f"not found: {a[:60]}"
    s = s.replace(a, b, count)


# 장 번호(새 순서)
rep('<b>다섯 번째 장</b> · 해결 방법', '<b>네 번째 장</b> · 해결 방법')
rep('<b>열한 번째 장</b> · 마무리', '<b>일곱 번째 장</b> · 마무리')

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
.bars12{position:absolute;left:110px;top:300px;width:1700px}
.bars12 .row{display:grid;grid-template-columns:460px 1fr 280px;align-items:center;height:80px;border-bottom:1px solid #d6cfbf}
.bars12 .row.gap{border-top:3px solid #b9b09d}
.bars12 .nm{font:800 30px/1.15 Pretendard;word-break:keep-all}
.bars12 .nm small{display:block;font:600 22px Pretendard;color:#6b6457;margin-top:2px}
.bars12 .tr{height:36px;background:rgba(255,253,247,.7);border:2px dashed #cfc6b4;position:relative}
.bars12 .fl{position:absolute;left:0;top:0;bottom:0;width:0;background:#E8732A;transition:width 1.2s cubic-bezier(.23,1,.32,1)}
.bars12 .v{font:900 40px/1.05 Pretendard;text-align:right;color:#6b6457}
.bars12 .v small{display:block;font:700 20px Pretendard;color:#6b6457;margin-top:2px}
.bars12 .row.best .nm,.bars12 .row.best .v{color:#1d1b17}
.bars12 .row.s2{margin-top:18px;border-top:3px solid #C8321E}
.bars12 .row.s2 .fl{background:#C8321E}
.bars12 .row.s2 .v{color:#C8321E}
.bars12 .row.g .fl{background:#8a8170}
.src12{position:absolute;left:110px;top:832px;font:600 24px/1.6 Pretendard;color:#6b6457}
svg.g12{position:absolute;left:0;top:0;width:1920px;height:1080px}
svg.g12 .nd rect{fill:#fffdf7;stroke:#1d1b17;stroke-width:3}
svg.g12 .nd.ai rect{stroke:#E8732A;stroke-width:4}
svg.g12 .nd.hu rect{stroke:#2D5BD3;stroke-width:4}
svg.g12 .nd.se rect{fill:#1d1b17}
svg.g12 .nd.se text{fill:#fffdf7}
svg.g12 .nd.dc rect{fill:#f6efe0;stroke-dasharray:10 6}
svg.g12 text{font-family:Pretendard;font-weight:800;font-size:30px;fill:#1d1b17;text-anchor:middle;dominant-baseline:central}
svg.g12 text.sm{font-size:24px;font-weight:700;fill:#6b6457}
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
        t += f'<text x="{x+w/2}" y="{y+h/2-30}">{label}</text><text class="sm" x="{x+w/2}" y="{y+h/2+8}">{a}</text><text class="sm" x="{x+w/2}" y="{y+h/2+40}">{b}</text>'
    elif sub:
        t += f'<text x="{x+w/2}" y="{y+h/2-16}">{label}</text><text class="sm" x="{x+w/2}" y="{y+h/2+20}">{sub}</text>'
    else:
        t += f'<text x="{x+w/2}" y="{y+h/2}">{label}</text>'
    return t + "</g>"


def edge(d, cond=False, label="", lx=0, ly=0, hl=None):
    t = f'<g class="eg"{attrs(hl)}><path class="e{" c" if cond else ""}" d="{d}"/>'
    if label:
        t += f'<text class="el" x="{lx}" y="{ly}">{label}</text>'
    return t + "</g>"


DEFS = '<defs><marker id="ah12" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#1d1b17"/></marker><marker id="ah12r" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#C8321E"/></marker></defs>'

# 검색 설계(왼쪽 → 오른쪽 한 줄)
pipe = [("자료", "", "xlsx · docx · pdf · eml"), ("개인정보 가리기", "", "정규식"), ("색인", "ai", "AutoRAG Agent"),
        ("근거 검색", "ai", "AutoRAG Agent|승인본만"), ("답 쓰기", "ai", "Qwen · 근거만 보고")]
ORD[0] = 0
g_rag = DEFS
x = 110
for k, (lb, kd, sb) in enumerate(pipe):
    g_rag += node(x, 470, 300, 150, lb, kd, sb, {3: 600, 4: 2600}.get(k))
    if k < len(pipe) - 1:
        g_rag += edge(f"M{x+300} 545H{x+350}")
    x += 350
g_rag += node(1160, 720, 300, 110, "후임자 질문", "hu")
g_rag += edge("M1310 720V620", hl=600)
g_rag += node(1510, 720, 300, 110, "답 + 근거", "hu")
g_rag += edge("M1660 620V720", hl=2600)

# 알파봇 그래프
ORD[0] = 0
ga = DEFS
ga += node(110, 330, 160, 90, "시작", "se")
ga += node(330, 320, 300, 110, "값·날짜·출처 추출", "ai", "Qwen")
ga += node(690, 320, 260, 110, "지식 표", "", "최신 후보")
ga += node(1010, 320, 260, 110, "초안 쓰기", "ai", "Qwen")
ga += node(1330, 320, 260, 110, "빈칸 검사", "dc", hl=3000)
ga += node(1650, 330, 160, 90, "끝", "se")
ga += edge("M270 375H330") + edge("M630 375H690") + edge("M950 375H1010") + edge("M1270 375H1330")
ga += edge("M1590 375H1650", True, "빈칸 없음", 1620, 292)
ga += node(1330, 560, 260, 110, "근거 찾기", "ai", "자료 다시 검색", hl=3000)
ga += edge("M1460 430V560", True, "빈칸 있음", 1560, 500, hl=3000)
ga += node(1330, 790, 260, 110, "보완 질문", "hu", "떠나는 사람에게", hl=5000)
ga += edge("M1460 670V790", True, "근거 없음", 1560, 735, hl=5000)
ga += node(1010, 560, 260, 110, "빈칸 채움", "", "출처 붙임")
ga += edge("M1330 615H1270", True, "근거 있음", 1300, 532)
ga += edge("M1140 560V430")
ga += edge("M1590 845H1730V420", False)

# 베타봇 그래프
ORD[0] = 0
gb = DEFS
gb += node(110, 330, 160, 90, "질문", "hu")
gb += node(330, 320, 260, 110, "범위 검사", "dc")
gb += node(650, 305, 320, 140, "근거 검색", "ai", "AutoRAG Agent|승인본만", hl=1200)
gb += node(1030, 320, 260, 110, "근거 판단", "dc")
gb += node(1350, 320, 320, 110, "답 + 근거", "ai", "Qwen")
gb += edge("M270 375H330") + edge("M590 375H650", True, "업무 안", 620, 292) + edge("M970 375H1030")
gb += edge("M1290 375H1350", True, "있음", 1320, 292)
gb += node(330, 560, 260, 110, "범위 밖 안내", "")
gb += edge("M460 430V560", True, "업무 밖", 540, 500)
gb += node(1030, 560, 260, 110, "모름", "", hl=3500)
gb += edge("M1160 430V560", True, "없음", 1210, 500, hl=3500)
gb += node(1030, 790, 260, 110, "팀장에게 문의", "hu", "문의 초안: Qwen", hl=3500)
gb += edge("M1160 670V790", hl=3500)
gb += node(650, 560, 320, 110, "실패 · 다시 시도", "")
gb += edge("M810 445V560", True, "호출 실패", 900, 500)

LEG = '<div class="leg12"><span><i style="border-color:#E8732A"></i>AI</span><span><i style="border-color:#2D5BD3"></i>사람</span><span><i style="border-color:#1d1b17;border-style:dashed"></i>조건 분기</span></div>'

# 검색 실험 값은 exp-results.json에서만 읽음. 비어 있으면 '—'와 빈 막대. 숫자를 여기서 만들지 않음.
# 두 단계(15:16 결정): ① 같은 모델(답변·채점 모델 고정)로 칸 비교 → ② 최고 조합 하나만 답변 모델을 바꿔 '여기까지'.
# 줄 고르기 규칙(결과표가 오면 자동으로 적용):
#   - 기준: stage1.baseline_arm(기본 G1). 값이 없으면 일반 RAG 중 정답률이 가장 높은 칸.
#   - 비교 대상(pool): 문항 수가 select.prefer_n 이상인 칸이 있으면 그 칸들만(F100 우선, DESIGN.md 9절). 기준은 n과 관계없이 넣음.
#   - 고르는 순서: 기준 → 일반 RAG 최고(기준과 다르면) → R0(Agent 기본) → 전체 최고 → 나머지는 정답률 높은 순(Kiwi 대조 칸 -K·-X는 최고일 때만).
#   - 최대 select.max_rows 줄. 표시 순서는 일반 RAG 먼저, 그 안에서 정답률 낮은 순 → 마지막 줄이 최고.
#   - 줄마다 정답률, 95% 구간(correct·n이 있으면 Wilson 구간을 계산, 없으면 결과표의 ci), 기준 대비 차이(%p). n이 다른 줄은 n을 함께 씀.
#   - ② 줄은 맨 아래에 따로(빨강), 기준 대비 차이도 같이.
import json
import math
EXP = json.loads((ROOT / "exp-results.json").read_text(encoding="utf-8"))
S1, S2, US, SEL = EXP["stage1"], EXP["stage2"], EXP["usage"], EXP["select"]


def stat(a):
    c, n = a.get("correct"), a.get("n")
    if c is not None and n:
        p = c / n
        z = 1.96
        den = 1 + z * z / n
        mid = (p + z * z / (2 * n)) / den
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        return p * 100, [(mid - half) * 100, (mid + half) * 100], n
    if a.get("acc") is not None:
        return float(a["acc"]), a.get("ci"), n
    return None, None, n


ARMS = {a["arm"]: a for a in S1["arms"]}
for a in S1["arms"]:
    a["_acc"], a["_ci"], a["_n"] = stat(a)
measured = [a for a in S1["arms"] if a["_acc"] is not None]


def pick_rows():
    if not measured:
        return [ARMS[k] for k in SEL["fallback_rows"]], None, None
    big = [a for a in measured if (a["_n"] or 0) >= SEL["prefer_n"]]
    pool = big or measured
    key = lambda a: (a["_acc"], a["_n"] or 0)
    base = ARMS.get(S1["baseline_arm"])
    if not base or base["_acc"] is None:
        gs = [a for a in measured if a["group"] == "g"]
        base = max(gs, key=key) if gs else min(measured, key=key)
    best = max(pool, key=key)
    chosen = [base]
    gbest = [a for a in pool if a["group"] == "g" and a is not base]
    for a in ([max(gbest, key=key)] if gbest else []) + ([ARMS["R0"]] if ARMS["R0"] in pool else []) + [best]:
        if a not in chosen:
            chosen.append(a)
    rest = sorted([a for a in pool if a not in chosen and not a["arm"].endswith(("-K", "-X"))], key=key, reverse=True)
    chosen = (chosen + rest)[:SEL["max_rows"]]
    if best not in chosen:
        chosen[-1] = best
    chosen.sort(key=lambda a: (a["group"] != "g", a["_acc"]))
    return chosen, base, best


ROWS12, BASE12, BEST12 = pick_rows()
NS = [a["_n"] for a in ROWS12 if a.get("_n")]
NMAIN = max(set(NS), key=NS.count) if NS else None


def fmt(v):
    return f"{v:.1f}%"


def row_html(i, a, name, sub, acc, ci, n, cls, at):
    w = 0 if acc is None else max(0.0, min(100.0, acc))
    big = "—" if acc is None else fmt(acc)
    small = []
    if ci:
        small.append(f"95% {ci[0]:.0f}–{ci[1]:.0f}")
    if acc is not None and BASE12 is not None:
        small.append("기준" if a is BASE12 else f"{acc - BASE12['_acc']:+.1f}%p")
    if acc is not None and n and NMAIN and n != NMAIN:
        small.append(f"n={n}")
    sub = sub + (f" · {a['note']}" if a and a.get("note") else "")
    return (f'<div class="row {cls}" data-at="{at}" data-w="{w:.1f}"><div class="nm">{name}<small>{sub}</small></div>'
            f'<div class="tr"><div class="fl"></div></div><div class="v">{big}<small>{" · ".join(small)}</small></div></div>')


bars = ""
for i, a in enumerate(ROWS12):
    cls = a["group"] + (" gap" if i and ROWS12[i - 1]["group"] != a["group"] else "") + (" best" if a is BEST12 else "")
    bars += row_html(i, a, a["name"], a["sub"], a["_acc"], a["_ci"], a["_n"], cls, i * 120)
s2acc, s2ci, s2n = stat(S2)
src = ARMS.get(S2.get("from_arm") or "")
bars += row_html(len(ROWS12), None, src["name"] if src else "최고 조합", (src["sub"] + " · " if src else "") + f"답변 {S2['answer_model']}",
                 s2acc, s2ci, s2n, "s2", len(ROWS12) * 120 + 900)
lead12 = f"{EXP['dataset']} · 같은 질문 · 답변 {S1['answer_model']} · 채점 {S1['judge_model']}"
foot1 = " · ".join(x for x in [EXP.get("metric"), f"{NMAIN}문항" if NMAIN else None, f"출처 {EXP['source']}" if EXP.get("source") else None] if x)
use = [f"호출 {US['calls']:,}회" if US.get("calls") is not None else None,
       f"토큰 {US['tokens']:,}" if US.get("tokens") is not None else None,
       f"추정 비용 US${US['cost_usd']:,.2f}({US['price_basis']})" if US.get("cost_usd") is not None else None]
foot2 = " · ".join(x for x in use if x)
if foot2:
    foot2 += f" · {US['source']}"
foot = "<br>".join(x for x in [foot1, foot2] if x)

SC12 = f"""
 <div class="scene off" id="sc12"><div class="grain" style="position:absolute;inset:0;opacity:.18;pointer-events:none"></div>
  <div class="lbl4"><b>다섯 번째 장</b> · 오늘 만든 것</div>
  <div class="pn" id="p120"><h2>검색 실험</h2><div class="lead">{lead12}</div><div class="bars12">{bars}</div><div class="src12">{foot}</div></div>
  <div class="pn" id="p121"><h2>검색 설계</h2><svg class="g12" viewBox="0 0 1920 1080">{g_rag}</svg>{LEG}</div>
  <div class="pn" id="p122"><h2>알파봇 · LangGraph</h2><svg class="g12" viewBox="0 0 1920 1080">{ga}</svg>{LEG}</div>
  <div class="pn" id="p123"><h2>베타봇 · LangGraph</h2><svg class="g12" viewBox="0 0 1920 1080">{gb}</svg>{LEG}</div>
 </div>"""

STEPS = [("자료 올리기", "h", "떠나는 사람", "개인정보 가리기 · 원본 삭제"),
         ("알파봇 초안", "a", "Qwen", "빈칸은 근거부터, 없으면 질문"),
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
  <div class="vid"><video id="v13" muted playsinline preload="auto"></video></div>
  <div class="cnt" id="cnt13">1<small>/ 6</small></div>
 </div>"""
NOTES = ('<aside class="notes" hidden>'
         '<p>다섯 번째 장 검색 실험: 값은 docs/13-presentation/exp-results.json에 결과표(16:30) 숫자를 그대로 옮기고 다시 빌드한다(metric, n, source, rows[].value, AutoRAG 밖 결합이면 rows[].note). 줄은 결과표에 맞춰 고른다. 대사 T2도 같은 값으로 채운다.</p>'
         '<p>다섯 번째 장 검색 설계·알파봇·베타봇 그림: 명세 기준으로 그린 그림이다. LangGraph 그래프에서 뽑은 그림이 나오면 바꾼다.</p>'
         '<p>여섯 번째 장 시연: 오른쪽 칸에 실제 화면 녹화(video#v13)를 넣는다. 왼쪽 단계는 대사에 맞춰 켜진다.</p>'
         '<p>새 대사 T1~T8: 음성은 고동희 목소리로 만들어 audio/T1.mp3~T8.mp3로 넣는다. 지금은 같은 길이의 무음 대기다.</p>'
         '</aside>')
rep('</div></div></div>\n </div>\n</div>\n<div id="gate">', '</div></div></div>\n </div>' + SC12 + SC13 + NOTES + '\n</div>\n<div id="gate">')

# ───────── 재생 목록(3분) ─────────
JS = r"""
<script>
/* SEQ: s=장면, st=단계, a=원본 음성, t=새 음성 자리(무음, ms), min=최소 길이(ms), ch=장 시작 */
const SEQ=[
 {ch:1,s:1,st:0,a:'s1-0'},{s:1,st:3,a:'s1-3'},
 {ch:2,s:2,st:1,a:'s2-1'},{s:2,st:2,a:'s2-2'},{s:2,st:3,a:'s2-3'},{s:2,st:4,a:'s2-4'},{s:2,st:5,t:7000,n:'T1'},
 {ch:3,s:3,st:4,a:'s3-4'},
 {ch:4,s:5,st:0,a:'s1-5'},{s:5,st:1,a:'s5-1'},{s:5,st:2,a:'s5-2'},{s:5,st:3,a:'s5-3'},
 {ch:5,s:12,st:0,t:10000,n:'T2'},{s:12,st:1,t:5000,n:'T3'},{s:12,st:2,t:7000,n:'T4'},{s:12,st:3,t:6000,n:'T5'},
 {ch:6,s:13,st:0,a:'s6-1',min:7000},{s:13,st:1,a:'s6-2',min:5400},{s:13,st:1,t:3600,n:'T6'},{s:13,st:2,a:'s6-3',min:5000},
 {s:13,st:3,t:9000,n:'T7'},{s:13,st:4,a:'s7-3',min:12000},{s:13,st:5,t:6000,n:'T8'},
 {ch:7,s:11,st:0,a:'s11-0'}
];
const CH2=['문제 제기','원인','시장','해결 방법','오늘 만든 것','시연','마무리'];
let POS=0,TM2=null,T0=0,REM=0,LASTK='';
function vis(n){document.querySelectorAll('#stage > .scene').forEach(el=>el.classList.toggle('off',el.id!=='sc'+n));scene=n}
let T12=[];
function render12(h){T12.forEach(clearTimeout);T12=[];
 for(let j=0;j<4;j++){const P=$('p12'+j),on=j===h;P.classList.toggle('on',on);
  P.querySelectorAll('[data-at]').forEach(el=>{el.classList.toggle('in',!on);const f=el.querySelector('.fl');if(f)f.style.width=on?'0%':el.dataset.w+'%';if(on)T12.push(setTimeout(()=>{el.classList.add('in');if(f)T12.push(setTimeout(()=>f.style.width=el.dataset.w+'%',200))},+el.dataset.at))});
  P.querySelectorAll('[data-hl]').forEach(el=>{el.classList.remove('hl');if(on)T12.push(setTimeout(()=>el.classList.add('hl'),+el.dataset.hl))});}}
function render13(h){for(let j=0;j<6;j++){const li=$('d13'+j);li.classList.toggle('now',j===h);li.classList.toggle('done',j<h)}$('cnt13').innerHTML=(h+1)+'<small>/ 6</small>'}
function draw(it){const key=it.s+':'+it.st;if(key===LASTK)return;LASTK=key;if(it.s!==scene)vis(it.s);
 if(it.s===1){i=it.st;sc1.innerHTML=`<div class="no1"><b>첫 번째 장</b> · 문제 제기</div><div class="shot">${shotsA[i]()}</div>`}
 else if(it.s===2){b=it.st;render2()}else if(it.s===3){c=it.st;render3()}else if(it.s===5){e=it.st;render5()}
 else if(it.s===11){k11=it.st;render11()}else if(it.s===12){render12(it.st)}else if(it.s===13){render13(it.st)}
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
 if(paused){au.pause();clearTimeout(TM2);REM=Math.max(0,REM-(Date.now()-T0))}
 else{const it=SEQ[POS];if(it.a&&au.src&&!au.ended){au.play().catch(()=>{})}else{wait(REM)}}}
chap.innerHTML='';CH2.forEach((t,k)=>{const bt=document.createElement('button');bt.textContent=(k+1)+' '+t;bt.onclick=ev=>{ev.stopPropagation();goScene(k+1)};chap.appendChild(bt)});
['cPs','cNs'].forEach(id=>{const o=$(id),n=o.cloneNode(true);o.replaceWith(n);n.addEventListener('click',ev=>{ev.stopPropagation();const c0=chapNow();goScene(id==='cPs'?Math.max(1,c0-1):Math.min(7,c0+1))})});
(function(){const m=(location.hash||'').match(/^#p(\d+)$/);if(m){paused=true;try{ppIcon()}catch(err){}const k=Math.min(SEQ.length-1,+m[1]);POS=k;LASTK='';vis(SEQ[k].s);draw(SEQ[k]);prog()}else{play(0)}})();
</script>"""
rep("</script></body></html>", "</script>" + JS + "</body></html>")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(s, encoding="utf-8")
print(OUT, len(s))
