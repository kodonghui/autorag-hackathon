# record.cjs가 남긴 프레임·단계 시각으로 1920×1080 30fps mp4를 만듦. 음성은 덱 안의 음성 조각(AUDB64)을 각 단계 시작 시각에 놓음.
# 쓰는 법(저장소 루트에서): python3 -I docs/13-presentation/final/make_video.py <녹화 폴더> <ffmpeg> <출력 mp4> [--silent]
#   --silent: 소리 없는 판. 자막 파일(.srt)은 늘 같이 만듦(대사는 tts-lines.md·cut-plan.md, review/make_scenes.py와 같은 규칙).
import base64, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
rec, ff, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
silent = "--silent" in sys.argv
frames = json.loads((rec / "frames.json").read_text())
st = json.loads((rec / "steps.json").read_text())
steps, end = st["steps"], st["endMs"]
t0 = steps[0]["ms"]
deck = (ROOT / "deck" / "index.html").read_text(encoding="utf-8")
seq = re.search(r"const SEQ=\[(.*?)\];", deck, re.S).group(1)
items = re.findall(r"\{[^{}]*\}", seq)
aud = [re.search(r"a:'([^']+)'", x).group(1) if "a:'" in x else None for x in items]
assert len(items) == st["total"]

# 영상: 첫 단계 시각 이전 마지막 프레임부터, 프레임마다 다음 프레임까지 보여 줌
fl = [(n, ms) for n, ms in frames]
start_i = max(i for i, (_, ms) in enumerate(fl) if ms <= t0) if any(ms <= t0 for _, ms in fl) else 0
use = fl[start_i:]
lines = []
for i, (n, ms) in enumerate(use):
    a = max(ms, t0)
    b = use[i + 1][1] if i + 1 < len(use) else end
    if b <= a:
        continue
    lines.append(f"file '{(rec / 'frames' / n).as_posix()}'\nduration {(b - a) / 1000:.4f}")
lines.append(f"file '{(rec / 'frames' / use[-1][0]).as_posix()}'")
(rec / "concat.txt").write_text("\n".join(lines) + "\n")
length = (end - t0) / 1000

# 음성: AUDB64에서 조각을 꺼내 단계 시작 시각에 놓음
b64 = json.loads(re.search(r"const AUDB64=(\{.*?\});", deck, re.S).group(1))
adir = rec / "aud"; adir.mkdir(exist_ok=True)
inputs, filt, labels = [], [], []
if not silent:
    for k, s in enumerate(steps):
        a = aud[s["pos"]]
        if not a:
            continue
        f = adir / f"{a}.mp3"; f.write_bytes(base64.b64decode(b64[f"audio/{a}.mp3"]))
        d = max(0, s["ms"] - t0)
        j = len(inputs) // 2 + 1
        inputs += ["-i", str(f)]
        filt.append(f"[{j}:a]adelay={d}|{d},aresample=48000[a{j}]"); labels.append(f"[a{j}]")
cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(rec / "concat.txt")] + inputs
if labels:
    fc = ";".join(filt) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad,atrim=0:{length:.3f}[aout]"
    cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]", "-c:a", "aac", "-b:a", "160k"]
cmd += ["-vf", "fps=30,scale=in_range=full:out_range=tv,format=yuv420p", "-color_range", "tv", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-movflags", "+faststart",
        "-t", f"{length:.3f}", str(out)]
subprocess.run(cmd, check=True)

# 자막(.srt): 단계마다 그 단계 대사
cut = (ROOT / "cut-plan.md").read_text(encoding="utf-8")
orig = {m.group(1): m.group(2) for m in re.finditer(r"\[(?:원본|고침) (s\d+-\d+)\] \"([^\"]+)\"", cut)}
tts = {}
for line in (ROOT / "tts-lines.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\| (T\d)\b[^|]*\| [^|]*\| ([^|]+) \|", line)
    if m and m.group(1) not in tts:
        tts[m.group(1)] = m.group(2).strip()
def tc(ms):
    ms = max(0, int(ms)); return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
srt, n = [], 0
for k, s in enumerate(steps):
    a = aud[s["pos"]]
    txt = tts.get(a) if a and a.startswith("T") else orig.get(a)
    if not txt:
        continue
    b = (steps[k + 1]["ms"] if k + 1 < len(steps) else end) - t0
    n += 1; srt.append(f"{n}\n{tc(s['ms'] - t0)} --> {tc(b - 100)}\n{txt}\n")
out.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")
print(f"길이(녹화 기준) {length:.2f}초, 단계 {len(steps)}, 음성 조각 {len(labels)}, 자막 {n}")
