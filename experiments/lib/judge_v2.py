"""Regrade frozen ALL300 answer artifacts with Qwen JUDGE-v2; never generate answers."""
from __future__ import annotations
import argparse, collections, concurrent.futures as cf, hashlib, json, os, re, sys, threading, time, signal, fcntl, datetime
import urllib.request, urllib.error
from pathlib import Path
from g_rag_common import (DATASET, ROOT, STAGING, LIB, JUDGE_MODEL, atomic_json, atomic_text,
                          read_jsonl, write_jsonl, gold_files, canonical, sha256_file, kst, now)
from qwen_quota_guard import STOP, detect
from all300_aggregate import wilson, mcnemar

IN = ROOT / 'results' / 'ALL300'
OUT = IN / 'JUDGE-v2'
MODEL = JUDGE_MODEL
CALLER = os.environ.get('JUDGE_PROXY_CALLER','exp:judge-v3')
PROXY = f'http://127.0.0.1:18765/{CALLER}/v1/chat/completions'
VERSION='JUDGE-v2.4'
ARMS = {
    'R3': ('R3 RRF + GEN', 'R3', 'judged'),
    'G2': ('G2', 'G2', 'judged'),
    'R4-X': ('R4-X Agent', 'R4-X', 'agent.judged'),
    'R5': ('R5 RRF + GEN', 'R5', 'judged'),
    'G1': ('G1', 'G1', 'judged'),
    'G2-K': ('G2-K', 'G2-K', 'judged'),
    'R0': ('R0 Agent', 'R0', 'agent.judged'),
    'R1': ('R1 Agent', 'R1', 'agent.judged'),
    'R2': ('R2-in Agent', 'R2', 'agent.judged'),
    'R4': ('R4 Agent', 'R4', 'agent.judged'),
    'R4-K': ('R4-K Agent', 'R4-K', 'agent.judged'),
    'R5-raw': ('R5 raw Agent top25', 'R5', 'agent.judged'),
}
SPLITS = ('dev', 'test')
GOLD = {s: {q['id']: q for q in read_jsonl(DATASET / f'golden-{s}.jsonl')} for s in SPLITS}
VALID = {'correct', 'partial', 'wrong'}
LOCK = threading.Lock()
HALT = threading.Event()
HALT_REASON = None
BUDGET_LOCK = threading.Lock()
BUDGET = {'input':0,'output':0,'reserve_in':0,'reserve_out':0,'calls':0} 
MAX_INPUT=1_500_000
MAX_COST=4.0  # 1.5M input cap plus output list-price
MAX_OUTPUT=256
DEADLINE=os.environ.get('JUDGE_DEADLINE_KST','9999-12-31T23:59:59+09:00')  # coordinator approved completion after 17:08 snapshot

def stop(reason):
    global HALT_REASON
    HALT_REASON=reason
    HALT.set()

def budget_init():
    # Cumulative caller-specific v3 usage across sequential arm runs.
    p=Path('/home/orca/work/qwen-usage/usage.jsonl')
    if p.exists():
        rows=[r for r in read_jsonl(p) if r.get('caller')==CALLER]
        BUDGET['input']=sum(r.get('input_tokens') or 0 for r in rows)
        BUDGET['output']=sum(r.get('output_tokens') or 0 for r in rows)
        BUDGET['calls']=len(rows)

def reserve(n):
    with BUDGET_LOCK:
        if HALT.is_set(): return False
        if (OUT/'STOP-v3').exists(): stop('manual stop'); return False
        if CALLER=='exp:judge-v3' and kst(now()) >= DEADLINE: stop('deadline'); return False
        ni=BUDGET['input']+BUDGET['reserve_in']+n
        no=BUDGET['output']+BUDGET['reserve_out']+MAX_OUTPUT
        if ni>MAX_INPUT or (2*ni+6*no)/1_000_000>MAX_COST:
            stop('v3 budget cap'); return False
        BUDGET['reserve_in']+=n; BUDGET['reserve_out']+=MAX_OUTPUT
        return True

def release(n,usage):
    with BUDGET_LOCK:
        BUDGET['reserve_in']-=n; BUDGET['reserve_out']-=MAX_OUTPUT
        BUDGET['input']+=usage.get('prompt_tokens') or n
        BUDGET['output']+=usage.get('completion_tokens') or MAX_OUTPUT
        BUDGET['calls']+=1
        if BUDGET['calls']>=10 and BUDGET['input']/BUDGET['calls']>1000: stop('mean input cap (1000)')
        if BUDGET['input']>=MAX_INPUT or (2*BUDGET['input']+6*BUDGET['output'])/1_000_000>=MAX_COST: stop('v3 budget cap')

def reason_flags(q):
    # Fixed per gold ID, never selected from an arm's answer.
    reason_question = q['type'] == 'fact' and ('이유' in q['question'] or '배경' in q['question'] or '사유' in q['question'])
    required = q['type'] == 'relation' or reason_question
    return bool(q.get('reason') or required), required

def load_prompts(version):
    text = (LIB/'prompts.md').read_text()
    section = text.split(f'## {version} (', 1)[1].split('\n## ', 1)[0]
    blocks = re.findall(r'^~~~\n(.*?)\n~~~$', section, flags=re.M|re.S)
    if len(blocks) != 2:
        raise ValueError('invalid v2 prompt blocks')
    return blocks

def load_context():
    entries = json.loads(STAGING.read_text())['entries']
    paths = {}
    for name, entry in sorted(entries.items()):
        p = Path(entry['outputPath'])
        if not p.is_absolute():
            p = STAGING.parent / p
        paths[name.lstrip('/')] = p
    return paths

def source_evidence(q, paths):
    # Same document context for every arm, independent of that arm's retrieval.
    # Include all parsed project docs to verify additional claims and version changes.
    # For refusal questions the gold evidence/absence reason suffice; do not include
    # purchase prices in confidential prompts.
    ev = [{k: e[k] for k in ('file','field','value') if k in e} for e in q['evidence']]
    docs = []
    if q['type'] not in {'unanswerable','confidential'}:
        prefix = 'documents/' + q['project'] + '/'
        names = set(gold_files(q)) | {n for n in paths if n.startswith(prefix)}
        names |= {n for n,p in paths.items() if n.startswith("documents/공통보고/") and q["project"] in p.read_text()}
        for name in sorted(names):
            if name in paths:
                docs.append({'file': name, 'text': paths[name].read_text()})
    return canonical({'gold_fields': ev, 'project_documents': docs})

def messages(q, answer, prompts, evidence):
    applicable, required = reason_flags(q)
    # No replacement after insertion, so answer text cannot change template fields.
    mapping = {'type': q['type'], 'question': q['question'], 'answer': q['answer'],
               'gold reason': q.get('reason') or '', 'reason applicable': str(applicable).lower(),
               'reason required': str(required).lower(), 'reason options': 'correct|partial|wrong' if applicable else 'na', 'evidence': evidence, 'model answer': answer}
    user = re.sub(r'<([^<>]+)>', lambda m: mapping[m[1]], prompts[1])
    return [{'role':'system','content':prompts[0]}, {'role':'user','content':user}]

def expected_verdict(v, required):
    if v['value'] != 'correct':
        return v['value']
    if v['added_wrong_fact'] or (required and v['reason'] != 'correct'):
        return 'partial'
    return 'correct'

def decode(text):
    text = text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I)
    return json.loads(text)

def parse(text, q):
    v = decode(text)
    applicable, required = reason_flags(q)
    if (v.get('value') not in VALID or v.get('reason') not in VALID|{'na'}
        or (v['reason'] == 'na') == applicable or type(v.get('added_wrong_fact')) is not bool
        or v.get('verdict_v2') not in VALID or not isinstance(v.get('rationale'), str)):
        raise ValueError('invalid v2 judge schema')
    if v['verdict_v2'] != expected_verdict(v, required):
        v['model_verdict_v2'] = v['verdict_v2']
        v['verdict_v2'] = expected_verdict(v, required)
    return v

def cache_key(qid, answer, version):
    h = hashlib.sha256(answer.encode()).hexdigest()
    return hashlib.sha256(canonical([qid,h,MODEL,version]).encode()).hexdigest(), h

def event(arm, **fields):
    with LOCK, (OUT/'calls.jsonl').open('a', encoding='utf-8') as f:
        f.write(canonical({'at': kst(now()), 'arm': arm, **fields}) + '\n')

LEASE_CONFIG=ROOT/'agent-demo-lease.json'
DEFER_RETRIES=False
def shared_lease_settings():
    if LEASE_CONFIG.exists(): return json.loads(LEASE_CONFIG.read_text())
    return {'total':int(os.environ.get('JUDGE_DEMO_TOTAL','100')),'recording_reserved':0,'per_worker_max':60,'rate_limit_429_per_minute':10}

def check_shared_429():
    # Cross-process guard: consult completed provider relay rows in the last minute.
    if not LEASE_CONFIG.exists(): return
    lock=ROOT/'agent-demo-lease.lock'
    with lock.open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        conf=shared_lease_settings(); at=now(); cutoff=at-datetime.timedelta(seconds=60)
        last=conf.get('last_throttle_at')
        if last and datetime.datetime.fromisoformat(last)>=cutoff: return
        ledger=Path('/home/orca/work/qwen-usage/usage.jsonl')
        count=sum(r.get('http_status')==429 and datetime.datetime.fromisoformat(r['time'])>=cutoff for r in read_jsonl(ledger))
        if count>conf.get('rate_limit_429_per_minute',10):
            conf['total']=max(conf.get('recording_reserved',2)+1,conf['total']//2)
            conf['last_throttle_at']=kst(at); conf['changed_at']=kst(at); conf['last_429_count']=count
            atomic_json(LEASE_CONFIG,conf)
            print('shared 429 guard',conf['changed_at'],'total',conf['total'],'429/min',count,flush=True)
class AdaptiveGate:
    """Ramp 2→4→8→16→32; back off one stage plus exponential delay on 429."""
    def __init__(self,maximum=8):
        self.maximum=maximum; self.limit=maximum; self.active=0; self.peak=0; self.throttle_count=0
        self.cv=threading.Condition(); self.streak=0; self.delay=1.; self.until=0.
    def acquire(self):
        with self.cv:
            while not HALT.is_set():
                if self.active<self.limit and time.monotonic()>=self.until:
                    self.active+=1; self.peak=max(self.peak,self.active); return True
                self.cv.wait(.2)
            return False
    def release(self,status,success):
        with self.cv:
            self.active-=1
            if status==429:
                self.throttle_count+=1; self.streak=0
                if self.throttle_count>=10:
                    self.limit=max(1,self.limit//2); self.throttle_count=0
                    self.until=max(self.until,time.monotonic()+self.delay); self.delay=min(32.,2*self.delay)
                    print('mass 429: reduced parallel limit',self.limit,flush=True)
            elif success:
                self.streak+=1
                if self.streak>=max(8,self.limit//2):
                    self.limit=min(self.maximum,self.limit*2); self.streak=0; self.delay=1.
            self.cv.notify_all()

ADAPT=AdaptiveGate(min(int(os.environ.get('JUDGE_MAX_WORKERS','8')),shared_lease_settings().get('per_worker_max',60)))

def acquire_demo_slot():
    path=ROOT/'agent-demo-slots'; path.mkdir(parents=True,exist_ok=True,mode=0o700)
    log=IN/'demo-slot-events.jsonl'
    while not HALT.is_set() and not STOP.exists():
        if kst(now())>=DEADLINE and CALLER=='exp:judge-v3': stop('deadline'); return None
        conf=shared_lease_settings()
        for i in range(max(0,conf['total']-conf.get('recording_reserved',2))):
            p=path/str(i)
            try:
                fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            except FileExistsError: continue
            with os.fdopen(fd,'w') as f: f.write(canonical({'pid':os.getpid(),'at':kst(now())}))
            with LOCK,log.open('a') as f: f.write(canonical({'event':'acquire','slot':i,'pid':os.getpid(),'at':kst(now())})+'\n')
            return p
        time.sleep(.2)
    return None

def release_demo_slot(slot):
    if not slot: return
    with LOCK,(IN/'demo-slot-events.jsonl').open('a') as f:
        f.write(canonical({'event':'release','slot':int(slot.name),'pid':os.getpid(),'at':kst(now())})+'\n')
    slot.unlink()

def request_judge(arm,qid,cid,version,key,msg,stage,attempt):
    if STOP.exists(): stop('Qwen quota stop')
    if HALT.is_set(): return None,HALT_REASON or 'stop',False
    payload=canonical({'model':MODEL,'messages':msg,'temperature':0,'enable_thinking':False,'max_tokens':MAX_OUTPUT}).encode()
    estimated=len(payload)+32
    if not ADAPT.acquire(): return None,HALT_REASON or 'stop',False
    slot=acquire_demo_slot()
    if slot is None:
        ADAPT.release(None,False)
        return None,HALT_REASON or 'stop',False
    if not reserve(estimated):
        release_demo_slot(slot); ADAPT.release(None,False)
        return None,HALT_REASON or 'stop',False
    start=time.monotonic()
    response=None
    code=None
    error=None
    retry=False
    try:
        req=urllib.request.Request(PROXY,data=payload,method='POST',
                headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=120) as r:
            response=json.load(r)
        if 'error' in response:
            if detect(200,canonical(response['error']),'judge-v2'):
                HALT.set()
                error='Qwen quota stop'
            else:
                error='provider error response'
                retry=True
    except urllib.error.HTTPError as e:
        code=e.code
        exhausted=detect(code,e.read(65536),'judge-v2')
        e.close()
        if exhausted:
            HALT.set()
            error='Qwen quota stop'
        else:
            error=f'HTTP {code}'
            retry=code==429 or 500<=code<600
    except (ValueError,KeyError,IndexError,TypeError,urllib.error.URLError,TimeoutError,ConnectionError) as e:
        error=type(e).__name__
        retry=True
    release_demo_slot(slot)
    ADAPT.release(code,error is None)
    if code==429: check_shared_429()
    release(estimated,(response or {}).get('usage',{}) or {})
    event(arm,id=qid,cache_key=cid,version=version,cache_hit=False,attempt=attempt,stage=stage,
          error=error,http=code,parallel_limit=ADAPT.limit,peak_adaptive=ADAPT.peak,seconds=time.monotonic()-start,usage=(response or {}).get('usage',{}))
    return response,error,retry

def repair_reason(q,answer,evidence,arm,cid,version,key):
    # Only used when the main call violates the explicit allowed enum.
    # Judge the explanation independently, not the question's requested value.
    repair_system = ('당신은 설명 채점자입니다. 정답 이유·근거·관계와 모델 답을 대조하세요. '
        'JSON 하나만 출력: {"reason":"correct|partial|wrong","rationale":"판정 근거"}. '
        '설명 평가 대상임은 이미 확정되어 있습니다. 질문이 이유를 요구하지 않더라도 '
        '반드시 설명 점수를 매기세요. 모두 전달했으면 correct, 일부만 전달했으면 partial, '
        '설명 없이 결론만 있거나 틀렸으면 wrong. na 또는 해당 없음은 허용되지 않습니다. '
        '정답이 자료 부재이고 모델이 문서에 없다고 정확히 말했으면 correct. '
        '대외비 거절만 하고 권한/대외비 사유가 없으면 wrong. 관계는 연결·대응·순서를 평가합니다. 채점용 원문에 있는 사실을 모델 답도 설명했다고 간주하지 말고 모델 답에 실제로 명시된 내용만 평가합니다.')
    user=canonical({'유형':q['type'],'질문':q['question'],'정답':q['answer'],
                    '정답 이유':q.get('reason') or '', '모델 답':answer})
    msg=[{'role':'system','content':repair_system},{'role':'user','content':user}]
    for a in range(1,4):
        resp,error,retry=request_judge(arm,q['id'],cid,version,key,msg,'reason_repair',a)
        if error:
            if retry and not HALT.is_set() and not DEFER_RETRIES: time.sleep(2**(a-1)); continue
            break
        try:
            v=decode(resp['choices'][0]['message']['content'])
            if v.get('reason') in VALID and isinstance(v.get('rationale'),str):
                return v
        except (ValueError,TypeError,KeyError,IndexError):
            pass
    raise ValueError('reason repair failed')

def _evaluate(arm, row, q, version, prompts, evidence, key):
    answer = row.get('answer', '')
    base = {'id':q['id'], 'type':q['type'], 'split':q['split'], 'answer':answer,
            'verdict_v1':row.get('verdict'), 'reason_v1':row.get('reason'),
            'source_err':row.get('err'), 'source_judge_err':row.get('judge_err'),
            'prompt_version':version, 'model':MODEL}
    cid, ah = cache_key(q['id'], answer, version)
    base['answer_sha256'] = ah
    base['cache_key'] = cid
    if row.get('err') or not answer.strip():
        v = {'value':'wrong','reason':'wrong' if reason_flags(q)[0] else 'na',
             'added_wrong_fact':False,'verdict_v2':'wrong','rationale':'원본 답변 경로 오류'}
        return {**base,**v,'judge_err':None,'judge_cache_hit':False,'source_failed':True}
    path = OUT/'cache'/f'{cid}.json'
    if path.exists():
        cached = json.loads(path.read_text())
        v = parse(canonical(cached['verdict']),q)
        event(arm,id=q['id'],cache_hit=True,cache_key=cid,version=version)
        return {**base,**v,'judge_err':None,'judge_cache_hit':True,'judge_usage':{}}
    msg=messages(q,answer,prompts,evidence)
    applicable,required=reason_flags(q)
    error=None
    for attempt in range(1,4):
        response,error,retry=request_judge(arm,q['id'],cid,version,key,msg,'primary',attempt)
        if error:
            if retry and not HALT.is_set() and not DEFER_RETRIES:
                time.sleep(2**(attempt-1))
                continue
            break
        try:
            raw=decode(response['choices'][0]['message']['content'])
            if raw.get('value') not in VALID or type(raw.get('added_wrong_fact')) is not bool or raw.get('verdict_v2') not in VALID or not isinstance(raw.get('rationale'),str):
                raise ValueError('bad primary schema')
            if applicable and raw.get('reason') not in VALID:
                repair=repair_reason(q,answer,evidence,arm,cid,version,key)
                raw['reason_original']=raw.get('reason')
                raw['reason']=repair['reason']
                raw['reason_repair_rationale']=repair['rationale']
            elif not applicable and raw.get('reason')!='na':
                raw['reason_original']=raw.get('reason')
                raw['reason']='na'
            v=parse(canonical(raw),q)
            usage=response.get('usage') or {}
            atomic_json(path,{'verdict':v,'usage':usage,'model':MODEL,'version':version,
                              'id':q['id'],'answer_sha256':ah})
            return {**base,**v,'judge_err':None,'judge_cache_hit':False,'judge_usage':usage}
        except (ValueError,KeyError,IndexError,TypeError):
            error='invalid judge JSON'
            event(arm,id=q['id'],cache_key=cid,version=version,cache_hit=None,stage='validation',error=error)
            if HALT.is_set() or DEFER_RETRIES: break
    return {**base,'value':None,'reason':None,'added_wrong_fact':None,'verdict_v2':None,'judge_err':error,
            'judge_cache_hit':False}

def evaluate(arm,row,q,version,prompts,evidence,key):
    cid,_=cache_key(q['id'],row.get('answer',''),version)
    lock=OUT/'cache-locks'/cid
    lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try: return _evaluate(arm,row,q,version,prompts,evidence,key)
        finally: fcntl.flock(f,fcntl.LOCK_UN)

_API_READY=False
def judge_answer(question,answer,arm='V2-external'):
    # Common frozen JUDGE-v2.4: existing answer only, no retrieval or generation.
    global _API_READY
    if not _API_READY:
        with LOCK:
            if not _API_READY:
                budget_init(); _API_READY=True
    key=os.environ.get('QWEN_API_KEY')
    if not key: raise RuntimeError('QWEN_API_KEY unset')
    q=question
    if 'split' not in q: q={**q,'split':q['id'].split('-')[0].lower()}
    return evaluate(arm,{'answer':answer},q,VERSION,load_prompts(VERSION),'',key)

def load_arm(arm, snapshot):
    label, folder, suffix = ARMS[arm]
    rows, sources, retrieval = [],{},{}
    for s in SPLITS:
        p = IN/folder/f'{s}.{suffix}.jsonl'
        # Match aggregate if older completed Agent has plain judged file.
        if not p.exists() and suffix == 'agent.judged':
            p = IN/folder/f'{s}.judged.jsonl'
        rr = read_jsonl(p)
        assert len(rr) == len(GOLD[s]) and {r['id'] for r in rr} == set(GOLD[s]), (arm,s,'IDs')
        for r in rr:
            q = GOLD[s][r['id']]
            assert r['type'] == q['type'] and sorted(set(r['gold'])) == gold_files(q), (arm,s,r['id'],'gold')
        n = sum(r.get('verdict')=='correct' and not(r.get('err') or r.get('judge_err')) for r in rr)
        assert n == snapshot['results'][label][s]['accuracy']['k'], (arm,s,n,snapshot['results'][label][s]['accuracy']['k'])
        sources[s] = {'judged':str(p),'sha256':sha256_file(p),'v1_correct':n,'n':len(rr)}
        # R5's fused top5 ranking lives in its judged file. R4-X uses its explicitly
        # logged stand-alone retrieval.jsonl; retain original agent docs separately.
        rp = IN/folder/f'{s}.retrieval.jsonl'
        if suffix == 'agent.judged' and arm != 'R4-X':
            rp = p
        if not rp.exists(): rp = p
        retr = read_jsonl(rp)
        assert len(retr) == len(GOLD[s]) and {r['id'] for r in retr} == set(GOLD[s]), (arm,s,'retrieval IDs')
        result = {}
        for r in retr:
            g = set(gold_files(GOLD[s][r['id']]))
            assert g == set(r['gold'])
            docs = r.get('docs',[])[:5]
            if g: result[r['id']] = {'any':bool(g.intersection(docs)) and not bool(r.get('err')),
                                      'all':g.issubset(docs) and not bool(r.get('err'))}
        retrieval.update(result)
        sources[s].update(retrieval=str(rp), retrieval_sha256=sha256_file(rp))
        rows.extend(rr)
    return sorted(rows,key=lambda r:r['id']), sources, retrieval

def metric(k,n):
    return {'k':k,'n':n,'rate':k/n if n else None,'ci95':wilson(k,n)}

def v1_ok(r):
    return not (r.get('source_err') or r.get('source_judge_err')) and r['verdict_v1']=='correct'

def counts(rows):
    rr = [r for r in rows if reason_flags(GOLD[r['split']][r['id']])[0]]
    return {'n':len(rows), 'v1_correct':metric(sum(v1_ok(r) for r in rows),len(rows)),
            'v1_partial_included':metric(sum(r['verdict_v1'] in {'correct','partial'} and not(r.get('source_err') or r.get('source_judge_err')) for r in rows),len(rows)),
            'correct':metric(sum(r['verdict_v2']=='correct' for r in rows),len(rows)),
            'value_correct':metric(sum(r['value']=='correct' for r in rows),len(rows)),
            'reason_correct':metric(sum(r['reason']=='correct' for r in rr),len(rr)),
            'partial_included':metric(sum(r['verdict_v2'] in {'correct','partial'} for r in rows),len(rows)),
            'value_partial_included':metric(sum(r['value'] in {'correct','partial'} for r in rows),len(rows)),
            'verdict_counts':dict(collections.Counter(r['verdict_v2'] or 'error' for r in rows)),
            'reason_counts':dict(collections.Counter(r['reason'] or 'error' for r in rows)),
            'added_wrong_fact':sum(r['added_wrong_fact'] is True for r in rows),
            'source_errors':sum(bool(r.get('source_err')) for r in rows),
            'judge_errors':sum(bool(r.get('judge_err')) for r in rows)}

def summary(arm, rows, sources, retrieval, snapshot, start, version):
    label = ARMS[arm][0]
    out = {'arm':arm,'label':label,'components':snapshot['results'][label]['components'],
           'model':MODEL,'prompt_version':version,'sources':sources,'start_kst':kst(start),'end_kst':kst(now()),
           'wall_seconds':(now()-start).total_seconds(),'splits':{}}
    for s in (*SPLITS,'all'):
        rr = [r for r in rows if s=='all' or r['split']==s]
        ids = {r['id'] for r in rr}
        hits = [v for qid,v in retrieval.items() if qid in ids]
        x = counts(rr)
        x['by_type'] = {t:counts([r for r in rr if r['type']==t]) for t in sorted({r['type'] for r in rr})}
        x['hit_at_5'] = {h:metric(sum(r[h] for r in hits),len(hits)) for h in ('any','all')}
        x['wrong_to_correct_ids'] = [r['id'] for r in rr if r['verdict_v1']=='wrong' and r['verdict_v2']=='correct']
        out['splits'][s] = x
    ev = [e for e in read_jsonl(OUT/'calls.jsonl') if e.get('arm')==arm and e.get('version')==version] if (OUT/'calls.jsonl').exists() else []
    calls = [e for e in ev if e['cache_hit'] is False]
    out['usage'] = {'calls':len(calls),'cache_hits':sum(e['cache_hit'] is True for e in ev),'errors':sum(bool(e.get('error')) for e in calls),
                    **{k:sum((e.get('usage') or {}).get(k,0) or 0 for e in calls)
                       for k in ('prompt_tokens','completion_tokens','total_tokens')}}
    return out

def update_paired():
    p = OUT/'G2'/'judged.jsonl'
    if not p.exists(): return
    base = read_jsonl(p)
    for arm in ARMS:
        p = OUT/arm/'summary.json'
        if not p.exists(): continue
        su = json.loads(p.read_text())
        rows = read_jsonl(p.parent/'judged.jsonl')
        if not rows or not base or rows[0]['prompt_version'] != base[0]['prompt_version']: continue
        for s in (*SPLITS,'all'):
            def vector(rr,field):
                return {r['id']:r[field]=='correct' for r in rr if (s=='all' or r['split']==s)
                        and (field!='reason' or reason_flags(GOLD[r['split']][r['id']])[0])}
            su['splits'][s]['mcnemar_vs_G2'] = {field:mcnemar(vector(rows,field),vector(base,field))
                                            for field in ('verdict_v2','value','reason')}
        atomic_json(p,su)

def main():
    global ADAPT,DEFER_RETRIES
    p = argparse.ArgumentParser()
    p.add_argument('arms',nargs='+',choices=list(ARMS))
    p.add_argument('--version',default=VERSION)
    p.add_argument('--workers',type=int,default=8)
    p.add_argument('--pilot',action='store_true',help='10-question preflight, no bulk run')
    args=p.parse_args()
    conf=shared_lease_settings()
    assert 1 <= args.workers <= conf.get('per_worker_max',60)
    if args.workers>conf['total']-conf.get('recording_reserved',2):
        raise SystemExit('worker count exceeds confirmed shared lease')
    ADAPT=AdaptiveGate(args.workers)
    DEFER_RETRIES=True
    if args.version != VERSION: raise SystemExit('old expensive versions disabled')
    signal.signal(signal.SIGTERM,lambda *_: stop('SIGTERM requested'))
    signal.signal(signal.SIGINT,lambda *_: stop('SIGINT requested'))
    budget_init()
    OUT.mkdir(parents=True,exist_ok=True)
    key=os.environ.get('QWEN_API_KEY')
    if not key: raise SystemExit('QWEN_API_KEY unset')
    snap=json.loads((IN/'aggregate.json').read_text())
    prompts=load_prompts(args.version)
    evidence={qid:'' for s in SPLITS for qid in GOLD[s]}  # v3 strictly excludes documents/chunks
    inputs={arm:load_arm(arm,snap) for arm in args.arms}
    snapshot_path=OUT/'input_snapshot-v3.json'
    old=json.loads(snapshot_path.read_text()) if snapshot_path.exists() else {}
    atomic_json(snapshot_path,{'aggregate_snapshot':snap['snapshot_kst'],
                 'model':MODEL,'prompt_version':args.version,'prompt_sha256':hashlib.sha256(canonical(prompts).encode()).hexdigest(),
                 'context':'question, golden answer, golden reason, existing answer only',
                 'gold_files':{s:sha256_file(DATASET/f'golden-{s}.jsonl') for s in SPLITS},
                 'arms':{**old.get('arms',{}),**{arm:v[1] for arm,v in inputs.items()}}})
    if args.pilot:
        if len(args.arms)!=1: raise ValueError('pilot requires one arm')
        arm=args.arms[0]
        rows=inputs[arm][0]
        types=sorted({r['type'] for r in rows})
        picked=[next(r for r in rows if r['type']==t and not r.get('err')) for t in types]
        seen={r['id'] for r in picked}
        picked+=sorted([r for r in rows if r['id'] not in seen and not r.get('err')],key=lambda r:len(r['answer']),reverse=True)[:10-len(picked)]
        before=len(read_jsonl(OUT/'calls.jsonl')) if (OUT/'calls.jsonl').exists() else 0
        with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
            result=list(pool.map(lambda r:evaluate('pilot-v3',r,GOLD[r['id'].split('-')[0].lower()][r['id']],args.version,prompts,'',key),picked))
        calls=[r for r in read_jsonl(OUT/'calls.jsonl')[before:] if r.get('cache_hit') is False]
        u=[(r.get('usage') or {}).get('prompt_tokens') for r in calls]
        total=sum(x or 0 for x in u); avg=total/len(u) if u else None
        report={'n':len(result),'calls':len(calls),'input_tokens':total,'mean_input_tokens':avg,
                'errors':sum(bool(r.get('judge_err')) for r in result),'ids':[r['id'] for r in result],
                'passed':bool(avg is not None and avg<=1000 and all(x is not None for x in u) and not HALT.is_set() and not any(r.get('judge_err') for r in result))}
        write_jsonl(OUT/'pilot-v3.judged.jsonl',result)
        atomic_json(OUT/'pilot-v3.json',report); print(report,flush=True)
        return
    if not (OUT/'pilot-v3.json').exists() or not json.loads((OUT/'pilot-v3.json').read_text()).get('approved_for_v2_4'):
        raise SystemExit('pilot not passed')
    for arm,(rows,sources,retrieval) in inputs.items():
        if STOP.exists() or HALT.is_set(): raise SystemExit(HALT_REASON or 'Qwen quota stop')
        started=OUT/arm/'v2.4-start.json'; start=now()
        if started.exists(): start=datetime.datetime.fromisoformat(json.loads(started.read_text())['start_kst'])
        else: atomic_json(started,{'start_kst':kst(start)})
        print(arm,'validated v1',sum(x['v1_correct'] for x in sources.values()),'start',kst(start),flush=True)
        result=[]
        with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures={pool.submit(evaluate,arm,r,GOLD[r['id'].split('-')[0].lower()][r['id']],
                      args.version,prompts,evidence[r['id']],key):r['id'] for r in rows}
            for i,f in enumerate(cf.as_completed(futures),1):
                result.append(f.result())
                if i%25==0 or i==len(rows):
                    print(arm,i,'/',len(rows),'errors',sum(bool(x.get('judge_err')) for x in result),flush=True)
                if HALT.is_set():
                    for other in futures: other.cancel()
                    break
        byid={r['id']:r for r in result}
        original={r['id']:r for r in rows}
        for round_no in range(1,4):
            missing=[r for r in byid.values() if r.get('judge_err')]
            if not missing or HALT.is_set(): break
            write_jsonl(OUT/arm/f'failed-round-{round_no}.jsonl',
                        [{'id':r['id'],'judge_err':r['judge_err']} for r in missing])
            print(arm,'deferred retry',round_no,len(missing),'parallel',ADAPT.limit,flush=True)
            time.sleep(2**round_no)
            with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
                fs=[pool.submit(evaluate,arm,original[r['id']],GOLD[r['split']][r['id']],
                                args.version,prompts,evidence[r['id']],key) for r in missing]
                for f in cf.as_completed(fs):
                    r=f.result()
                    if byid[r['id']].get('judge_err'): byid[r['id']]=r
        result=list(byid.values())
        print(arm,'adaptive peak',ADAPT.peak,'final limit',ADAPT.limit,flush=True)
        result.sort(key=lambda r:r['id'])
        if HALT.is_set():
            write_jsonl(OUT/arm/'interrupted.jsonl',result)
            raise SystemExit(HALT_REASON or 'Qwen quota stop')
        write_jsonl(OUT/arm/'judged.jsonl',result)
        su=summary(arm,result,sources,retrieval,snap,start,args.version)
        atomic_json(OUT/arm/'summary.json',su)
        update_paired()
        print(arm,'complete',su['splits']['all']['correct'],su['usage'],flush=True)

if __name__=='__main__': main()
