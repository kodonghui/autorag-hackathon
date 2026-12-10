"""Precompute exact dense inputs, shared cost and 100-slot lease; retry gaps only."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from v2_prep import ROOT, READY, CHUNKS, PrepQwen, read_jsonl, report_cost, now, kst, lease, atomic_json
from g_rag_common import SafeAPIError, canonical
from qwen_quota_guard import STOP, detect

peak=active=0
peak_lock=threading.Lock()
def limits():
    path=READY/'lease-control.json'
    cfg=json.loads(path.read_text()) if path.exists() else {'total':100,'worker_max':60,'recording_reserved':2}
    return int(cfg['total']), min(int(cfg['worker_max']),max(1,int(cfg['total'])-int(cfg.get('recording_reserved',2))))

def global_rate_guard():
    control=READY/'lease-control.json'
    if not control.exists():return
    path=Path('/home/orca/work/qwen-usage/usage.jsonl')
    latest=time.time()
    with path.open('rb') as f:
        f.seek(-min(path.stat().st_size,20_000_000),2)
        lines=f.read().splitlines()[1:]
    count=total_calls=0
    recent429=0.0
    for line in lines:
        try:r=json.loads(line)
        except ValueError:continue
        at=datetime.fromisoformat(r['time']).timestamp()
        if r.get('http_status')==429:recent429=max(recent429,at)
        if latest-at<=60:
            total_calls+=1
            if r.get('http_status')==429:count+=1
    with (READY/'lease-control.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        cfg=json.loads(control.read_text())
        ratio=count/max(1,total_calls)
        threshold=int(cfg.get('limit429_per_minute',10))
        ratio_threshold=cfg.get('limit429_ratio')
        if count<=threshold and (ratio_threshold is None or ratio<=float(ratio_threshold)):
            clean=cfg.get('step_up_after_clean_minutes')
            step=cfg.get('step_up_to')
            updated=datetime.fromisoformat(cfg['updated_kst']).timestamp() if cfg.get('updated_kst') else latest
            if clean and step and int(cfg['total'])<int(step) and latest-max(recent429,updated)>=60*float(clean):
                old=int(cfg['total'])
                cfg.update(total=int(step),updated_kst=kst(now()),reason=f'PREP: no HTTP 429 for {clean} min')
                atomic_json(control,cfg)
                print('shared lease raised',old,'->',cfg['total'],'at',cfg['updated_kst'],flush=True)
            return
        prev=cfg.get('last_reduced_kst')
        if prev and latest-datetime.fromisoformat(prev).timestamp()<60:return
        old=int(cfg['total'])
        stamp=kst(now())
        cfg.update(total=max(int(cfg.get('recording_reserved',2))+1,old//2),updated_kst=stamp,last_reduced_kst=stamp,
                   reason=f'PREP: {count}/{total_calls} HTTP 429 in last 60s')
        atomic_json(control,cfg)
        print('shared lease reduced',old,'->',cfg['total'],'429',count,'at',cfg['updated_kst'],flush=True)

class OneShot(PrepQwen):
    def _request(self, endpoint, model, version, payload, target, reserve):
        global peak,active
        if target.exists():
            self._bump(model,cached_hits=1)
            return json.loads(target.read_text())['response'],True
        if STOP.exists():raise SafeAPIError('Qwen quota stop')
        raw=canonical(payload).encode()
        with lease():
            if STOP.exists():raise SafeAPIError('Qwen quota stop')
            self._reserve(reserve)
            self._bump(model,calls=1)
            start=now()
            error=None
            response=None
            try:
                with peak_lock:
                    active+=1
                    if active>peak:
                        peak=active
                        total,cap=limits()
                        atomic_json(ROOT/'PREP-embedding-peak.json',dict(peak=peak,at=kst(now()),requested=cap,lease_limit=total))
                req=urllib.request.Request(self.base+endpoint,data=raw,
                  headers={'Authorization':'Bearer '+self.key,'Content-Type':'application/json'},method='POST')
                with urllib.request.urlopen(req,timeout=120) as r:
                    response=json.load(r)
                if 'error' in response or not isinstance(response,dict):
                    raise SafeAPIError('provider error')
                usage=response.get('usage') or {}
                atomic_json(target,dict(model=model,prompt_version=version,response=response,usage=usage))
                self._bump(model,usage=usage)
                return response,False
            except urllib.error.HTTPError as ex:
                error='Qwen quota stop' if detect(ex.code,ex.read(65536),self.arm) else f'HTTP {ex.code}'
                ex.close()
                raise SafeAPIError(error) from None
            except Exception as ex:
                error=str(ex) if isinstance(ex,SafeAPIError) else type(ex).__name__
                raise SafeAPIError(error) from None
            finally:
                with peak_lock:active-=1
                self._release(reserve)
                self._event(model=model,version=version,cache_id=target.stem,cache_hit=False,
                            err=error,ms=(now()-start).total_seconds()*1000,
                            usage=response.get('usage',{}) if isinstance(response,dict) else {})

model='text-embedding-v4'
general=read_jsonl(CHUNKS)
index=ROOT/'agent-indexes-singleline'/'bm25'/'.autorag'/'minsync'/'.minsync'/'store'/'documents.lance'
raw=subprocess.check_output(['/home/orca/work/qwen-kiwi-exp/.venv/bin/python','-B','-c',
  'import lance,json,sys; print(json.dumps(lance.dataset(sys.argv[1]).to_table(columns=["path","text"]).to_pylist(),ensure_ascii=False))',str(index)])
agent=json.loads(raw)
agent.sort(key=lambda r:int(re.search(r'chunk-(\d+)\.md',r['path'])[1]))
assert len(agent)==len(general)==1428
g=OneShot('v2-prep',ROOT/'PREP')
a=OneShot('v2-prep-agent-index',ROOT/'PREP-agent-embedding')
g.emb_cache=ROOT/'cache'/'emb-v2'
a.emb_cache=ROOT/'cache'/'emb-agent-v2'
jobs=[]
for client,rows in ((g,general),(a,agent)):
    missing=list(dict.fromkeys(row['text'] for row in rows if not client._emb_key(row['text']).exists()))
    jobs += [(client,missing[i:i+10]) for i in range(0,len(missing),10)]
print('missing batches',len(jobs),flush=True)
if not jobs:
    for c in (g,a):c.trace_pool.shutdown(wait=True)
    raise SystemExit(0)
start=now()
workers=limits()[1]
def one(job):
    client,texts=job
    client.embed(texts)

pending=list(enumerate(jobs))
try:
    for attempt in range(6):
        if not pending:break
        failed=[]
        offset=0
        completed=0
        last_check=0.0
        with ThreadPoolExecutor(max_workers=500) as pool:
            futures={}
            while offset<len(pending) or futures:
                if STOP.exists():raise SafeAPIError('Qwen quota stop')
                if time.monotonic()-last_check>=10:
                    # Reserve enough headroom for every currently active request.
                    cap=min(len(pending)-offset+len(futures),limits()[1])
                    reserve_cost=cap*10*2000*.07/1_000_000
                    if float(report_cost())+reserve_cost>3:raise RuntimeError('V2 PREP budget guard')
                    global_rate_guard()
                    last_check=time.monotonic()
                workers=limits()[1]
                # Refill one slot as soon as any result returns; no batch barrier.
                while offset<len(pending) and len(futures)<workers:
                    i,job=pending[offset]
                    futures[pool.submit(one,job)]=(i,job)
                    offset+=1
                if not futures:continue
                done,_=wait(futures,timeout=2,return_when=FIRST_COMPLETED)
                for f in done:
                    i,job=futures.pop(f)
                    completed+=1
                    try:f.result()
                    except Exception as exc:
                        failed.append((i,job))
                        err=str(exc) if isinstance(exc,SafeAPIError) else type(exc).__name__
                        with (ROOT/'PREP-embedding-failures.jsonl').open('a') as log:
                            log.write(json.dumps(dict(id=i,attempt=attempt+1,error=err,at=kst(now()),
                                input_sha256=hashlib.sha256(canonical(job[1]).encode()).hexdigest()))+'\n')
                        if err=='HTTP 429':global_rate_guard()
                    if completed%10==0 or completed==len(pending):
                        print('sliding',attempt+1,completed,'/',len(pending),'cap',workers,'peak',peak,
                              'failures',len(failed),flush=True)
        pending=failed
        if pending:
            time.sleep(min(2**(attempt+1),32))
    if pending:raise RuntimeError(f'{len(pending)} unrecovered embedding batches')
finally:
    for c in (g,a):c.finish('embedding-precache-100',start)
