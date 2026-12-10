"""Compose the approved 48 s SCENE-006 from verified, actual recordings only."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

FPS=30
EXPECTED=[7,9,5,9,12,6]

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda:f.read(1024*1024),b""):h.update(buf)
    return h.hexdigest()

def run(planfile,out,ffmpeg,ffprobe):
    plan=json.loads(planfile.read_text())
    cuts=plan["cuts"]
    assert [c["seconds"] for c in cuts]==EXPECTED
    out.mkdir(parents=True,exist_ok=True)
    cue=0;manifest=[]
    for index,cut in enumerate(cuts,1):
        segments=cut["segments"]
        assert abs(sum(s["seconds"] for s in segments)-cut["seconds"])<1e-6
        cmd=[ffmpeg,"-y","-hide_banner","-loglevel","error"]
        filters=[];sources=[]
        for i,s in enumerate(segments):
            source=Path(s["source"]).resolve()
            assert source.is_file() and source.suffix in (".webm",".mp4")
            cmd+=["-ss",str(s["start"]),"-t",str(s["seconds"]+.2),"-i",str(source)]
            ops=[]
            if s.get("crop"):
                w,h,x,y=s["crop"]
                assert w/h==16/9 and min(x,y)>=0 and x+w<=1920 and y+h<=1080
                ops+=["crop=%d:%d:%d:%d"%(w,h,x,y),"scale=1920:1080:flags=lanczos"]
            ops += ["fps=30","format=yuv420p","setsar=1","trim=duration="+str(s["seconds"]),"setpts=PTS-STARTPTS"]
            filters.append(f"[{i}:v]"+",".join(ops)+f"[v{i}]")
            sources.append({**s,"sha256":sha256(source)})
        if len(segments)>1:
            filters.append("".join(f"[v{i}]" for i in range(len(segments)))+f"concat=n={len(segments)}:v=1:a=0[out]")
            mapping="[out]"
        else:mapping="[v0]"
        dst=out/f"cut{index:02d}.mp4"
        cmd+=["-filter_complex",";".join(filters),"-map",mapping,"-frames:v",str(int(cut["seconds"]*FPS)),"-an",
              "-c:v","libx264","-profile:v","high","-preset","fast","-crf","20","-movflags","+faststart",str(dst)]
        subprocess.run(cmd,check=True)
        dur=float(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(dst)],text=True))
        assert abs(dur-cut["seconds"])<.04,(index,dur,cut["seconds"])
        manifest.append({"cut":index,"start":cue,"seconds":cut["seconds"],"label":cut["label"],"segments":sources,"encodedSha256":sha256(dst)})
        cue+=cut["seconds"]
    lst=out/"concat.txt"
    lst.write_text("".join("file '"+str((out/f"cut{i:02d}.mp4").resolve())+"'\n" for i in range(1,7)))
    final=out/"demo.mp4"
    subprocess.run([ffmpeg,"-y","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(lst),"-c","copy","-movflags","+faststart",str(final)],check=True)
    (out/"demo-manifest.json").write_text(json.dumps({"scene":"SCENE-006","duration":48,"fps":FPS,"width":1920,"height":1080,
        "audio":False,"sourceRevision":plan.get("sourceRevision"),"cuts":manifest,"sha256":sha256(final)},ensure_ascii=False,indent=2))
    print(final)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("plan",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--ffmpeg",default="ffmpeg");p.add_argument("--ffprobe",default="ffprobe");a=p.parse_args()
    run(a.plan,a.output,a.ffmpeg,a.ffprobe)
