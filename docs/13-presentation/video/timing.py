# 덱 재생 길이 표: 단계마다 '오디오 길이 + 넘김 간격'(덱 규칙: 음성이 끝나면 max(0.35초, 최소 길이 - 지난 시간) 뒤 넘김)과
# 녹화 실측(steps.json), mp4 길이(ffprobe 대신 같은 ffmpeg의 Duration)를 나란히 적음. 180초를 넘으면 줄일 곳 안을 냄.
# 쓰는 법(저장소 루트에서): python3 -I docs/13-presentation/video/timing.py <ffmpeg> [--rec <녹화 폴더>] [--mp4 <영상>] [--out <표.md>]
import argparse, base64, json, re, subprocess, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GAP = 0.35
LIMIT = 180.0
SCN = {1: "1 문제 제기", 2: "2 원인", 3: "3 시장", 5: "4 해결 방법", 12: "5 오늘 만든 것", 6: "5 오늘 만든 것(흐름)",
       13: "6 시연", 11: "7 마무리"}


def media_len(ff, path):
    o = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", o).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ff")
    ap.add_argument("--rec")
    ap.add_argument("--mp4")
    ap.add_argument("--out")
    a = ap.parse_args()
    deck = (ROOT / "deck" / "index.html").read_text(encoding="utf-8")
    items = re.findall(r"\{[^{}]*\}", re.search(r"const SEQ=\[(.*?)\];", deck, re.S).group(1))
    b64 = json.loads(re.search(r"const AUDB64=(\{.*?\});", deck, re.S).group(1))
    meas = None
    if a.rec:
        st = json.loads((Path(a.rec) / "steps.json").read_text())
        ms = [x["ms"] for x in st["steps"]] + [st["endMs"]]
        meas = [(ms[k + 1] - ms[k]) / 1000 for k in range(len(st["steps"]))]
    rows, tot, cat = [], 0.0, {"원본 대사": 0.0, "새 대사 T1~T8": 0.0, "넘김 간격": 0.0, "무음(대사 없는 장면)": 0.0, "시연 컷 남는 시간": 0.0}
    with tempfile.TemporaryDirectory() as td:
        for k, it in enumerate(items):
            s = int(re.search(r"s:(\d+)", it).group(1))
            au = re.search(r"a:'([^']+)'", it)
            mn = float(re.search(r"min:(\d+)", it).group(1)) / 1000 if "min:" in it else 0.0
            if au:
                f = Path(td) / f"{au.group(1)}.mp3"
                f.write_bytes(base64.b64decode(b64[f"audio/{au.group(1)}.mp3"]))
                d = media_len(a.ff, f)
                plan = max(d + GAP, mn)
                pad = max(0.0, plan - d - GAP)
                cat["새 대사 T1~T8" if au.group(1).startswith("T") else "원본 대사"] += d
                cat["넘김 간격"] += GAP
                cat["시연 컷 남는 시간"] += pad
                rows.append((k, s, au.group(1), d, GAP, pad, plan))
            else:
                t = float(re.search(r"[{,]t:(\d+)", it).group(1)) / 1000
                cat["무음(대사 없는 장면)"] += t
                rows.append((k, s, re.search(r"n:'([^']+)'", it).group(1) if "n:'" in it else "-", 0.0, 0.0, t, t))
            tot += rows[-1][-1]
    L = ["| 단계 | 장 | 조각 | 오디오 초 | 넘김 간격 | 남는 시간(컷·무음) | 계산 초 | 녹화 실측 초 |", "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for i, (k, s, cid, d, g, pad, plan) in enumerate(rows):
        m = f"{meas[i]:.2f}" if meas and i < len(meas) else ""
        L.append(f"| p{k:02d} | {SCN.get(s, s)} | {cid} | {d:.2f} | {g:.2f} | {pad:.2f} | {plan:.2f} | {m} |")
    L.append(f"| 합계 | | | {cat['원본 대사'] + cat['새 대사 T1~T8']:.2f} | {cat['넘김 간격']:.2f} | {cat['시연 컷 남는 시간'] + cat['무음(대사 없는 장면)']:.2f} | {tot:.2f} | {sum(meas):.2f} |" if meas else
             f"| 합계 | | | {cat['원본 대사'] + cat['새 대사 T1~T8']:.2f} | {cat['넘김 간격']:.2f} | {cat['시연 컷 남는 시간'] + cat['무음(대사 없는 장면)']:.2f} | {tot:.2f} | |")
    L.append("")
    L.append("나눠 보기: " + " · ".join(f"{k} {v:.2f}초" for k, v in cat.items()))
    if a.mp4:
        L.append(f"영상 파일 길이(ffmpeg Duration): {media_len(a.ff, a.mp4):.2f}초 ({Path(a.mp4).name})")
    worst = max(tot, sum(meas) if meas else 0)
    ok = worst <= LIMIT
    L.append(f"판정: {'180초 이하' if ok else '180초 초과'} (계산 {tot:.2f}초" + (f", 녹화 {sum(meas):.2f}초" if meas else "") + ")")
    if not ok:
        over = worst - LIMIT
        L.append(f"줄일 곳 안(넘친 {over:.2f}초, 원본 장면부터 뺌):")
        cand = sorted([r for r in rows if r[2].startswith("s") and r[2] not in ("s1-0", "s11-0") and r[1] != 13], key=lambda r: -r[-1])
        acc = 0.0
        for r in cand:
            if acc >= over:
                break
            acc += r[-1]
            L.append(f"- p{r[0]:02d} {r[2]}({SCN.get(r[1], r[1])}) 빼기: -{r[-1]:.2f}초")
    txt = "\n".join(L)
    print(txt)
    if a.out:
        Path(a.out).write_text(txt + "\n", encoding="utf-8")
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
