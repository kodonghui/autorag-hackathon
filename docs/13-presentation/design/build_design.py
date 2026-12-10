"""시안 1~3을 1장·7장을 담은 단일 HTML(design-A/B/C.html)로 만든다. 실행: python3 -I build_design.py"""
import re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mockups"))
import build as b  # noqa: E402

SANS = 'Pretendard,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Noto Sans CJK KR",sans-serif'
SERIF = '"NanumMyeongjo","Nanum Myeongjo",AppleMyungjo,Batang,"Noto Serif KR","Noto Serif CJK KR",serif'

def px2u(s):
    return re.sub(r'(?<![\w.-])(\d+(?:\.\d+)?)px', r'calc(\1*var(--u))', s)

def parts(html):
    css = re.search(r'<style>(.*?)</style>', html, re.S).group(1)
    stage = re.search(r'(<div class="stage">.*?)\n<aside', html, re.S).group(1)
    notes = re.search(r'<aside class="notes">(.*?)</aside>', html, re.S).group(1)
    return css, stage, notes

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html{{background:{page}}}
body{{background:{page};padding:16px;font-family:{sans};word-break:keep-all;overflow-wrap:break-word;-webkit-font-smoothing:antialiased;overflow-x:hidden}}
main{{max-width:1600px;margin:0 auto;display:flex;flex-direction:column;gap:24px}}
.frame{{container-type:inline-size;width:100%;aspect-ratio:16/9;overflow:hidden;position:relative;box-shadow:0 1px 3px rgba(0,0,0,.18)}}
.stage{{--u:calc(100cqw / 1920);position:absolute;inset:0;width:100%;height:100%;padding:calc(84*var(--u)) calc(112*var(--u));background:var(--bg);color:var(--ink)}}
.notes{{display:none}}
{css}
</style></head>
<body><main>
<section class="frame" aria-label="1장 문제의식">{s1}</section>
<section class="frame" aria-label="7장 시연">{s7}</section>
</main>
<aside class="notes">{n1}</aside>
<aside class="notes">{n7}</aside>
</body></html>
"""

DESIGNS = {
    "design-A.html": ("디자인 A 양식지", b.v1_s1, b.v1_s7, "#e3ded3"),
    "design-B.html": ("디자인 B 편집 지면", b.v2_s1, b.v2_s7, "#e6e8ec"),
    "design-C.html": ("디자인 C 카드", b.v3_s1, b.v3_s7, "#dde2e7"),
}

def make(name):
    title, f1, f7, page = DESIGNS[name]
    c1, s1, n1 = parts(f1()); _, s7, n7 = parts(f7())
    # BASE 규칙(고정 1920 무대)은 빼고 테마·부품 CSS만 씀
    css = c1.replace(b.BASE, "")
    css = css.replace('"NanumMyeongjo","Nanum Myeongjo","Noto Serif CJK KR",serif', SERIF)
    css = px2u(css)
    s1, s7 = px2u(s1), px2u(s7)
    out = PAGE.format(title=title, page=page, sans=SANS, css=css, s1=s1, s7=s7, n1=n1, n7=n7)
    (HERE / name).write_text(out, encoding="utf-8")
    return HERE / name

if __name__ == "__main__":
    for n in (sys.argv[1:] or DESIGNS):
        print(make(n))
