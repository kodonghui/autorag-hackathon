"""Precompute exact dense inputs, shared cost and 100-slot lease; retry gaps only."""
from concurrent.futures import ThreadPoolExecutor, as_completed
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
        while offset<len(pending):
            if STOP.exists():raise SafeAPIError('Qwen quota stop')
            workers=min(workers,limits()[1])
            # A full 100 x 10 x 2000-byte-token upper-bound wave costs < $0.14.
            if float(report_cost())>2.85:raise RuntimeError('V2 PREP budget guard')
            wave=pending[offset:offset+workers]
            errors=[]
            with ThreadPoolExecutor(max_workers=workers) as pool:
                fs={pool.submit(one,job):(i,job) for i,job in wave}
                for f in as_completed(fs):
                    i,job=fs[f]
                    try:f.result()
                    except Exception as exc:
                        failed.append((i,job))
                        err=str(exc) if isinstance(exc,SafeAPIError) else type(exc).__name__
                        errors.append(err)
                        with (ROOT/'PREP-embedding-failures.jsonl').open('a') as log:
                            log.write(json.dumps(dict(id=i,attempt=attempt+1,error=err,at=kst(now()),
                                input_sha256=hashlib.sha256(canonical(job[1]).encode()).hexdigest()))+'\n')
            offset+=len(wave)
            limited=errors.count('HTTP 429')
            print('wave',attempt+1,offset,'/',len(pending),'workers',workers,'peak',peak,
                  'failures',len(errors),'429',limited,flush=True)
            if STOP.exists():raise SafeAPIError('Qwen quota stop')
            if limited>=max(3,len(wave)//10):
                workers=max(1,workers//2)
        pending=failed
        if pending:
            time.sleep(min(2**(attempt+1),32))
    if pending:raise RuntimeError(f'{len(pending)} unrecovered embedding batches')
finally:
    for c in (g,a):c.finish('embedding-precache-100',start)
