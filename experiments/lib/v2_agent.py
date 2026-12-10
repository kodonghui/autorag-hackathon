"""V2 Agent experiments: one fixed dev/test protocol, no live indexes."""
import argparse, collections, concurrent.futures as cf, hashlib, json, os, re, subprocess, sys, time, shutil, contextlib, threading, datetime, fcntl
from pathlib import Path
from g_rag_common import DATASET, atomic_json, canonical, read_jsonl, gold_files, sha256_file, kst, now, gen_messages, GEN_MODEL, JUDGE_MODEL
from qwen_quota_guard import STOP
from all300_aggregate import wilson, mcnemar
import v2_gen as gen

ROOT=Path('/home/orca/work/qwen-exp/results/V2')
READY=ROOT/'_ready'
LIB=Path(__file__).resolve().parent
OWN_STOP=ROOT/'AGENT-STOP'
LEASE_RELEASE=READY/'agent-lease-release.done'
LEASE_CONTROL=READY/'lease-control.json'
LEASE_SLOTS=Path('/home/orca/work/qwen-exp/agent-demo-slots')
WORKER_SLOTS=ROOT/'agent-worker-slots'
ACTIVE_CELLS=READY/'agent-active-cells.json'
NODE='/home/orca/.local/opt/node-v24.22.3-linux-x64/bin/node'
CALLERS={'exp:v2-agent','exp:V2-AGENT-judge'}
CELLS={7:('bm25',None),8:('kure',None),9:('embedding',None),
       10:('bm25-kure',None),11:('bm25-embedding',None),12:('bm25-embedding',None),
       13:('bm25-kiwi',None),16:('bm25','table'),17:('bm25','graph'),
       18:('bm25-kure','table'),19:('bm25-kure','graph')}
BASE_CELL={16:7,17:7,18:10,19:10}
COMBINATION='Agent 내부 결합: interleave, RRF 아님 (기본 prefetch는 primary 한 채널, 리랭킹 후보는 순위 교차); @autorag/librarian dist/index.js:14671–14695, 16407–16415, 16731–16769, 54465–54477'
KIWI='색인+첫 질문만 Kiwi 적용(Agent가 만든 하위 질의에는 적용 안 됨)'
# Same cost implementation as standard RAG and report.py.
gen.CALLERS=CALLERS
gen.PROXY='http://127.0.0.1:18765/exp:v2-agent/v1'
gen.LIMIT=10.0
gen.CALL_LOG=ROOT/'AGENT-calls.jsonl'
os.environ['JUDGE_PROXY_CALLER']='exp:V2-AGENT-judge'
os.environ['JUDGE_MAX_WORKERS']='60'
import judge_v2 as j
# Do not write frozen ALL300 paths, including judge log / cache / lease events.
j.IN=ROOT
j.OUT=ROOT/'agent-judge'
j.OUT.mkdir(exist_ok=True)
def lease_acquire():
    own=None; WORKER_SLOTS.mkdir(exist_ok=True)
    try:
        while not OWN_STOP.exists() and not STOP.exists():
            x=json.loads(LEASE_CONTROL.read_text())
            if own is None:
                for i in range(min(60,x.get('worker_max',60))):
                    p=WORKER_SLOTS/str(i)
                    try:fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                    except FileExistsError:continue
                    with os.fdopen(fd,'w') as f:json.dump({'pid':os.getpid(),'at':kst(now())},f)
                    own=p;break
            if own is not None:
                for i in range(x.get('recording_reserved',2),x['total']):
                    p=LEASE_SLOTS/str(i)
                    try: fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                    except FileExistsError:continue
                    with os.fdopen(fd,'w') as f:json.dump({'pid':os.getpid(),'caller':'v2-agent','at':kst(now())},f)
                    return (p,own)
            time.sleep(.2)
    except BaseException:
        if own:own.unlink(missing_ok=True)
        raise
    if own:own.unlink(missing_ok=True)
    return None
def lease_release(pair):
    if pair:
        for p in pair:p.unlink(missing_ok=True)
@contextlib.contextmanager
def agent_lease():
    p=lease_acquire()
    if p is None:raise RuntimeError('Agent lease stopped')
    try:yield p
    finally:lease_release(p)
gen.lease=agent_lease
j.acquire_demo_slot=lease_acquire
j.release_demo_slot=lease_release
# Judge budget covers its own average/limit; Agent+judge caller guard below.
def guard():
    if OWN_STOP.exists() or STOP.exists(): raise RuntimeError('Agent or Qwen stop')
    try: return gen.check_budget()
    except RuntimeError as e:
        atomic_json(OWN_STOP,{'reason':str(e),'at_kst':kst(now())})
        raise
def bot(text):
    subprocess.run(['orca','bot','item','comment','319','--text',text],check=False)
def get(path):
    return read_jsonl(path) if path.exists() else []
def emit(path,row):
    with path.open('a',encoding='utf-8') as f:
        f.write(canonical(row)+'\n'); f.flush()
def qrows(split):
    rows=read_jsonl(DATASET/f'golden-{split}.jsonl')
    assert len(rows)==(100 if split=='dev' else 200)
    return rows
def chunk_id(result):
    # Virtual source, staged hashed source (resolved by Node), and displayed title.
    for field in ('source','rawSource','title'):
        value=str(result.get(field,''))
        m=re.search(r'chunk-(\d+)(?:\.md)?(?:$|[/?#])',value)
        if m: return int(m.group(1))
    raise ValueError('unmapped Agent chunk source: '+str(result.get('source',''))[:180])
def config(cell):
    name,kg=CELLS[cell]
    signal=READY/f'index-agent-{name}.done'
    if not signal.exists(): return None
    meta=json.loads(signal.read_text())
    assert meta['chunks_sha256']==sha256_file(ROOT/'chunks.jsonl')
    assert meta['verify']['all_passed'] and meta['max_utf8_bytes']<meta['agent_max_chunk_size']
    assert meta['lance_count']['rows']==meta['lance_count']['unique_doc_ids']==meta['lance_count']['unique_paths']==1428
    if kg:
        signal2=READY/f'kg-{kg}.done'
        if not signal2.exists(): return None
        assert json.loads(signal2.read_text())['chunks_sha256']==meta['chunks_sha256']
    ws=Path(meta['workspace'])
    c0=json.loads(Path(meta['config']).read_text())
    minsync=c0['minSync']
    # query embeddings use Agent caller; transport URL is not model identity.
    if 'embedding' in name:
        minsync['embedder']['baseUrl']='http://127.0.0.1:18765/exp:v2-agent'
    c={'arm':f'V2-{cell}','topK':5,'searchPaths':c0['searchPaths'],'minSync':minsync,'rerank':False,
       'limits':{'mergedEvidenceCeiling':5,'minSyncTopK':5,'prefetch':{'minSyncTopK':5,'sectionLimit':5}}}
    if cell==12:
        c['rerank']={'provider':'openrouter','model':'qwen3-rerank',
           'baseUrl':'http://127.0.0.1:18765/exp:v2-agent/compatible-api/v1','apiKeyEnv':'QWEN_API_KEY','topN':25}
        c['limits']['prefetch']['minSyncTopK']=25
        c['limits']['minSyncTopK']=25
    d=ROOT/str(cell);d.mkdir(exist_ok=True)
    # Keep every invalid run, but never let its answers or caches seed a valid run.
    invalid=d/'INVALID-rechunked-index.json'
    if invalid.exists():
        old=json.loads(invalid.read_text())
        assert meta['completed_kst']>old['at_kst'], 'waiting for rebuilt whole-chunk index'
        archive=d/'invalid-rechunked'
        archive.mkdir(exist_ok=False)
        for item in list(d.iterdir()):
            if item != archive: shutil.move(str(item),archive/item.name)
    configpath=d/'config.json'
    atomic_json(configpath,c)
    freeze={'cell':cell,'components':['Agent',name]+(['qwen3-rerank'] if cell==12 else [])+([f'kg-{kg}'] if kg else []),
      'agent_version':'2.16.4','config':c,'chunks_sha256':meta['chunks_sha256'],'index_verification':meta,
      'chunk_max_bytes':meta['max_utf8_bytes'],'agent_chunk_limit':meta['agent_max_chunk_size'],
      'dataset':{s:sha256_file(DATASET/f'golden-{s}.jsonl') for s in ('dev','test')},
      'top_k':5,'gen_model':GEN_MODEL,'temperature':0,'judge_model':JUDGE_MODEL,'judge_version':'JUDGE-v2.4',
      'answer_scope':'Agent native answer, topK=5 and evidence ceiling=5' if not kg else 'GEN-v1 on five externally fused shared chunks',
      'agent_fusion':COMBINATION if cell in (10,11,12,18,19) else None,
      'kiwi_scope':KIWI if cell==13 else None,
      'kg_fusion':'Agent 밖에서 RRF k=60' if kg else None}
    freeze=json.loads(canonical(freeze)); fp=d/'freeze.json'
    if fp.exists(): assert json.loads(fp.read_text())==freeze
    else: atomic_json(fp,freeze)
    return ws,configpath
def invoke_agent(cell,split,ws,configpath,qs):
    d=ROOT/str(cell); raw=d/f'{split}.agent.raw.jsonl'
    if len(get(raw))==len(qs): return
    qpath=DATASET/f'golden-{split}.jsonl'; field='question'
    if cell==13:
        from kiwipiepy import Kiwi
        tok=Kiwi(model_type='cong',num_workers=2)
        qpath=d/f'{split}.kiwi.jsonl'
        from g_rag_common import write_jsonl
        write_jsonl(qpath,[{**q,'question_k':' '.join(x.form for x in tok.tokenize(q['question']) if x.form.strip())} for q in qs])
        field='question_k'
    env={**os.environ,'AGENT_TOKEN_CAP':'0','AGENT_CONCURRENCY':'60','AGENT_MAX_CONCURRENCY':'60',
         'AGENT_DEMO_TOTAL':'100','AGENT_RETRIES':'0','AGENT_QWEN_BASE_URL':'http://127.0.0.1:18765/exp:v2-agent/compatible-mode/v1',
         'AGENT_BUDGET_STOP_FILE':str(OWN_STOP),'PYTHONDONTWRITEBYTECODE':'1'}
    if CELLS[cell][0].endswith('embedding'):
        env['AGENT_PROMPT_VERSION']='AGENT-2.16.4-V2-whole-chunk-embed-route-v2'
    if cell==7 and split=='dev':
        p=d/'parallel-workspaces-1943407'
        if p.exists():env['AGENT_REUSE_CLONE_BASE']=str(p)
    guard()
    started=time.monotonic()
    with (d/f'{split}.agent.log').open('a') as log:
        cmd=['nice','-n','15',NODE,str(LIB/'v2_agent_eval.mjs'),'--config',str(configpath),'--ws',str(ws),
            '--golden',str(qpath),'--question-field',field,'--sample','all','--out',str(raw)]
        p=subprocess.Popen(cmd,env=env,stdout=log,stderr=log)
        try:
            while p.poll() is None:
                time.sleep(3); guard()
        except RuntimeError:
            # Node observes stop marker before every additional chat call.
            p.wait(timeout=190)
            raise
        if p.returncode: raise RuntimeError(f'Agent runner returned {p.returncode}')
    atomic_json(d/f'{split}.agent.elapsed.json',{'seconds':time.monotonic()-started})
    assert len(get(raw))==len(qs)
def convert(cell,split,qs,chunks):
    d=ROOT/str(cell)
    byid={q['id']:q for q in qs}
    if cell in BASE_CELL:
        raw=get(ROOT/str(BASE_CELL[cell])/f'{split}.agent.raw.jsonl')
        from v2_kg import KnowledgeTable,KnowledgeGraph
        kg=KnowledgeTable() if CELLS[cell][1]=='table' else KnowledgeGraph()
    else:
        raw=get(d/f'{split}.agent.raw.jsonl');kg=None
    assert len(raw)==len(qs)
    done={r['id'] for r in get(d/'retrieval.jsonl')}
    generated={r['id'] for r in get(d/'generated.jsonl')}
    for r in raw:
        q=byid[r['id']]
        ids=list(dict.fromkeys(chunk_id(z) for z in r.get('results',[])))[:5]
        assert all(i in chunks for i in ids)
        err=r.get('err')
        details={}
        if kg:
            candidates=kg.search(q['question'])
            assert all(i in chunks for i in candidates)
            details={'agent_chunk_ids':ids,'kg_chunk_ids':candidates}
            ids=gen.rrf([ids,candidates])[:5]
        docs=list(dict.fromkeys(chunks[i]['doc'] for i in ids))
        gold=gold_files(q); hit=len(set(docs)&set(gold))
        row=dict(id=q['id'],split=split,type=q['type'],gold=gold,docs=docs,hit=hit,need=len(gold),
                 chunk_ids=ids,knowledge=[],ms=r['ms'],err=err,**details)
        if q['id'] not in done: emit(d/'retrieval.jsonl',row)
        if not kg and q['id'] not in generated:
            emit(d/'generated.jsonl',dict(id=q['id'],split=split,type=q['type'],answer=r.get('answer',''),
                 err=err,usage=r.get('usage',{})))
    bot(f'V2 AGENT #{cell} 검색: {len(get(d/"retrieval.jsonl"))}/300')
def fill(cell,split,qs,chunks,phase):
    d=ROOT/str(cell); dest=d/f'{phase}.jsonl'
    have={r['id'] for r in get(dest)}
    source={r['id']:r for r in get(d/('retrieval.jsonl' if phase=='generated' else 'generated.jsonl'))}
    def one(q):
        guard(); r=source[q['id']]
        if phase=='generated':
            return gen.generate(cell,q,r,chunks)
        # Same prompt, cell-specific response cache. No search or raw text in JUDGE input.
        if r.get('err'):
            return {'id':q['id'],'split':split,'type':q['type'],'value':'wrong',
                    'reason':'wrong' if j.reason_flags(q)[0] else 'na','judge_err':None,'source_failed':True}
        z=j.judge_answer(q,r['answer'],arm=f'V2-AGENT-{cell}')
        if z.get('judge_err'): raise RuntimeError('JUDGE error: '+str(z['judge_err']))
        return {**z,'id':q['id'],'split':split,'type':q['type']}
    # At most two concurrent questions during recording; lease is acquired inside each API.
    try: workers=max(1,60//len(json.loads(ACTIVE_CELLS.read_text())))
    except Exception:workers=60
    pending=[q for q in qs if q['id'] not in have]
    j.OUT=d/'judge-cache';j.OUT.mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        for attempt in range(4):
            failed=[]
            queue=iter(pending);futures={}
            def submit():
                q=next(queue,None)
                if q is not None:futures[pool.submit(one,q)]=q
            for _ in range(workers):submit()
            while futures:
                done,_=cf.wait(futures,return_when=cf.FIRST_COMPLETED)
                for future in done:
                    q=futures.pop(future)
                    try:emit(dest,future.result())
                    except Exception as e:
                        emit(d/f'{phase}.failures.jsonl',dict(id=q['id'],attempt=attempt+1,error=str(e)[:160]))
                        failed.append(q)
                    submit()
            if not failed:break
            if STOP.exists() or OWN_STOP.exists() or j.HALT.is_set():raise RuntimeError('Agent quota/budget stop')
            pending=failed;time.sleep(2**(attempt+1))
        if failed:raise RuntimeError(f'{phase} unresolved after retries: {len(failed)}')
    bot(f'V2 AGENT #{cell} {phase}: {len(get(dest))}/300')
def summary(cell):
    d=ROOT/str(cell); fp=d/'freeze.json'
    if not fp.exists(): return
    if (d/'INVALID-rechunked-index.json').exists():
        return json.loads((d/'summary.json').read_text())
    f=json.loads(fp.read_text())
    r,g,x=(get(d/f'{n}.jsonl') for n in ('retrieval','generated','judged'))
    metrics={}
    for split in ('dev','test','all'):
        def subset(rows): return [z for z in rows if split=='all' or z.get('split')==split]
        v=gen.vectors(subset(r),subset(x))
        # Errors cannot be hits; they remain in denominator.
        for z in subset(r):
            if z.get('err') and z['need']:
                v['hit_all'][z['id']]=False;v['hit_any'][z['id']]=False
        s={k:gen.metric(a) for k,a in v.items()}
        b=ROOT/'1'
        if (b/'retrieval.jsonl').exists() and (b/'judged.jsonl').exists():
            base=gen.vectors(subset(get(b/'retrieval.jsonl')),subset(get(b/'judged.jsonl')))
            s['mcnemar_vs_1']={k:mcnemar(a,base[k]) for k,a in v.items()}
        metrics[split]=s
    costs=0.
    def add(model,u):
        z,_=gen.calculate_cost(dict(model=model,input_tokens=u.get('prompt_tokens',u.get('total_tokens')),output_tokens=u.get('completion_tokens',0),thinking=False),gen.PRICES)
        return float(z or 0)
    for call in get(d/'agent-calls.jsonl'):
        if call.get('api_called') and not call.get('cache_hit'): costs+=add(call['model'],call.get('usage') or {})
    for call in get(gen.CALL_LOG):
        if call.get('cell')==cell: costs+=add(call['model'],call.get('usage') or {})
    for z in x:
        if not z.get('judge_cache_hit'): costs+=add(JUDGE_MODEL,z.get('judge_usage') or {})
    proxy_cost=None
    if not (d/'parallel-cell-run').exists() and (d/'cost-before.json').exists() and (d/'cost-after.json').exists():
        proxy_cost=json.loads((d/'cost-after.json').read_text())['usd']-json.loads((d/'cost-before.json').read_text())['usd']
    elapsed=sum(json.loads(p.read_text())['seconds'] for p in d.glob('*.agent.elapsed.json'))
    wall=json.loads((d/'wall-elapsed.json').read_text())['seconds'] if (d/'wall-elapsed.json').exists() else None
    s=dict(cell=cell,components=f['components'],retrieved=len(r),generated=len(g),judged=len(x),
           complete=len(r)==len(g)==len(x)==300,metrics=metrics,estimated_usd_list=costs,estimated_usd_proxy=proxy_cost,agent_elapsed_seconds=elapsed,
           errors=sum(bool(z.get('err')) for z in r),wall_elapsed_seconds=wall,freeze=f,updated_kst=kst(now()))
    atomic_json(d/'summary.json',s)
    return s
def run_cell(cell,ws,configpath):
    if cell in BASE_CELL and any(len(get(ROOT/str(BASE_CELL[cell])/f'{s}.agent.raw.jsonl'))!=len(qrows(s)) for s in ('dev','test')): return False
    chunks={z['id']:z for z in read_jsonl(ROOT/'chunks.jsonl')}
    started=time.monotonic()
    d=ROOT/str(cell)
    if not (d/'cost-before.json').exists(): atomic_json(d/'cost-before.json',{'usd':guard(),'at_kst':kst(now())})
    for split in ('dev','test'):
        qs=qrows(split)
        if cell in BASE_CELL:
            if len(get(ROOT/str(BASE_CELL[cell])/f'{split}.agent.raw.jsonl'))!=len(qs): return False
        else: invoke_agent(cell,split,ws,configpath,qs)
        convert(cell,split,qs,chunks)
        if cell in BASE_CELL: fill(cell,split,qs,chunks,'generated')
        fill(cell,split,qs,chunks,'judged')
        atomic_json(d/'cost-after.json',{'usd':guard(),'at_kst':kst(now())})
        summary(cell)
    atomic_json(ROOT/str(cell)/'wall-elapsed.json',{'seconds':time.monotonic()-started})
    return True
def report():
    text=['# AutoRAG Agent 검색 실험 (V2)','',f'측정 기록: {kst(now())}','',
      '| 칸 | 구성 | 완료 n/300 | hit@5 모두 | hit@5 하나 이상 | 값 | 값+이유 | 추정 USD | Agent 초 |',
      '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    def fmt(z): return f"{z['k']}/{z['n']}"
    for c,(name,kg) in CELLS.items():
        s=summary(c)
        desc=name+(' + '+kg+'(Agent 밖 RRF)' if kg else '')
        if c in (10,11,12,18,19):desc+=' (내부 interleave)'
        if c==13:desc+=' (색인+첫 질문 Kiwi)'
        if s and s.get('status')=='invalid':
            text.append(f'| {c} | {desc} | 무효(재분할) | — | — | — | — | — | — |')
        elif s:
            m=s['metrics']['all']
            text.append(f"| {c} | {desc} | {s['judged']}/300 | {fmt(m['hit_all'])} | {fmt(m['hit_any'])} | {fmt(m['value'])} | {fmt(m['value_and_reason'])} | {(s['estimated_usd_proxy'] if s.get('estimated_usd_proxy') is not None else s['estimated_usd_list']):.4f} | {s['agent_elapsed_seconds']:.1f} |")
        else: text.append(f'| {c} | {desc} | 0/300 | — | — | — | — | — | — |')
    text+=['',COMBINATION,KIWI,
      '공통 청크: 1,000자, 겹침 150자. PREP 검증에서 최대 UTF-8 1,704바이트 < Agent 상한 4,096. 1428 청크/976문서. 16:54 코디네이터 승인: Agent 입력 줄바꿈만 공백으로 정규화해 1,428 doc_id로 유지; 경계와 원문 ID는 동일.',
      'Wilson 95%와 #1 대응 McNemar는 각 summary.json의 dev/test/all에 기록. #1 준비 후 다시 계산.',
      '결정: 12/10 16:44 코디네이터 전달, Agent 고유의 결합 방식이 시험 대상; 16:46 동희님 “그냥 계속해.”; 16:57 동희님 “그렇게 하자” — 공통 색인 공유, 검색 결과 재사용, lease 해제 후 429 전까지 호출 수 증가.']
    for d in (ROOT/'7',ROOT/'7'/'invalid-rechunked'):
        marker=d/'INVALID-rechunked-index.json'
        if marker.exists():
            old=json.loads(marker.read_text())
            text.extend(['','### 16:52 KST · 공통 청크 재분할 발견',
              f'기존 #7 {old["raw_rows"]}문항 무효(재분할 색인), 삭제하지 않고 {d}에 보존. PREP 기존 1428 파일 → 2141 doc_id. 재색인 검증 후 새 답과 별개.', 
              '이전 호출 사용량은 호출자 총비용에 포함하되 유효 칸별 성능 및 비용에서는 제외.'])
    for c in (9,11,12):
        marker=ROOT/str(c)/'invalid-embed-route'/'INVALID.json'
        if marker.exists():
            x=json.loads(marker.read_text());text.extend(['',f'#{c}: 기존 dev {x["raw_rows"]}문항 무효(임베딩 경로 HTTP404), 보존. MinSync가 /v1/embeddings를 자동 추가함을 loopback 캡처로 확인; baseUrl=릴레이 호출자 루트로 수정 후 벡터 1건 성공 검증.'])
    (ROOT/'AGENT-REPORT.md').write_text('\n'.join(text)+'\n')
def main():
    p=argparse.ArgumentParser();p.add_argument('--prep',action='store_true');p.add_argument('--single',type=int);p.add_argument('--cells',nargs='+',type=int,default=list(CELLS));a=p.parse_args()
    if a.prep:
        for c in a.cells: config(c)
        report();return
    if a.single is not None:
        c=a.single; data=config(c)
        if data is None:raise RuntimeError('index not ready')
        (ROOT/str(c)/'parallel-cell-run').touch()
        try:
            if not run_cell(c,*data):raise RuntimeError('base Agent results not ready')
            summary(c)
        finally:summary(c)
        return
    left=set(a.cells); running={};failed=[]
    try:
        while left or running:
            guard()
            for c,p0 in list(running.items()):
                result=p0.poll()
                if result is None:continue
                running.pop(c)
                if result:failed.append(c)
                elif (ROOT/str(c)/'summary.json').exists():bot(f'V2 AGENT #{c}: 300/300 완료')
            ready=[]
            for c in a.cells:
                if c not in left:continue
                if not (READY/f'index-agent-{CELLS[c][0]}.done').exists():continue
                if CELLS[c][1] and not (READY/f'kg-{CELLS[c][1]}.done').exists():continue
                if c in BASE_CELL and any(len(get(ROOT/str(BASE_CELL[c])/f'{split}.agent.raw.jsonl'))!=len(qrows(split)) for split in ('dev','test')):continue
                ready.append(c)
            atomic_json(ACTIVE_CELLS,list(running)+ready)
            for c in ready:
                d=ROOT/str(c);d.mkdir(exist_ok=True)
                f=(d/'cell-run.log').open('a')
                running[c]=subprocess.Popen([sys.executable,'-B',str(__file__),'--single',str(c)],stdout=f,stderr=f,env=os.environ)
                f.close();left.remove(c)
            if not ready:time.sleep(3 if running else 30)
        if failed:raise RuntimeError(f'failed cells {failed}')
    finally:
        atomic_json(ACTIVE_CELLS,list(running))
        report()
if __name__=='__main__':main()
