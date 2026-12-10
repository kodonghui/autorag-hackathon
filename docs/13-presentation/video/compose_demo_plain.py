# 6장 시연 영상(deck/media/demo.mp4)을 실제 서비스 녹화(webm)에서 '화면 그대로' 만듦: 확대·자르기(crop)·패닝 없이 대기 구간만 잘라 이어 붙임.
# 동희님 16:51 "시연 영상 확대 같은 거 하지 말고 그냥 하라고". 컷 길이는 덱(CUT13)과 같은 7/9/5/9/12/6초.
# 쓰는 법(저장소 루트에서): python3 -I docs/13-presentation/video/compose_demo_plain.py <계획.json> <ffmpeg> <출력 폴더>
#   계획: {"sourceRevision": "...", "cuts": [{"label": "...", "seconds": 7, "segments": [{"source": "<webm>", "start": 1.2, "seconds": 5.1}, ...]}, ...]}
#   결과: <출력 폴더>/demo.mp4(1920×1080 30fps H.264 High, 무음, faststart), demo-cues.json(컷 시작·길이·라벨·원본 구간·sha256)
import hashlib, json, re, subprocess, sys
from pathlib import Path

FPS = 30
EXPECTED = [7, 9, 5, 9, 12, 6]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def duration(ff, p):
    o = subprocess.run([ff, "-hide_banner", "-i", str(p)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", o).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def main(planfile, ff, out):
    plan = json.loads(Path(planfile).read_text(encoding="utf-8"))
    cuts = plan["cuts"]
    assert [c["seconds"] for c in cuts] == EXPECTED, [c["seconds"] for c in cuts]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmd, filters, labels, cues, n, at = [ff, "-y", "-hide_banner", "-loglevel", "error"], [], [], [], 0, 0.0
    for c in cuts:
        assert abs(sum(s["seconds"] for s in c["segments"]) - c["seconds"]) < 1e-6, c["label"]
        segs = []
        for s in c["segments"]:
            assert not s.get("crop") and not s.get("zoom"), "확대·자르기 금지"
            src = Path(s["source"]).resolve()
            assert src.is_file() and src.suffix in (".webm", ".mp4"), src
            cmd += ["-ss", str(s["start"]), "-t", str(s["seconds"] + 0.2), "-i", str(src)]
            filters.append(f"[{n}:v]fps={FPS},scale=1920:1080:flags=lanczos,format=yuv420p,setsar=1,"
                           f"trim=duration={s['seconds']},setpts=PTS-STARTPTS[v{n}]")
            labels.append(f"[v{n}]")
            segs.append({"source": src.name, "folder": src.parent.parent.name if src.parent.name == "raw" else src.parent.name,
                         "start": s["start"], "seconds": s["seconds"], "sha256": sha256(src)})
            n += 1
        cues.append({"cut": len(cues) + 1, "start": at, "seconds": c["seconds"], "label": c["label"], "segments": segs})
        at += c["seconds"]
    filters.append("".join(labels) + f"concat=n={n}:v=1:a=0[out]")
    mp4 = out / "demo.mp4"
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-frames:v", str(int(sum(EXPECTED) * FPS)), "-an",
            "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(mp4)]
    subprocess.run(cmd, check=True)
    d = duration(ff, mp4)
    assert abs(d - sum(EXPECTED)) < 0.05, d
    (out / "demo-cues.json").write_text(json.dumps({
        "scene": "SCENE-006", "duration": sum(EXPECTED), "fps": FPS, "width": 1920, "height": 1080, "audio": False,
        "zoom": False, "sourceRevision": plan.get("sourceRevision"), "cuts": cues, "sha256": sha256(mp4)},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{mp4} {d:.2f}초")


if __name__ == "__main__":
    main(*sys.argv[1:4])
