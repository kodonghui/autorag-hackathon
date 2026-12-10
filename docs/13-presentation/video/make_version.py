# 발표 영상 한 버전(v2 = 2차 실험 기준 등)을 한 번에 만듦: 실험 값 바꾸기 → 5장·T2 대사 → (바뀐 대사만) 음성 → 덱 빌드 → 녹화 → 인코딩 → 재생 길이 판정.
# 쓰는 법(저장소 루트에서):
#   python3 -I docs/13-presentation/video/make_version.py prepare [--version v2] [--v2-root <V2 폴더>]
#       exp_from_v2.py --write로 exp-results.json을 2차 기준으로 바꾸고, 그 값으로 T2 대사(화면 글·읽는 법)를 만듦.
#       T2가 지금 tts-lines.md와 같으면 종료 코드 0. 다르면 <버전>/T2-text.json을 쓰고 종료 코드 10('음성 필요').
#       음성은 이 스크립트가 만들지 않음(키를 쓰지 않음). 에이전트가 ElevenLabs MCP로 고동희 목소리(eleven_multilingual_v2)를 한 번 생성해
#       <버전>/audio/T2.mp3로 두고, 넣은 읽는 법 글을 그대로 <버전>/audio/T2.txt에 씀.
#   python3 -I docs/13-presentation/video/make_version.py render [--version v2] [--work <녹화 작업 폴더>]
#       (T2가 바뀌었으면) 음성 글이 T2-text.json과 같은지 확인 → deck/audio/T2.mp3·tts-lines.md T2 줄 바꿈 →
#       build_deck.py → record.cjs → make_video.py → timing.py. 결과 <버전>/na-galge-3min-<버전>.mp4·.srt·timing-<버전>.md.
#       재생 길이가 180초 이하면 종료 코드 0('완료'), 넘으면 3(줄일 곳 안은 timing-<버전>.md).
# T2 둘째 문장 규칙(tts-lines.md T2 고침 4와 같음): 기준 칸이 최고면 '올랐다'를 쓰지 않음.
#   최고 칸이 기준보다 높고 차이가 통계로 0을 넘으면(짝지은 95% 구간 하한 > 0, 구간이 없으면 McNemar p < 0.05) '…로 올랐습니다',
#   아니면 '차이는 오차 범위 안이었습니다'.
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FF = "/home/orca/qa-lab/tools/ffmpeg"
NODE = "/home/orca/qa-lab/node/bin/node"
PW = "/home/orca/orca/workspaces/autorag-hackathon/hamlet/server/node_modules/playwright-core"
CHROME = "/home/orca/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
LIBS = "/home/orca/inbox/iworks-midcheck/vendor/lib"
TTS = ROOT / "tts-lines.md"
DIGIT = "영일이삼사오육칠팔구"
NATIVE = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열", 20: "스무"}
NATIVE_ONES = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉"}


def sino(n):
    """정수를 한자어 수 읽기로(0 ≤ n < 10000)."""
    n = int(n)
    if n == 0:
        return "영"
    out = ""
    for unit, name in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
        d = n // unit % 10
        if d:
            out += ("" if d == 1 and unit > 1 else DIGIT[d]) + name
    return out


def native_count(n):
    """'N가지'의 고유어 수 읽기(1~29)."""
    n = int(n)
    if n in NATIVE:
        return NATIVE[n]
    t, o = divmod(n, 10)
    return {1: "열", 2: "스물"}[t] + NATIVE_ONES[o]


def pct_text(x):
    s = f"{x:.1f}"
    return s


def pct_read(x):
    a, b = f"{x:.1f}".split(".")
    return sino(a) + ("" if b == "0" else " 점 " + "".join(DIGIT[int(c)] for c in b)) + " 퍼센트"


def code_read(code):
    """칸 이름 읽기: '#7' → '칠 번', 'G2' → '지투', 'R3' → '알쓰리'."""
    m = re.fullmatch(r"#(\d+)", code)
    if m:
        return sino(m.group(1)) + " 번"
    al = {"G": "지", "R": "알", "K": "케이", "X": "엑스"}
    out = ""
    for ch in code:
        out += al.get(ch, "") if ch.isalpha() else ({"1": "원", "2": "투", "3": "쓰리", "4": "포", "5": "파이브", "0": "제로"}.get(ch, "") if ch.isdigit() else " ")
    return out.strip()


def t2_from(exp):
    s1 = exp["stage1"]
    done = [a for a in s1["arms"] if a.get("status") == "완료" and a.get("acc") is not None]
    if not done:
        raise SystemExit("300문항을 끝낸 칸이 없어 T2를 만들 수 없음")
    base = next((a for a in done if a["arm"] == s1["baseline_arm"]), None)
    if base is None:
        raise SystemExit(f"기준 칸 {s1['baseline_arm']}이 끝나지 않아 T2를 만들 수 없음")
    best = max(done, key=lambda a: a["acc"])
    n, qn = len(done), exp["select"].get("question_set_n") or 300
    docs = re.search(r"([\d,]+)건", exp["dataset"]).group(1)
    spoken = exp.get("metric_spoken") or f"{exp.get('metric') or '정답률'}은"
    d1 = f"문서 {docs}건으로 검색 구성 {n}가지를 같은 {qn}문항에서 모두 비교했습니다."
    r1 = f"문서 {sino(docs.replace(',', ''))} 건으로 검색 구성 {native_count(n)} 가지를 같은 {sino(qn)} 문항에서 모두 비교했습니다."
    bc, xc = base["code"], best["code"]
    rd = lambda arm: arm.get("spoken") or code_read(arm["code"])
    if best is base or best["acc"] <= base["acc"]:
        d2 = f"{spoken} 기준 {bc} {pct_text(base['acc'])}%가 가장 높았습니다."
        r2 = f"{spoken} 기준 {rd(base)} {pct_read(base['acc'])}가 가장 높았습니다."
        rule = "기준 칸이 최고"
    else:
        p = best.get("paired") or {}
        ci = p.get("ci95")
        sig = (ci[0] > 0) if ci else (p.get("p") is not None and p["p"] < 0.05 and (p.get("delta_pp") or 0) > 0)
        if sig:
            d2 = f"{spoken} 기준 {bc} {pct_text(base['acc'])}%에서 최고 칸 {xc} {pct_text(best['acc'])}%로 올랐습니다."
            r2 = f"{spoken} 기준 {rd(base)} {pct_read(base['acc'])}에서, 최고 칸 {rd(best)} {pct_read(best['acc'])}로 올랐습니다."
            rule = f"차이 {p.get('delta_pp'):.1f}%p, " + (f"짝지은 95% 구간 {ci[0]:.1f}–{ci[1]:.1f}" if ci else f"McNemar p={p['p']:.3g}") + " → 올랐습니다"
        else:
            d2 = f"{spoken} 기준 {bc} {pct_text(base['acc'])}%, 최고 칸 {xc} {pct_text(best['acc'])}%로, 차이는 오차 범위 안이었습니다."
            r2 = f"{spoken} 기준 {rd(base)} {pct_read(base['acc'])}, 최고 칸 {rd(best)} {pct_read(best['acc'])}로, 차이는 오차 범위 안이었습니다."
            rule = f"차이 {p.get('delta_pp')}%p, " + (f"구간 {ci}" if ci else f"McNemar p={p.get('p')}") + " → 오차 범위 안"
    return {"display": f"{d1} {d2}", "reading": f"{r1} {r2}", "rule": rule, "source": exp.get("source"),
            "n_done": n, "baseline": bc, "best": xc}


def tts_row():
    for i, line in enumerate(TTS.read_text(encoding="utf-8").splitlines()):
        if re.match(r"\| T2\b", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            return i, cells
    raise SystemExit("tts-lines.md에 T2 줄이 없음")


def media_len(path):
    o = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", o).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def run(cmd, **kw):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def prepare(a, vdir):
    run([sys.executable, "-I", ROOT / "exp_from_v2.py", a.v2_root, "--write"] + ([] if a.all_cells else ["--only-complete"]))
    t2 = t2_from(json.loads((ROOT / "exp-results.json").read_text(encoding="utf-8")))
    _, cells = tts_row()
    print(f"T2 화면 글: {t2['display']}\nT2 읽는 법: {t2['reading']}\n규칙: {t2['rule']}")
    if cells[2] == t2["display"]:
        print("T2가 지금 음성과 같음: 음성 다시 만들 필요 없음")
        return 0
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "T2-text.json").write_text(json.dumps(t2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"음성 필요(T2만): 읽는 법 글로 고동희 목소리를 한 번 생성해 {vdir / 'audio' / 'T2.mp3'}에 두고, 같은 글을 {vdir / 'audio' / 'T2.txt'}에 쓴 뒤 render")
    return 10


def render(a, vdir):
    tj = vdir / "T2-text.json"
    if tj.exists():
        t2 = json.loads(tj.read_text(encoding="utf-8"))
        mp3, txt = vdir / "audio" / "T2.mp3", vdir / "audio" / "T2.txt"
        if not (mp3.exists() and txt.exists()):
            raise SystemExit(f"T2 음성이 없음: {mp3}, {txt}")
        if txt.read_text(encoding="utf-8").strip() != t2["reading"]:
            raise SystemExit("T2 음성의 글이 T2-text.json의 읽는 법과 다름: 음성을 다시 만들어야 함")
        shutil.copyfile(mp3, ROOT / "deck" / "audio" / "T2.mp3")
        sec = media_len(mp3)
        lines = TTS.read_text(encoding="utf-8").splitlines()
        i, cells = tts_row()
        cells[2], cells[3], cells[4] = t2["display"], t2["reading"], f"{sec:.2f}"
        lines[i] = "| " + " | ".join(cells) + " |"
        TTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"T2 음성 {sec:.2f}초를 deck/audio/T2.mp3와 tts-lines.md에 넣음")
    run([sys.executable, "-I", ROOT / "build_deck.py"])
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix=f"rec-{a.version}-"))
    rec = work / "rec"
    if rec.exists():
        shutil.rmtree(rec)
    pwb = work / "pwb" / "ffmpeg-1011"
    pwb.mkdir(parents=True, exist_ok=True)
    (pwb / "INSTALLATION_COMPLETE").touch()
    if not (pwb / "ffmpeg-linux").exists():
        (pwb / "ffmpeg-linux").symlink_to(FF)
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(work / "pwb"), LD_LIBRARY_PATH=LIBS)
    run([NODE, HERE / "record.cjs", PW, CHROME, rec], env=env, cwd=ROOT)
    vdir.mkdir(parents=True, exist_ok=True)
    mp4 = vdir / f"na-galge-3min-{a.version}.mp4"
    run([sys.executable, "-I", HERE / "make_video.py", rec, FF, mp4])
    code = subprocess.run([sys.executable, "-I", HERE / "timing.py", FF, "--rec", rec, "--mp4", mp4,
                           "--out", vdir / f"timing-{a.version}.md"]).returncode
    print(f"{'완료' if code == 0 else '180초 초과: 완료 아님'} — {mp4} (녹화 폴더 {rec})")
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prepare", "render"])
    ap.add_argument("--version", default="v2")
    ap.add_argument("--v2-root", default="/home/orca/work/qwen-exp/results/V2")
    ap.add_argument("--work")
    ap.add_argument("--all-cells", action="store_true", help="prepare: 아직 300문항을 끝내지 않은 칸도 exp-results.json에 넣음(기본은 끝난 칸만)")
    a = ap.parse_args()
    vdir = ROOT / a.version
    return prepare(a, vdir) if a.step == "prepare" else render(a, vdir)


if __name__ == "__main__":
    raise SystemExit(main())
