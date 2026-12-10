"""Precompute both exact dense input families, with shared prep budget and lease."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from v2_prep import ROOT, CHUNKS, PrepQwen, read_jsonl, report_cost, now, kst

model='text-embedding-v4'
general=read_jsonl(CHUNKS)
index=ROOT/'agent-indexes-singleline'/'bm25'/'.autorag'/'minsync'/'.minsync'/'store'/'documents.lance'
raw=subprocess.check_output(['/home/orca/work/qwen-kiwi-exp/.venv/bin/python','-B','-c',
  'import lance,json,sys; print(json.dumps(lance.dataset(sys.argv[1]).to_table(columns=["path","text"]).to_pylist(),ensure_ascii=False))',str(index)])
agent=json.loads(raw)
agent.sort(key=lambda r:int(re.search(r'chunk-(\d+)\.md',r['path'])[1]))
assert len(agent)==len(general)==1428
g=PrepQwen('v2-prep',ROOT/'PREP')
a=PrepQwen('v2-prep-agent-index',ROOT/'PREP-agent-embedding')
g.emb_cache=ROOT/'cache'/'emb-v2'
a.emb_cache=ROOT/'cache'/'emb-agent-v2'
jobs=[]
for client,rows in ((g,general),(a,agent)):
    missing=list(dict.fromkeys(row['text'] for row in rows if not client._emb_key(row['text']).exists()))
    jobs += [(client,missing[i:i+10]) for i in range(0,len(missing),10)]
print('missing batches',len(jobs),flush=True)
start=now()
demo_end=datetime(2026,12,10,17,10,tzinfo=timezone(timedelta(hours=9))).timestamp()
workers=1
def one(job):
    client,texts=job
    client.embed(texts)

try:
    n=0
    while n<len(jobs):
        if float(report_cost())>=3:raise RuntimeError('V2 PREP budget stop')
        if time.time()>=demo_end:workers=max(workers,2)
        wave=jobs[n:n+workers]
        before={c:len(read_jsonl(c.events_path)) if c.events_path.exists() else 0 for c in (g,a)}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fs=[pool.submit(one,job) for job in wave]
            for f in as_completed(fs):f.result()
        n+=len(wave)
        limited=False
        for c in (g,a):
            events=read_jsonl(c.events_path)[before[c]:] if c.events_path.exists() else []
            limited |= any(r.get('err')=='HTTP 429' for r in events)
        print('embedded batches',n,'/',len(jobs),'concurrency',workers,'429',limited,flush=True)
        if limited:
            workers=max(1,workers//2)
            time.sleep(2)
        elif time.time()>=demo_end:
            workers=min(16,workers*2)
finally:
    for c in (g,a):c.finish('embedding-precache',start)
