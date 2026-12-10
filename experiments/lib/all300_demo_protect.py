"""Temporary CPU affinity reduction for the two owned sparse index jobs."""
from pathlib import Path
import datetime as dt,os,json,time
P=Path('/home/orca/work/qwen-exp')
O=P/'results'/'ALL300'
KST=dt.timezone(dt.timedelta(hours=9))
start=dt.datetime(2026,12,10,16,32,tzinfo=KST).timestamp()
end=dt.datetime(2026,12,10,17,10,tzinfo=KST).timestamp()
original={}
def record(**fields):
    with (O/'demo-index-affinity.jsonl').open('a') as f:f.write(json.dumps({'at':dt.datetime.now(KST).isoformat(),**fields})+'\n')
def ident(tid):
    text=Path(f'/proc/{tid}/stat').read_text()
    return text.rsplit(')',1)[1].split()[19] # starttime field 22
def tree(root):
    found={root}; pending=[root]
    while pending:
        p=pending.pop()
        try:
            children=Path(f'/proc/{p}/task/{p}/children').read_text().split()
            for child in map(int,children):
                if child not in found:found.add(child);pending.append(child)
        except OSError:pass
    return found
while time.time()<start:time.sleep(min(10,start-time.time()))
try:
    while time.time()<end:
        for i,x in enumerate('XK'):
            ws=P/'ws'/f'K{x}-SB'
            try:
                progress=json.loads((ws/'.autorag/refresh-progress.json').read_text())
                pid=int(progress['pid'])
                if progress['state']!='running':continue
                cmd=Path(f'/proc/{pid}/cmdline').read_bytes()
                if b'index_cfg.ts' not in cmd or str(ws).encode() not in cmd:continue
                root_key=(pid,ident(pid))
                root_aff=original.get(root_key,set(os.sched_getaffinity(pid)))
                cpus=sorted(root_aff); limited=set(cpus[i*2:i*2+2] or cpus[:2])
                for proc in tree(pid):
                    for t in Path(f'/proc/{proc}/task').iterdir():
                        tid=int(t.name)
                        try:
                            key=(tid,ident(tid))
                            if key not in original:original[key]=set(root_aff)
                            current=set(os.sched_getaffinity(tid))
                            if current!=limited:
                                os.sched_setaffinity(tid,limited)
                                record(event='limited',arm=f'R0-{x}',tid=tid,cpus=sorted(limited))
                        except (OSError,ProcessLookupError):pass
            except (OSError,ValueError,KeyError):pass
        time.sleep(15)
finally:
    for (tid,started),cpus in original.items():
        try:
            if ident(tid)==started:
                os.sched_setaffinity(tid,cpus)
                record(event='restored',tid=tid,cpus=sorted(cpus))
        except (OSError,ProcessLookupError):pass
