"""시안 HTML 6개(3안 × 1장·7장)를 만든다. 실행: python3 -I build.py (이 폴더에서)."""
from pathlib import Path

OUT = Path(__file__).resolve().parent

BASE = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1920px;height:1080px;overflow:hidden}
body{font-family:Pretendard,"Noto Sans KR","Noto Sans CJK KR",sans-serif;word-break:keep-all;overflow-wrap:break-word;
 background:var(--bg);color:var(--ink);-webkit-font-smoothing:antialiased}
.stage{position:relative;width:1920px;height:1080px;padding:84px 112px}
.notes{display:none}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

STEPS = [
    ("자료 올리기", "A"),
    ("알파봇 초안", "A · 알파봇 · Qwen"),
    ("승인", "C"),
    ("질문과 답", "B · 베타봇 · AutoRAG Agent"),
    ("모름 → 문의 → 새 버전", "B · C"),
    ("패키지", "B"),
]
CUR = 2
CAPTION = "알파봇이 Qwen으로 초안을 쓰고, 자료에 없는 것만 A에게 묻습니다."
NOTES1 = ("SCENE-001. 대사: 새 업무를 받은 첫 주를 떠올려 보세요. … 누가 맡아도 같은 일이 생깁니다. "
          "정산 마감 값 두 개는 장면 예시이며 시연 건의 실제 항목으로 바꿈. 규모 단계(통계)는 원 출처 확인 전이라 뺌.")
NOTES7 = "SCENE-007 컷 2. 오른쪽은 실제 서비스 녹화가 들어갈 자리이며 시안에서는 화면 골격만 그림."


def skeleton(cls=""):
    # 시연 녹화가 들어갈 자리: 서비스 화면 골격(글자 없음)
    return f"""
<div class="video {cls}" role="img" aria-label="서비스 화면">
  <div class="sk-top"><i></i><i></i><i></i><b></b></div>
  <div class="sk-body">
    <div class="sk-side"><i></i><i></i><i></i><i></i></div>
    <div class="sk-main">
      <div class="sk-row h"></div>
      <div class="sk-table">{''.join('<div class="sk-row"></div>' for _ in range(6))}</div>
      <div class="sk-row q"></div>
    </div>
  </div>
</div>"""


SK_CSS = """
.video{aspect-ratio:16/9;width:100%;background:#fff;border:2px solid var(--rule);overflow:hidden;display:flex;flex-direction:column}
.sk-top{height:64px;display:flex;align-items:center;gap:14px;padding:0 28px;border-bottom:2px solid var(--rule)}
.sk-top i{width:72px;height:26px;border-radius:13px;background:var(--sk)}
.sk-top i:first-child{background:var(--accent);opacity:.85}
.sk-top b{margin-left:auto;width:220px;height:26px;border-radius:6px;background:var(--sk)}
.sk-body{flex:1;display:flex}
.sk-side{width:220px;border-right:2px solid var(--rule);padding:28px 22px;display:flex;flex-direction:column;gap:18px}
.sk-side i{height:22px;border-radius:6px;background:var(--sk)}
.sk-main{flex:1;padding:32px 36px;display:flex;flex-direction:column;gap:18px}
.sk-row{height:30px;border-radius:6px;background:var(--sk)}
.sk-row.h{width:46%;height:38px}
.sk-table{display:flex;flex-direction:column;gap:12px;padding:18px;border:2px solid var(--rule);border-radius:8px}
.sk-table .sk-row:nth-child(3){background:var(--accent-soft);outline:3px solid var(--accent)}
.sk-row.q{width:72%;height:54px;background:var(--accent-soft)}
"""


def page(title, css, body, notes):
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=1920">
<title>{title}</title><style>{BASE}{SK_CSS}{css}</style></head>
<body>{body}
<aside class="notes">{notes}</aside>
</body></html>
"""


# ───────────── 시안 1: 양식지 ─────────────
V1 = """
:root{--bg:#f6f3ec;--ink:#1d2433;--sub:#4a5160;--rule:#c8c0ae;--accent:#a63b17;--accent-soft:#f3dccf;--sk:#e7e1d4}
.head{display:flex;align-items:flex-end;justify-content:space-between;border-bottom:4px solid var(--ink);padding-bottom:22px}
.label{font-size:28px;color:var(--sub);letter-spacing:.02em}
h1{font-size:76px;font-weight:700;letter-spacing:-.01em;margin-top:6px}
.brand{font-size:30px;font-weight:700;color:var(--sub)}
table.form{width:100%;border-collapse:collapse;margin-top:44px;table-layout:fixed}
.form th,.form td{border:2px solid var(--rule);text-align:left;vertical-align:top}
.form thead th{background:#ebe5d8;font-size:32px;padding:18px 28px;font-weight:700}
.form thead th:first-child{width:220px}
.form tbody th{font-size:28px;color:var(--sub);font-weight:600;padding:26px 28px;background:#efeadf}
.form td{font-size:34px;line-height:1.4;padding:24px 28px;background:#fbf9f4}
.chip{display:inline-block;font-size:28px;border:2px solid var(--rule);border-radius:6px;padding:4px 14px;margin:0 8px 10px 0;background:#fff}
.clash{display:flex;gap:16px;margin-top:6px}
.clash span{white-space:nowrap;font-size:28px;font-weight:700;color:var(--accent);border:3px solid var(--accent);border-radius:6px;padding:6px 16px;background:#fff}
.who{font-weight:700}
.gone{color:var(--sub);text-decoration:line-through;text-decoration-thickness:3px}
.foot{margin-top:40px;font-size:40px;font-weight:700}
.foot em{font-style:normal;color:var(--accent)}
/* 7장 */
.wf{display:grid;grid-template-columns:600px 1fr;gap:56px;margin-top:44px;align-items:start}
ol.steps{list-style:none;border-top:2px solid var(--rule)}
ol.steps li{display:grid;grid-template-columns:64px 1fr;align-items:center;border-bottom:2px solid var(--rule);padding:16px 16px;background:#fbf9f4}
ol.steps .n{font-size:30px;font-weight:700;color:var(--sub)}
ol.steps .t{font-size:32px;font-weight:600}
ol.steps .r{grid-column:2;font-size:26px;color:var(--sub);margin-top:2px}
ol.steps li.on{background:var(--accent-soft);border-left:10px solid var(--accent);padding-left:6px}
ol.steps li.on .n,ol.steps li.on .t{color:var(--accent)}
.prog{margin-top:26px;font-size:30px;color:var(--sub)}
.prog b{font-size:44px;color:var(--ink)}
.rightcol{display:flex;flex-direction:column;gap:20px}
.rightcol .video{flex:none}
.cap{font-size:34px;line-height:1.4;padding:16px 24px;background:var(--ink);color:#fff}
"""


def v1_s1():
    body = """
<div class="stage">
 <div class="head"><div><div class="label">01 · 문제의식</div><h1>인수인계는 떠난 뒤에 드러납니다</h1></div><div class="brand">나, 갈게</div></div>
 <table class="form">
  <thead><tr><th></th><th>떠나기 전</th><th>떠나는 날</th><th>떠난 뒤</th></tr></thead>
  <tbody>
   <tr><th>받은 것</th>
    <td>인수인계서 두 장<br><span class="chip">엑셀</span><span class="chip">메일</span><span class="chip">계약서</span>
     <div class="clash"><span>마감 25일</span><span>마감 말일</span></div></td>
    <td>전임자 퇴사</td>
    <td>어느 값이 맞는지 모름</td></tr>
   <tr><th>막히는 곳</th>
    <td><span class="who">A 전임자</span><br>어디까지 써야 하나</td>
    <td>물어볼 사람이 사라짐</td>
    <td><span class="who">B 후임자</span><br>무엇을 물어야 하나</td></tr>
   <tr><th>남는 것</th>
    <td>—</td><td>—</td>
    <td><span class="gone">알아낸 답</span> 내 메모에만<br>다음 사람은 처음부터</td></tr>
  </tbody>
 </table>
 <div class="foot">넘겨주는 방법이 없으면 <em>누가 맡아도 되풀이됩니다</em></div>
</div>"""
    return page("시안 1 양식지 · 1장", V1, body, NOTES1)


def steps_ol(extra=""):
    items = []
    for i, (t, r) in enumerate(STEPS, 1):
        on = ' class="on" aria-current="step"' if i == CUR else ""
        items.append(f'<li{on}><span class="n">{i}</span><span class="t">{t}</span><span class="r">{r}</span></li>')
    return f'<ol class="steps {extra}">' + "".join(items) + "</ol>"


def v1_s7():
    body = f"""
<div class="stage">
 <div class="head"><div><div class="label">07 · 시연</div><h1>A에서 C를 거쳐 B까지</h1></div><div class="brand">나, 갈게</div></div>
 <div class="wf">
  <div>{steps_ol()}<div class="prog"><b>2</b> / 6 · 초안과 보완 질문</div></div>
  <div class="rightcol">{skeleton()}<div class="cap">{CAPTION}</div></div>
 </div>
</div>"""
    return page("시안 1 양식지 · 7장", V1, body, NOTES7)


# ───────────── 시안 2: 편집 지면 ─────────────
V2 = """
:root{--bg:#ffffff;--ink:#121417;--sub:#4b5260;--rule:#d5d8de;--accent:#1d4ed8;--accent-soft:#e3eaff;--sk:#eceef2}
.top{display:flex;justify-content:space-between;font-size:28px;color:var(--sub)}
.top .brand{font-weight:700;color:var(--ink)}
h1{font-family:"NanumMyeongjo","Nanum Myeongjo","Noto Serif CJK KR",serif;font-weight:800;font-size:96px;line-height:1.15;margin-top:36px;letter-spacing:-.02em}
.axis{position:relative;margin-top:120px;height:520px}
.axis .line{position:absolute;left:0;right:0;top:150px;height:4px;background:var(--ink)}
.axis .col{position:absolute;top:0;width:520px}
.axis .c1{left:0}.axis .c2{left:640px;width:420px}.axis .c3{left:1160px;width:536px}
.axis .when{font-size:32px;font-weight:700;height:100px}
.axis .dot{position:absolute;top:136px;width:32px;height:32px;border-radius:50%;background:var(--bg);border:5px solid var(--ink)}
.axis .c2 .dot{background:var(--accent);border-color:var(--accent)}
.axis .txt{position:absolute;top:210px;font-size:34px;line-height:1.5}
.axis .txt p+p{margin-top:18px}
.mark{color:var(--accent);font-weight:700;border-bottom:4px solid var(--accent)}
.role{font-size:26px;font-weight:700;color:var(--sub);display:block}
.dim{color:var(--sub)}
.foot{position:absolute;left:112px;bottom:84px;font-size:40px;font-family:"NanumMyeongjo","Nanum Myeongjo","Noto Serif CJK KR",serif;font-weight:700}
/* 7장 */
h1.s7{font-size:80px;margin-top:28px}
.wf{display:grid;grid-template-columns:560px 1fr;gap:72px;margin-top:56px}
ol.steps{list-style:none;position:relative;padding-left:56px}
ol.steps::before{content:"";position:absolute;left:15px;top:20px;bottom:20px;width:4px;background:var(--rule)}
ol.steps li{position:relative;padding:14px 0 16px}
ol.steps li::before{content:"";position:absolute;left:-52px;top:22px;width:24px;height:24px;border-radius:50%;background:#fff;border:4px solid var(--rule)}
ol.steps li.on::before{left:-58px;top:16px;width:36px;height:36px;background:var(--accent);border-color:var(--accent)}
ol.steps .n{display:none}
ol.steps .t{display:block;font-size:34px;font-weight:600;color:var(--sub)}
ol.steps .r{display:block;font-size:26px;color:var(--sub)}
ol.steps li.on .t{color:var(--ink);font-weight:800;font-size:38px}
ol.steps li.on .r{color:var(--accent);font-weight:600}
.prog{margin-top:28px;font-size:30px;color:var(--sub);padding-left:56px}
.prog b{font-family:"NanumMyeongjo","Nanum Myeongjo","Noto Serif CJK KR",serif;font-size:56px;color:var(--accent)}
.rightcol .video{border-radius:4px}
.cap{margin-top:22px;font-size:34px;line-height:1.45;border-left:6px solid var(--accent);padding-left:22px}
"""


def v2_s1():
    body = """
<div class="stage">
 <div class="top"><span>01 · 문제의식</span><span class="brand">나, 갈게</span></div>
 <h1>인수인계는 떠난 뒤에 드러납니다</h1>
 <div class="axis"><div class="line"></div>
  <div class="col c1"><div class="when">떠나기 전</div><span class="dot" style="left:0"></span>
   <div class="txt"><p>인수인계서 두 장, 자료는 여기저기</p><p>정산 마감 <span class="mark">25일</span> 또는 <span class="mark">말일</span></p>
   <p><span class="role">A 전임자</span>어디까지 써야 하나</p></div></div>
  <div class="col c2"><div class="when">떠나는 날</div><span class="dot" style="left:0"></span>
   <div class="txt"><p>물어볼 사람이 사라짐</p></div></div>
  <div class="col c3"><div class="when">떠난 뒤</div><span class="dot" style="left:0"></span>
   <div class="txt"><p><span class="role">B 후임자</span>무엇을 물어야 하나</p><p class="dim">알아낸 답은 내 메모에만,<br>다음 사람은 처음부터</p></div></div>
 </div>
 <div class="foot">누가 맡아도 같은 일이 되풀이됩니다</div>
</div>"""
    return page("시안 2 편집 지면 · 1장", V2, body, NOTES1)


def v2_s7():
    body = f"""
<div class="stage">
 <div class="top"><span>07 · 시연</span><span class="brand">나, 갈게</span></div>
 <h1 class="s7">A에서 C를 거쳐 B까지</h1>
 <div class="wf">
  <div>{steps_ol()}<div class="prog"><b>2</b> / 6</div></div>
  <div class="rightcol">{skeleton()}<div class="cap">{CAPTION}</div></div>
 </div>
</div>"""
    return page("시안 2 편집 지면 · 7장", V2, body, NOTES7)


# ───────────── 시안 3: 카드 ─────────────
V3 = """
:root{--bg:#eef1f4;--ink:#17202b;--sub:#4a5563;--rule:#d3d9e0;--accent:#0b6e62;--accent-soft:#d6efea;--sk:#e9edf1}
.head{display:flex;justify-content:space-between;align-items:center}
.label{display:inline-block;font-size:28px;font-weight:700;color:var(--accent);background:var(--accent-soft);border-radius:999px;padding:8px 22px}
.brand{font-size:30px;font-weight:800}
h1{font-size:76px;font-weight:800;margin-top:26px;letter-spacing:-.015em}
.cols{display:grid;grid-template-columns:1fr 64px 1fr 64px 1fr;margin-top:52px;align-items:stretch}
.card{min-height:520px;background:#fff;border-radius:24px;padding:40px 36px;box-shadow:0 2px 0 var(--rule)}
.card h2{font-size:34px;font-weight:800;margin-bottom:22px}
.card p{font-size:32px;line-height:1.45}
.card p+p{margin-top:18px}
.arrow{align-self:center;justify-self:center;width:0;height:0;border-top:18px solid transparent;border-bottom:18px solid transparent;border-left:24px solid var(--sub)}
.pill{display:inline-block;font-size:26px;font-weight:700;color:#fff;background:var(--ink);border-radius:999px;padding:4px 16px;margin-bottom:8px}
.vals{display:flex;gap:12px;flex-wrap:wrap}
.vals span{font-size:28px;font-weight:700;color:var(--accent);background:var(--accent-soft);border-radius:12px;padding:6px 14px}
.memo{border:3px dashed var(--rule);border-radius:16px;padding:16px 20px;color:var(--sub)}
.foot{margin-top:56px;font-size:44px;font-weight:800}
/* 7장 */
.wf{display:grid;grid-template-columns:580px 1fr;gap:48px;margin-top:40px}
ol.steps{list-style:none;display:flex;flex-direction:column;gap:12px}
ol.steps li{display:grid;grid-template-columns:56px 1fr;align-items:center;background:#fff;border-radius:18px;padding:16px 22px}
ol.steps .n{width:40px;height:40px;border-radius:50%;background:var(--sk);display:grid;place-items:center;font-size:24px;font-weight:800;color:var(--sub)}
ol.steps .t{font-size:32px;font-weight:700}
ol.steps .r{grid-column:2;font-size:25px;color:var(--sub)}
ol.steps li.on{background:var(--accent);color:#fff}
ol.steps li.on .n{background:#fff;color:var(--accent)}
ol.steps li.on .r{color:#e6f6f3}
.prog{margin-top:18px;font-size:30px;font-weight:700;color:var(--accent)}
.rightcol{background:#fff;border-radius:24px;padding:24px}
.rightcol .video{border-radius:14px}
.cap{margin-top:18px;font-size:34px;line-height:1.45;font-weight:600}
"""


def v3_s1():
    body = """
<div class="stage">
 <div class="head"><span class="label">01 · 문제의식</span><span class="brand">나, 갈게</span></div>
 <h1>인수인계는 떠난 뒤에 드러납니다</h1>
 <div class="cols">
  <div class="card"><h2>떠나기 전</h2><p>인수인계서 두 장,<br>자료는 여기저기</p>
   <div class="vals" style="margin-top:16px"><span>정산 마감 25일</span><span>정산 마감 말일</span></div>
   <p style="margin-top:22px"><span class="pill">A 전임자</span><br>어디까지 써야 하나</p></div>
  <div class="arrow"></div>
  <div class="card"><h2>떠나는 날</h2><p>물어볼 사람이<br>사라짐</p></div>
  <div class="arrow"></div>
  <div class="card"><h2>떠난 뒤</h2><p><span class="pill">B 후임자</span><br>무엇을 물어야 하나</p>
   <p class="memo">알아낸 답은 내 메모에만,<br>다음 사람은 처음부터</p></div>
 </div>
 <div class="foot">누가 맡아도 같은 일이 되풀이됩니다</div>
</div>"""
    return page("시안 3 카드 · 1장", V3, body, NOTES1)


def v3_s7():
    body = f"""
<div class="stage">
 <div class="head"><span class="label">07 · 시연</span><span class="brand">나, 갈게</span></div>
 <h1>A에서 C를 거쳐 B까지</h1>
 <div class="wf">
  <div>{steps_ol()}<div class="prog">2 / 6 · 초안과 보완 질문</div></div>
  <div class="rightcol">{skeleton()}<div class="cap">{CAPTION}</div></div>
 </div>
</div>"""
    return page("시안 3 카드 · 7장", V3, body, NOTES7)


FILES = {
    "v1-form/slide01.html": v1_s1, "v1-form/slide07.html": v1_s7,
    "v2-editorial/slide01.html": v2_s1, "v2-editorial/slide07.html": v2_s7,
    "v3-card/slide01.html": v3_s1, "v3-card/slide07.html": v3_s7,
}

if __name__ == "__main__":
    for rel, fn in FILES.items():
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(fn(), encoding="utf-8")
        print(p)
