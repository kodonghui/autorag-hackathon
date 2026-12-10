"""V2 standard RAG evaluation. Immutable test settings and isolated caches."""
import argparse
from array import array
import collections
import concurrent.futures as cf
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import random
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error

from g_rag_common import (DATASET, GEN_MODEL, JUDGE_MODEL, canonical, atomic_json,
                          read_jsonl, write_jsonl, gold_files, gen_messages, sha256_file, now, kst, GEN_SYSTEM)
from g2_bm25 import BM25, tokenize
from qwen_quota_guard import STOP, detect
from all300_aggregate import wilson, mcnemar

ROOT = Path('/home/orca/work/qwen-exp/results/V2')
READY = ROOT/'_ready'
USAGE = Path('/home/orca/work/qwen-usage')
sys.path.insert(0,str(USAGE))
from report import calculate_cost
PRICES = json.loads((USAGE/'prices.json').read_text())
CALLERS = {'exp:v2-gen','exp:V2-GEN-judge'}
PROXY = 'http://127.0.0.1:18765/exp:v2-gen/v1'
LIMIT = 8.0
LOCK = threading.Lock()
BUDGET_LOCK = threading.Lock()
BUDGET_SNAPSHOT = (0.,0.,0,0)
RATE_LOCK = threading.Lock()
RATE_EPOCH = 0
CALL_LOG = ROOT/'GEN-calls.jsonl'
EVENT_LOG = ROOT/'GEN-events.jsonl'
SLOTS = Path('/home/orca/work/qwen-exp/agent-demo-slots')
LEASE_TOTAL=100
WORKERS=40
LEASE_CONTROL=READY/'lease-control.json'
GEN_LEASE_LOCK=READY/'lease-GEN.lock'
CELLS={1:('bm25',),2:('embedding',),3:('kure',),4:('bm25','embedding'),
       5:('bm25','embedding','rerank'),6:('bm25-kiwi',),
       14:('bm25','kg-table'),15:('bm25','kg-graph')}

def check_budget():
    global BUDGET_SNAPSHOT
    if STOP.exists():
        raise RuntimeError('Qwen quota stop')
    # Exact same price calculation as report.py, restricted to the assigned callers.
    with BUDGET_LOCK:
        if time.monotonic()-BUDGET_SNAPSHOT[0]>=1:
            cost=0.; jc=jt=0; rate_errors=0; latest_429=None
            cutoff=now()-dt.timedelta(minutes=1)
            with (USAGE/'usage.jsonl').open() as f:
                for line in f:
                    try: r=json.loads(line)
                    except ValueError: continue
                    if r.get('http_status')==429:
                        try:
                            at=dt.datetime.fromisoformat(r['time'])
                            rate_errors+=at>=cutoff
                            if latest_429 is None or at>latest_429:latest_429=at
                        except (ValueError,KeyError):pass
                    if r.get('caller') not in CALLERS: continue
                    c,_=calculate_cost(r,PRICES)
                    cost+=float(c or 0)
                    if r.get('model')==JUDGE_MODEL and type(r.get('input_tokens')) is int:
                        jc+=1; jt+=r['input_tokens']
            BUDGET_SNAPSHOT=(time.monotonic(),cost,jc,jt)
            maybe_reduce_shared(rate_errors,latest_429)
        _,cost,jc,jt=BUDGET_SNAPSHOT
    if cost>=LIMIT: raise RuntimeError('assigned caller cost cap')
    if jc>=10 and jt/jc>1000: raise RuntimeError('JUDGE-v2 average input exceeds 1000')
    return cost

def lease_control():
    if LEASE_CONTROL.exists(): return json.loads(LEASE_CONTROL.read_text())
    return {'total':100,'recording_reserved':2,'worker_max':60,'limit429_per_minute':10}

def send_status(subject,body):
    target=ROOT/'GEN-status-target.json'
    if target.exists():
        ident=json.loads(target.read_text())
        subprocess.run(['orca','orchestration','send','--from',ident['session'],
            '--type','status','--subject',subject,'--body',body,
            '--task-id',ident['task'],'--dispatch-id',ident['dispatch']],check=False)

def maybe_reduce_shared(rate_errors,latest_429):
    if not LEASE_CONTROL.exists():return
    change=None
    with (READY/'lease-control.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        d=lease_control()
        threshold=d.get('limit429_per_minute',10)
        last=d.get('last_reduced_kst') or (d.get('updated_kst') if '429' in str(d.get('reason','')) else None)
        old=int(d['total'])
        if rate_errors>threshold:
            if last and (now()-dt.datetime.fromisoformat(last)).total_seconds()<60:return
            new=max(int(d['recording_reserved'])+1,old//2)
            if new>=old:return
        else:
            step=d.get('step_up_to')
            minutes=d.get('step_up_after_clean_minutes')
            if old!=100 or not step or not minutes:return
            cut=now()-dt.timedelta(minutes=minutes)
            updated=dt.datetime.fromisoformat(d['updated_kst'])
            if updated>cut or (latest_429 is not None and latest_429>cut):return
            new=int(step)
        stamp=kst(now())
        d.update(total=new,updated_kst=stamp,reason=f'GEN shared relay 429 count={rate_errors}/minute')
        if new<old:d['last_reduced_kst']=stamp
        atomic_json(LEASE_CONTROL,d)
        change=(stamp,old,new)
    if change:
        stamp,old,new=change
        send_status('V2 공용 lease 조정',f'{stamp} 429 {rate_errors}건/분, total {old}→{new}. 녹화 2개, 성공 캐시 유지.')

def lease_active():
    return not (READY/'lease-released').exists()

def note_429():
    global RATE_EPOCH
    with RATE_LOCK: RATE_EPOCH+=1

class AdaptiveWindow:
    """Grow only past a stable success wave; halve and exponentially cool on 429."""
    def __init__(self,workers):
        self.limit=WORKERS
        self.epoch=RATE_EPOCH
        self.successes=0
        self.cooldown=0.
        self.backoff=1.
    def current(self):
        if RATE_EPOCH-self.epoch>=5:
            self.epoch=RATE_EPOCH
            self.limit=max(2,self.limit//2)
            self.successes=0
            self.cooldown=time.monotonic()+self.backoff
            self.backoff=min(60,self.backoff*2)
            print('429 wave: reduce concurrency to',self.limit,flush=True)
            send_status('V2 GEN 429 감속',f'{kst(now())} GEN 429 누적파동, 동시 호출 상한 {self.limit}로 감속. 실패분만 백오프 재시도.')
        if time.monotonic()>=self.cooldown and self.successes>=2*self.limit:
            self.limit=min(WORKERS,self.limit*2)
            self.successes=0
            self.backoff=1.
        return self.limit

@contextlib.contextmanager
def lease():
    SLOTS.mkdir(exist_ok=True,mode=0o700)
    slot=None
    while slot is None and lease_active():
        if STOP.exists(): raise RuntimeError('Qwen quota stop')
        with GEN_LEASE_LOCK.open('a') as gate:
            fcntl.flock(gate,fcntl.LOCK_EX)
            control=lease_control()
            current=0
            for p in SLOTS.iterdir():
                try:
                    meta=json.loads(p.read_text())
                    current+=meta.get('worker')=='GEN'
                except (ValueError,OSError): pass
            maximum=min(int(control['worker_max']),40 if control.get('agent_priority') else WORKERS)
            if current<maximum:
                for i in range(int(control['recording_reserved']),int(control['total'])):
                    path=SLOTS/str(i)
                    try:
                        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                    except FileExistsError: continue
                    with os.fdopen(fd,'w') as f: json.dump({'pid':os.getpid(),'at':kst(now()),'worker':'GEN','caller':'exp:v2-gen'},f)
                    slot=path
                    with LOCK,(ROOT/'agent-demo-slot-events.jsonl').open('a') as f:
                        f.write(canonical({'event':'acquire','slot':i,'pid':os.getpid(),'caller':'exp:v2-gen','at':kst(now())})+'\n')
                    break
        if slot is None: time.sleep(.3)
    try: yield slot
    finally:
        if slot is not None:
            with LOCK,(ROOT/'agent-demo-slot-events.jsonl').open('a') as f:
                f.write(canonical({'event':'release','slot':int(slot.name),'pid':os.getpid(),'caller':'exp:v2-gen','at':kst(now())})+'\n')
            slot.unlink()

def api(cell,qid,version,endpoint,payload):
    key=hashlib.sha256(canonical([cell,qid,payload,version]).encode()).hexdigest()
    path=ROOT/str(cell)/'cache'/f'{key}.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.exists(): return json.loads(path.read_text()),True
        return api_uncached(cell,qid,version,endpoint,payload,path,key)

def api_uncached(cell,qid,version,endpoint,payload,path,key):
    for a in range(1):
        check_budget()
        started=time.monotonic()
        try:
            with lease():
                check_budget()
                req=urllib.request.Request(PROXY+endpoint,data=canonical(payload).encode(),headers={
                    'Authorization':'Bearer '+os.environ['QWEN_API_KEY'],'Content-Type':'application/json'})
                with urllib.request.urlopen(req,timeout=120) as resp: result=json.load(resp)
            if 'error' in result:
                if detect(200,canonical(result['error']),'v2-gen'): raise RuntimeError('Qwen quota stop')
                raise RuntimeError('provider error')
            atomic_json(path,result)
            with LOCK,CALL_LOG.open('a') as f:
                f.write(canonical(dict(cell=cell,id=qid,version=version,model=payload['model'],
                    usage=result.get('usage',{}),seconds=time.monotonic()-started,cache_key=key))+'\n')
            return result,False
        except urllib.error.HTTPError as e:
            if detect(e.code,e.read(65536),'v2-gen'): raise RuntimeError('Qwen quota stop') from None
            if e.code==429: note_429()
            raise RuntimeError(f'HTTP {e.code}') from None
        except (urllib.error.URLError,TimeoutError):
            raise RuntimeError('connection failure') from None

def bm25_load(name,chunks):
    meta=json.loads((READY/f'index-{name}.done').read_text())
    assert meta['chunks_sha256']==sha256_file(ROOT/'chunks.jsonl')
    path=Path(meta['path']); assert meta['sha256']==sha256_file(path)
    data=json.loads(path.read_text())
    model=BM25.__new__(BM25)
    model.chunks=chunks
    model.__dict__.update(data)
    if name=='bm25-kiwi':
        from g2k_bm25 import KiwiTokenizer
        model.tokenize=KiwiTokenizer()
    else: model.tokenize=tokenize
    return model

def rank(scores): return sorted(range(len(scores)),key=lambda i:(-scores[i],i))

def rrf(rankings,k=60):
    scores=collections.defaultdict(float)
    for rows in rankings:
        for pos,i in enumerate(rows,1): scores[i]+=1/(k+pos)
    return sorted(scores,key=lambda i:(-scores[i],i))

def dense_load(chunks,questions):
    meta=json.loads((READY/'index-embedding.done').read_text())
    assert meta['chunks_sha256']==sha256_file(ROOT/'chunks.jsonl')
    path=Path(meta['path']); assert meta['sha256']==sha256_file(path)
    dim=meta['dimensions']; flat=array('f')
    with path.open('rb') as f: flat.fromfile(f,len(chunks)*dim)
    vectors=[flat[i:i+dim] for i in range(0,len(flat),dim)]
    norms=[math.sqrt(math.sumprod(v,v)) for v in vectors]
    out={}
    # Shared query vector/result from cell 2 reused by cells 4/5;
    # the common embedding's raw result cache is keyed by the same model/input.
    for i in range(0,len(questions),10):
        qs=questions[i:i+10]
        result,_=api(2,'+'.join(q['id'] for q in qs),'EMB-v2','/embeddings',
              dict(model='text-embedding-v4',input=[q['question'] for q in qs],dimensions=dim))
        for item,q in zip(sorted(result['data'],key=lambda r:r['index']),qs):
            v=item['embedding']; assert len(v)==dim
            norm=math.sqrt(math.sumprod(v,v))
            out[q['id']]=rank([math.sumprod(x,v)/(n*norm) for x,n in zip(vectors,norms)])[:50]
    return lambda q:out[q['id']]

def kure_load(chunks):
    meta=json.loads((READY/'index-kure.done').read_text())
    assert meta['chunks_sha256']==sha256_file(ROOT/'chunks.jsonl')
    path=Path(meta['path'])
    if meta.get('sha256'): assert sha256_file(path)==meta['sha256']
    rows=read_jsonl(path)
    assert len(rows)==len(chunks)
    indexes={}
    for r in rows:
        assert isinstance(r['id'],int) and r['id']==chunks[r['id']]['id']
        assert len(r['indices'])==len(r['values']) and len(set(r['indices']))==len(r['indices'])
        assert all(math.isfinite(v) for v in r['values'])
        indexes[r['id']]=dict(zip(r['indices'],r['values']))
    assert len(indexes)==len(chunks)
    def retrieve_kure(q):
        payload={'inputs':[meta['query_prefix']+q['question']]}
        key=hashlib.sha256(canonical([3,q['id'],payload,'KURE-Sparse-nano','KURE-v2']).encode()).hexdigest()
        cache=ROOT/'3'/'cache'/f'{key}.json'
        if cache.exists(): output=json.loads(cache.read_text())
        else:
            req=urllib.request.Request(meta['query_endpoint'],data=canonical(payload).encode(),
                    headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=120) as response: output=json.load(response)
            atomic_json(cache,output)
        query={v['index']:v['value'] for v in output[0]}
        scores=[sum(indexes[i].get(t,0.)*v for t,v in query.items()) for i in range(len(chunks))]
        return rank(scores)[:50]
    return retrieve_kure

def retrieve(cell,q,chunks,models):
    t=time.monotonic(); ranks=[]
    for name in CELLS[cell]:
        if name.startswith('bm25'):
            ranks.append(rank(models[name].score(q['question']))[:50])
        elif name in ('embedding','kure'):
            ranks.append(models[name](q))
    for name in ('kg-table','kg-graph'):
        if name in CELLS[cell]:
            ranks.append(models[name].search(q['question'],limit=50))
    selected=rrf(ranks) if len(ranks)>1 else ranks[0]
    if 'rerank' in CELLS[cell]:
        cand=selected[:25]
        obj,cache=api(cell,q['id'],'RERANK-v2','/reranks',dict(model='qwen3-rerank',
                       query=q['question'],documents=[chunks[i]['text'] for i in cand]))
        selected=[cand[x['index']] for x in sorted(obj['results'],key=lambda x:(-x['relevance_score'],x['index']))]
    extra=[]
    ids=selected[:5]; docs=list(dict.fromkeys(chunks[i]['doc'] for i in ids))
    gold=gold_files(q)
    return dict(id=q['id'],split=q['split'],type=q['type'],gold=gold,docs=docs,
                hit=len(set(docs)&set(gold)),need=len(gold),chunk_ids=ids,knowledge=extra,
                ms=(time.monotonic()-t)*1000)

def generate(cell,q,row,chunks):
    selected=[chunks[i] for i in row['chunk_ids']]
    # Knowledge joins will be explicit in the frozen retrieval record, not hidden in the prompt.
    selected+=row['knowledge']
    result,cached=api(cell,q['id'],'GEN-v1','/chat/completions',
        dict(model=GEN_MODEL,messages=gen_messages(q['question'],selected),temperature=0,enable_thinking=False))
    answer=result['choices'][0]['message']['content']
    assert isinstance(answer,str) and answer.strip()
    return dict(id=q['id'],split=q['split'],type=q['type'],answer=answer,
                usage=result.get('usage',{}),cache_hit=cached)

def judge(cell,q,row):
    check_budget()
    os.environ['JUDGE_PROXY_CALLER']='exp:V2-GEN-judge'
    import judge_v2
    # Do not append to the old ALL300 files; use the same frozen evaluator
    # and per-cell cache in our V2 result tree.
    judge_v2.OUT=ROOT/str(cell)/'judge-cache'
    judge_v2.IN=ROOT
    judge_v2.OUT.mkdir(exist_ok=True)
    result=judge_v2.judge_answer(q,row['answer'],arm=f'V2-GEN-{cell}')
    if result.get('judge_err'): raise RuntimeError('judge failed: '+str(result['judge_err']))
    return {**result,'id':q['id'],'split':q['split'],'type':q['type']}

def append_phase(cell,phase,questions,fun,workers):
    path=ROOT/str(cell)/(phase+'.jsonl')
    existing=read_jsonl(path) if path.exists() else []
    seen={r['id'] for r in existing}
    assert len(seen)==len(existing)
    missing=[q for q in questions if q['id'] not in seen]
    if not missing: return
    adaptive=AdaptiveWindow(workers)
    # Retrieval-only local work need not aggressively compete with API workloads.
    dynamic=phase in ('generated','judged') or (phase=='retrieval' and cell==5)
    fail_path=ROOT/str(cell)/(phase+'-failures.jsonl')
    for attempt in range(4):
        if not missing:break
        if attempt:time.sleep(min(30,2**attempt)+random.random())
        failures=[]
        with path.open('a') as f,cf.ThreadPoolExecutor(max_workers=WORKERS if dynamic else workers) as pool:
            queue=iter(missing); active={}
            def submit():
                q=next(queue,None)
                if q is not None: active[pool.submit(fun,q)]=q
                return q is not None
            def refill():
                limit=adaptive.current() if dynamic else workers
                while len(active)<limit and submit(): pass
            refill()
            while active:
                done,_=cf.wait(active,return_when=cf.FIRST_COMPLETED)
                for future in done:
                    q=active.pop(future)
                    try:row=future.result()
                    except Exception as exc:
                        check_budget()
                        failures.append(q)
                        with fail_path.open('a') as err:
                            err.write(canonical({'id':q['id'],'split':q['split'],'round':attempt+1,'error':str(exc),'at':kst(now())})+'\n')
                        continue
                    f.write(canonical(row)+'\n'); f.flush()
                    seen.add(row['id'])
                    adaptive.successes+=1
                    if len(seen)%25==0: print(cell,phase,len(seen),'/300',flush=True)
                refill()
        missing=failures
        if failures:
            send_status('V2 GEN 오류 재시도',f'{kst(now())} #{cell} {phase} {attempt+1}회차 {len(failures)}건 실패, 성공 결과 보존하고 실패 ID만 백오프 재시도.')
    if missing: raise RuntimeError(f'{len(missing)} IDs remain after four passes')
    with EVENT_LOG.open('a') as event:
        event.write(canonical({'timestamp':kst(now()),'activity':'progress_recorded','actor':'worker',
            'target_id':f'V2-GEN-{cell}','evidence':str(path),'result':f'{phase}: {len(seen)}/300 IDs stored',
            'version':sha256_file(path)})+'\n')

def vectors(retrieval,judged):
    return {'hit_all':{r['id']:r['hit']==r['need'] for r in retrieval if r['need']},
            'hit_any':{r['id']:r['hit']>0 for r in retrieval if r['need']},
            'value':{r['id']:r['value']=='correct' for r in judged},
            'value_and_reason':{r['id']:r['value']=='correct' and r['reason']=='correct'
                                for r in judged if r['reason']!='na'}}

def metric(v):
    n=len(v); k=sum(v.values())
    return dict(k=k,n=n,rate=k/n if n else None,ci95=wilson(k,n))

def summarize(cell):
    d=ROOT/str(cell)
    def get(name): return read_jsonl(d/(name+'.jsonl')) if (d/(name+'.jsonl')).exists() else []
    r,j,g=get('retrieval'),get('judged'),get('generated')
    f=json.loads((d/'freeze.json').read_text())
    results={}
    for split in ('dev','test','all'):
        rr=[x for x in r if split=='all' or x['split']==split]
        jj=[x for x in j if split=='all' or x['split']==split]
        v=vectors(rr,jj)
        metrics={k:metric(a) for k,a in v.items()}
        if cell!=1 and (ROOT/'1'/'judged.jsonl').exists():
            base=vectors(*[[x for x in read_jsonl(ROOT/'1'/name) if split=='all' or x['split']==split]
                for name in ('retrieval.jsonl','judged.jsonl')])
            metrics['mcnemar_vs_1']={k:mcnemar(a,base[k]) for k,a in v.items()}
        results[split]=metrics
    costs=0.
    if CALL_LOG.exists():
        for x in read_jsonl(CALL_LOG):
            if x['cell']!=cell: continue
            u=x['usage']; c,_=calculate_cost(dict(model=x['model'],input_tokens=u.get('prompt_tokens',u.get('total_tokens')),
                 output_tokens=u.get('completion_tokens',0),thinking=False),PRICES)
            costs+=float(c or 0)
    for x in j:
        if x.get('judge_cache_hit'):continue
        u=x.get('judge_usage') or {}
        c,_=calculate_cost(dict(model=JUDGE_MODEL,input_tokens=u.get('prompt_tokens'),output_tokens=u.get('completion_tokens'),thinking=False),PRICES)
        costs+=float(c or 0)
    start=dt.datetime.fromtimestamp((d/'freeze.json').stat().st_mtime,dt.timezone.utc)
    complete=len(r)==len(g)==len(j)==300
    previous=json.loads((d/'summary.json').read_text()) if (d/'summary.json').exists() else {}
    finish=dt.datetime.fromisoformat(previous['completed_kst']) if previous.get('completed_kst') else now()
    summary=dict(cell=cell,components=CELLS[cell],retrieved=len(r),generated=len(g),judged=len(j),
                 complete=complete,metrics=results,estimated_usd_list=costs,
                 freeze=f,updated_kst=kst(now()),started_kst=kst(start),
                 completed_kst=kst(finish) if complete else None,
                 wall_seconds=(finish-start).total_seconds())
    atomic_json(d/'summary.json',summary)
    if complete and not previous.get('complete'):
        m=results['all']
        def show(k):
            x=m[k]
            return f'{x["k"]}/{x["n"]}({100*x["rate"]:.1f}%)' if x["n"] else '—'
        send_status(f'V2 GEN #{cell} 완료',
            f'V2 GEN #{cell} 300/300 완료: hit@5 다 {show("hit_all")}, 하나라도 {show("hit_any")}, 값 {show("value")}, 이유까지 {show("value_and_reason")}; 정가 추정 USD {costs:.4f}, summary.json 저장.')
    return summary

def main():
    p=argparse.ArgumentParser(); p.add_argument('cell',type=int,choices=CELLS);p.add_argument('phase',choices=['retrieve','generate','judge','summary']);p.add_argument('split',choices=['dev','test','all'],default='all',nargs='?');p.add_argument('--workers',type=int,default=2)
    a=p.parse_args(); cell=a.cell; d=ROOT/str(cell); d.mkdir(exist_ok=True)
    files=[DATASET/f'golden-{s}.jsonl' for s in ('dev','test')]
    qs=[q for f in files for q in read_jsonl(f)]; assert len(qs)==300 and len({q['id'] for q in qs})==300
    freeze=dict(cell=cell,components=CELLS[cell],chunks_sha256=sha256_file(ROOT/'chunks.jsonl'),
                dataset={str(p):sha256_file(p) for p in files},top_k=5,rrf_k=60,rerank_candidates=25,
                gen_model=GEN_MODEL,gen_version='GEN-v1',judge_model=JUDGE_MODEL,judge_version='JUDGE-v2.4',temperature=0)
    if cell not in (1,6):
        freeze['candidate_depth']=50
        freeze['knowledge_join']='RRF over shared source chunk IDs, outside Agent' if cell in (14,15) else None
    freeze=json.loads(canonical(freeze))
    fp=d/'freeze.json'
    if fp.exists(): assert json.loads(fp.read_text())==freeze
    else: atomic_json(fp,freeze)
    qs=[q for q in qs if a.split=='all' or q['split']==a.split]
    chunks=read_jsonl(ROOT/'chunks.jsonl')
    assert all(c['id']==i for i,c in enumerate(chunks))
    if a.phase=='retrieve':
        models={name:bm25_load(name,chunks) for name in CELLS[cell] if name.startswith('bm25')}
        if 'embedding' in CELLS[cell]: models['embedding']=dense_load(chunks,qs)
        if 'kure' in CELLS[cell]: models['kure']=kure_load(chunks)
        if 'kg-table' in CELLS[cell]:
            from v2_kg import KnowledgeTable
            models['kg-table']=KnowledgeTable()
        if 'kg-graph' in CELLS[cell]:
            from v2_kg import KnowledgeGraph
            models['kg-graph']=KnowledgeGraph()
        append_phase(cell,'retrieval',qs,lambda q:retrieve(cell,q,chunks,models),a.workers)
    elif a.phase=='generate':
        prompts=json.loads((ROOT/'GEN-prompt-freeze.json').read_text())
        assert prompts['gen_system_sha256']==hashlib.sha256(GEN_SYSTEM.encode()).hexdigest()
        rows={r['id']:r for r in read_jsonl(d/'retrieval.jsonl')}
        append_phase(cell,'generated',qs,lambda q:generate(cell,q,rows[q['id']],chunks),a.workers)
    elif a.phase=='judge':
        os.environ['JUDGE_PROXY_CALLER']='exp:V2-GEN-judge'
        os.environ['JUDGE_DEMO_TOTAL']=str(lease_control()['total'])
        os.environ['JUDGE_MAX_WORKERS']=str(WORKERS)
        import judge_v2
        if hasattr(judge_v2,'ADAPT'):judge_v2.ADAPT.limit=WORKERS
        def judge_slot():
            manager=lease()
            try:manager.__enter__()
            except RuntimeError:return None
            return manager
        def judge_release(manager):
            if manager is not None:manager.__exit__(None,None,None)
        judge_v2.acquire_demo_slot=judge_slot
        judge_v2.release_demo_slot=judge_release
        load_prompts=judge_v2.load_prompts
        prompts=json.loads((ROOT/'GEN-prompt-freeze.json').read_text())
        assert prompts['judge_blocks_sha256']==hashlib.sha256(canonical(load_prompts('JUDGE-v2.4')).encode()).hexdigest()
        raw_request=judge_v2.request_judge
        def observed(*args,**kwargs):
            result=raw_request(*args,**kwargs)
            if result[1]=='HTTP 429': note_429()
            return result
        judge_v2.request_judge=observed
        rows={r['id']:r for r in read_jsonl(d/'generated.jsonl')}
        append_phase(cell,'judged',qs,lambda q:judge(cell,q,rows[q['id']]),a.workers)
    summarize(cell)

if __name__=='__main__': main()
