"""V2 knowledge extraction and retrieval, independent of AutoRAG and live indexes.

API: KnowledgeTable().search(question, limit=50), KnowledgeGraph().search(...)
return ranked shared chunk IDs, suitable for RRF with baseline retrieval.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from collections import defaultdict, Counter
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
import hashlib
import fcntl
import json
import os
from pathlib import Path
import random
import re
import signal
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.request

ROOT = Path('/home/orca/work/qwen-exp/results/V2')
OUT = ROOT / 'KG'
READY = ROOT / '_ready'
MODEL = 'qwen3.7-plus'
CALLER = 'exp:v2-kg'  # usage relay requires exp: prefix
BASE = 'http://127.0.0.1:18765/' + CALLER + '/compatible-mode/v1'
SHARED_STOP = ROOT.parent.parent / 'agent-budget-stop.json'
DEMO = ROOT.parent.parent / 'agent-demo-slots'
KST = timezone(timedelta(hours=9))
DEMO_END = datetime(2026, 12, 10, 17, 10, tzinfo=KST).timestamp()
TABLE_PROMPT = Path(__file__).with_name('v2_kg_table_prompt.txt').read_text()
GRAPH_PROMPT = """너는 업무 인수인계 문서의 근거 있는 사실만 추출한다. JSON만 출력한다.
사업, 거래처(총판), 고객사, 품목, 계약, 사람, 일정, 장소, 장비, 발주, 값 엔터티를 식별한다.
사업번호와 사실의 주인(entity)을 적고 문서에 적힌 라벨을 relation으로 유지한다.
발주번호, 납품장소, 서비스 태그, 구축 시작·종료, 검수일·결과, 점검일, 후속 조치, 고객사, 총판·담당, 대당 전력, 계약, 승인, 소속 및 가격·수량·납품일·사양·품목 값을 빠짐없이 포함한다.
날짜는 YYYY-MM-DD. 금액은 숫자만, 단위는 unit에. 서로 다른 일정 라벨을 바꾸지 않는다.
같은 사실의 이전 값과 변경 이유가 명시되어 있으면 그 사실 줄에 previous_value와 reason을 넣는다. 승인자·소속도 명시된 것만 추출한다.
값·이유의 주인을 동일 엔터티로 유지한다. 근거 없는 추론, 다른 문서 내용, 예시의 값은 쓰지 않는다.
형식: {"rows":[{"project":"PJ-001","entity_type":"사업|거래처|고객사|품목|계약|사람|일정|장소|장비|발주|값","entity":"사실의 주인 이름","relation":"라벨","value":"값","unit":null,"date":null,"previous_value":null,"reason":null,"status":"확정|제안|취소|언급","target_type":null}]}
값이 조직·사람·품목·계약 등 식별 가능한 엔터티이면 target_type에 그 유형을 적는다. 그 외에는 null. 모르는 필드는 null, 해당 사실 없으면 {"rows":[]}."""
PROMPTS = {'table': ('kt-v2', TABLE_PROMPT), 'graph': ('kg-v2-1', GRAPH_PROMPT)}
PROJECT = re.compile(r'PJ-\d{3}', re.I)
FIELDS = {'table': ('project','item','value','date','previous_value','reason','status'),
          'graph': ('project','entity_type','entity','relation','value','unit','date',
                    'previous_value','reason','status','target_type')}
UNIFIED_PROMPT = """업무 인수인계 자료의 현재 청크에서 명시된 사실만 추출한다. JSON만 출력한다.
표와 그래프에 공통으로 쓰는 행: 대상, 항목, 값, 날짜, 이전 값, 이유, 상태, 행동 주체, 관계 대상, 근거. 
1. 사업번호(project), 주인(entity), 유형(entity_type: 사업|거래처|고객사|품목|계약|사람|일정|장소|장비|발주|값|문서)을 식별한다. 모든 명시된 업무 항목을 독립 행으로 만들고 라벨을 relation에 그대로 쓴다. 문서 표의 항목|내용, 필드: 값 형식을 읽는다.
2. 매입/매출 단가/공급가를 분리하고 수량, 품목, 사양, 정확한 납품일, 구축 시작·종료, 검수일·결과, 점검일, 발주번호, 납품장소, 서비스 태그 전체, 고객사·총판·각 담당, 출발장소, 전력, 후속 조치, 계약, 승인 등을 빠짐없이 추출한다. 다른 일정 라벨로 바꾸지 않는다. 날짜 YYYY-MM-DD, 금액 숫자, 단위 unit.
3. 값 변경은 이전 값과 변경 이유를 동일 사실 행에 저장한다. 누가(actor), 무엇을(relation/value), 누구와(target), 왜(reason)를 적고 승인·소속·근거 메일은 별도 관계 행으로도 추출한다. 문서에 있는 관련 문서 이름만 linked_document에 기록한다.
4. 각 청크의 명시된 사실을 짧은 사업·문서 단위 요약 행(relation=요약)으로도 하나 만든다. 요약이 다른 항목 행을 대체하지 않는다. 문서 버전·보관 사본·비밀/접근 제한 표기가 있을 때 별도 행으로 보존한다. 비밀 값 자체를 요약하지 않는다. 기록에 없는 값이나 부재는 지어내지 않는다.
형식: {"rows":[{"project":"PJ-001","entity_type":"사업","entity":"사업 또는 사실 주인 이름","relation":"원문 라벨","value":"값","unit":null,"date":null,"previous_value":null,"reason":null,"status":"확정|제안|취소|언급","target_type":null,"actor":null,"target":null,"linked_document":null}]}
값이나 관계 대상이 식별 가능한 엔터티이면 target_type을 적는다. 모르는 칸은 null. 값이 없으면 {"rows":[]}."""
PROMPTS['unified']=('kg-v2-2', UNIFIED_PROMPT)
FIELDS['unified']=FIELDS['graph']+('actor','target','linked_document')
INPUT_CAP=2500
LEASE_TOTAL=100
RECORDING_RESERVED=2
LEASE_CONFIG=READY/'lease-control.json'
ALIASES = {
    '수량':'장비수량', '대상수량':'장비수량', '장비수량':'장비수량',
    '규격':'사양', '검수일자':'검수일', '납품일자':'납품일', '납품위치':'납품장소',
    '고객':'고객사', '총판사':'총판', '거래처':'총판', '점검일자':'점검일',
    '설치시작':'구축시작', '서비스태그번호':'서비스태그',
}

def read_rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def dump(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + f'.{threading.get_ident()}.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)

def dump_rows(path, rows):
    path = Path(path)
    tmp = path.with_suffix('.tmp')
    with tmp.open('w') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    tmp.replace(path)

def normalize(v):
    s = unicodedata.normalize('NFKC', str(v or '')).casefold()
    return re.sub(r'[\s(),㈜]+', '', s.replace('(주)', '').replace('주식회사',''))

def relation(v):
    s = normalize(v)
    return ALIASES.get(s, s)

def terms(v):
    s = str(v or '').casefold()
    return set(re.findall(r'[^\W_]+', s)) | {
        w[i:i+2] for w in re.findall('[가-힣]+', s) for i in range(len(w)-1)}

def canonical_source(s):
    s = str(s).replace('\\', '/')
    if '/documents/' in s:
        return 'documents/' + s.split('/documents/', 1)[1]
    return s if s.startswith('documents/') else 'documents/' + s.lstrip('/')

def chunks(path):
    records = read_rows(path)
    result = []
    for r in records:
        cid = next((r[k] for k in ('chunk_id','id','chunkId') if k in r), None)
        source = next((r[k] for k in ('source','path','doc','document','file','doc_path','source_path') if k in r), None)
        content = next((r[k] for k in ('text','content','chunk','body') if k in r), None)
        if cid is None or not isinstance(source,str) or not isinstance(content,str) or not 0 < len(content) <= 1000:
            raise ValueError('unexpected shared chunk record schema/size: ' + str(list(r)))
        result.append({'chunk_id':cid,'source':canonical_source(source),'text':content})
    assert len({r['chunk_id'] for r in result}) == len(result) and result
    return result

class Stop(RuntimeError):
    pass

stop = threading.Event()
guard_lock = threading.Lock()
spent = 0.0
inflight = 0
reserved = 0
peak_inflight = 0
rate_limited = 0
reserve = .010  # 2500 input + 5000 output at public prices, rounded up
LIMIT = 6

def usage_report():
    data = json.loads(subprocess.check_output(
        ['python3','/home/orca/work/qwen-usage/report.py','--live-only','--json']))
    return data['by_caller'].get(CALLER, {})

def guard():
    if stop.is_set() or SHARED_STOP.exists():
        raise Stop('quota/payment/shared stop or local stop')

def lease_active():
    return not (READY/'lease-released').exists()

def lease_config():
    try:
        return json.loads(LEASE_CONFIG.read_text())
    except (FileNotFoundError,json.JSONDecodeError):
        # Fail closed to original shared limit until lead supplies config.
        return {'total':8,'recording_reserved':2,'worker_max':4}

def global_429_guard():
    """Share one control file, with cooldown to avoid repeated halving."""
    log=Path('/home/orca/work/qwen-usage/usage.jsonl')
    now=datetime.now(KST)
    with log.open('rb') as f:
        f.seek(max(0,log.stat().st_size-2_000_000))
        lines=f.read().splitlines()
    count=0
    total_calls=0
    for line in lines:
        try:
            r=json.loads(line)
            if str(r.get('caller','')).startswith('exp:v2-') or r.get('caller')=='exp:judge-v3':
                if 0 <= (now-datetime.fromisoformat(r['time'])).total_seconds() <= 60:
                    total_calls+=1
                    count+=int(r.get('http_status')==429)
        except (ValueError,KeyError):
            pass
    cfg=lease_config()
    if count<=int(cfg.get('limit429_per_minute',10)):
        return
    with (READY/'lease-control.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        cfg=lease_config()
        stamp=cfg.get('last_reduced_kst')
        if stamp:
            if (now-datetime.fromisoformat(stamp)).total_seconds()<60:
                return
        prev=int(cfg['total'])
        new=max(int(cfg.get('recording_reserved',2))+1,prev//2)
        if new==prev:
            return
        cfg.update(total=new,updated_kst=now.isoformat(),changed_at=now.isoformat(),
                   last_reduced_kst=now.isoformat(),reason=f'429 global last minute: {count}/{total_calls}')
        dump(LEASE_CONFIG,cfg)
        with (OUT/'lease-adjustments.jsonl').open('a') as f:
            f.write(json.dumps({'at':now.isoformat(),'previous':prev,'total':new,'429':count,'calls':total_calls})+'\n')
        print(f'global 429: {count}/{total_calls} last minute; lease {prev}->{new} at {now.isoformat()}',flush=True)

@contextmanager
def budget_reservation():
    """Wait for conservative in-flight reservations to clear, not abort the run."""
    global reserved
    while True:
        guard()
        with guard_lock:
            if spent+reserve>LIMIT:
                stop.set()
                raise Stop('estimated USD cap')
            if spent+(reserved+1)*reserve<=LIMIT:
                reserved+=1
                break
        time.sleep(.05+random.random()*.1)
    try:
        yield
    finally:
        with guard_lock:
            reserved-=1

@contextmanager
def lease():
    # Same exclusive-create lease protocol as agent_eval.mjs. Never unlink a
    # slot belonging to a different process. Only during protected window.
    path = None
    try:
        DEMO.mkdir(mode=0o700, exist_ok=True)
        while lease_active() and path is None:
            guard()
            cfg=lease_config()
            slots=list(range(int(cfg.get('recording_reserved',2)),int(cfg['total'])))
            random.shuffle(slots)
            for i in slots:
                candidate = DEMO / str(i)
                try:
                    fd = os.open(candidate, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
                except FileExistsError:
                    continue
                path = candidate
                with os.fdopen(fd, 'w') as f:
                    json.dump({'pid':os.getpid(),'at':datetime.now(KST).isoformat()}, f)
                break
            if path is None:
                time.sleep(.25 + random.random()*.25)
        yield
    finally:
        if path is not None:
            path.unlink()

def extract_one(mode, chunk):
    global spent, inflight, peak_inflight, rate_limited
    version, prompt = PROMPTS[mode]
    # Exact table prompt and user-message framing, with only the input changed
    # from canonical parsed full document to the shared chunk.
    name = chunk['source'].removeprefix('documents/')
    user = '문서 이름: ' + name + '\n---\n' + chunk['text']
    identity = [mode,chunk['chunk_id'],digest(user),MODEL,version,digest(prompt)]
    cp = OUT / mode / 'cache' / (digest(json.dumps(identity, ensure_ascii=False)) + '.json')
    if cp.exists():
        cached = json.loads(cp.read_text())
        return cached['rows'], True
    body = {'model':MODEL,'temperature':0,'enable_thinking':False,
            'response_format':{'type':'json_object'},'max_tokens':5000 if mode=='unified' else 4000,
            'messages':[{'role':'system','content':prompt},{'role':'user','content':user}]}
    for attempt in range(1):
        guard()
        with budget_reservation(),lease():
            with guard_lock:
                guard()
                inflight += 1
                peak_inflight=max(peak_inflight,inflight)
            try:
                req = urllib.request.Request(BASE+'/chat/completions',
                        data=json.dumps(body).encode(),
                        headers={'Content-Type':'application/json',
                                 'Authorization':'Bearer '+os.environ['QWEN_API_KEY']})
                with urllib.request.urlopen(req,timeout=150) as r:
                    result = json.load(r)
                u = result.get('usage', {})
                cost = (u['prompt_tokens']*.4 + u['completion_tokens']*1.6)/1e6
                with guard_lock:
                    spent += cost
                    if spent >= LIMIT:
                        stop.set()
                    if mode=='unified' and u['prompt_tokens']>INPUT_CAP:
                        stop.set()
                        raise Stop(f'unified extraction input tokens {u["prompt_tokens"]} exceeded cap {INPUT_CAP}')
                if result['choices'][0]['finish_reason'] != 'stop':
                    raise ValueError('incomplete extraction output')
                rows = json.loads(result['choices'][0]['message']['content'])['rows']
                if not isinstance(rows,list):
                    raise ValueError('rows not a list')
                cleaned = []
                skipped = 0
                for row in rows:
                    if not isinstance(row,dict):
                        raise ValueError('invalid extracted row')
                    if row.get('value') is None:
                        if mode!='unified':
                            raise ValueError('invalid extracted row')
                        # Empty values are not facts. Preserve a count, rather
                        # than converting null to a literal or discarding other
                        # valid rows from the same response.
                        skipped += 1
                        continue
                    rr = {k:row.get(k) for k in FIELDS[mode]}
                    rr.update(chunk_id=chunk['chunk_id'],source=chunk['source'])
                    if mode in ('graph','unified'):
                        p = PROJECT.search(rr['source'])
                        if p:
                            rr['project_extracted'] = rr['project']
                            rr['project'] = p.group().upper()
                        rr['relation_norm'] = relation(rr['relation'])
                        rr['doc_type'] = Path(rr['source']).stem
                        if mode=='unified':
                            rr['item']=rr['relation']
                    cleaned.append(rr)
                dump(cp, {'identity':identity,'usage':u,'cost_usd_before_cache':cost,
                          'skipped_null_value_rows':skipped,'rows':cleaned})
                return cleaned, False
            except urllib.error.HTTPError as e:
                from qwen_quota_guard import detect
                if detect(e.code,e.read(),CALLER):
                    stop.set()
                    raise Stop(f'Qwen quota/auth/payment: HTTP {e.code}') from None
                if e.code == 429:
                    with guard_lock:
                        rate_limited += 1
                    global_429_guard()
                raise RuntimeError(f'HTTP {e.code}') from None
            except (ValueError,KeyError,IndexError,TimeoutError,urllib.error.URLError) as e:
                raise RuntimeError('response schema, parsing or transport failed') from None
            finally:
                with guard_lock:
                    inflight -= 1
        time.sleep(3 * (2**attempt))
    raise RuntimeError('retry exhausted')

def extract(mode, records):
    global spent, peak_inflight
    start=time.monotonic()
    folder = OUT / mode
    (folder/'cache').mkdir(parents=True,exist_ok=True)
    stats = Counter()
    by_id = {}
    errors=[]
    # 17:10: a continuously filled executor queue, not an N-call barrier.
    # Shared lease bounds actual calls; retry only unresolved chunks.
    workers=min(40,int(lease_config().get('worker_max',40)))
    def progress(active,before,round_number):
        global spent
        with (folder/'concurrency.jsonl').open('a') as f:
            f.write(json.dumps({'at':datetime.now(KST).isoformat(),'active':active,
                    'peak_actual_inflight':peak_inflight,'inflight_now':inflight,
                    'method':'sliding','protected':lease_active(),'429':rate_limited-before,
                    'completed':len(by_id),'round':round_number})+'\n')
        report=usage_report()
        with guard_lock:
            spent=max(spent,float(report.get('estimated_usd_before_context_cache_adjustment') or 0))
        print(f'{mode}: {len(by_id)}/{len(records)}, spent USD {spent:.4f}, sliding workers {active}, rate_limited {rate_limited-before}',flush=True)
    def consume(ex, batch,active,before,round_number):
        # Submit once to a bounded executor; each thread immediately dequeues
        # the next chunk when its previous response completes.
        futures={ex.submit(extract_one, mode, c):c for c in batch}
        n=0
        for fut in concurrent.futures.as_completed(futures):
            c=futures[fut]
            try:
                rows, cached=fut.result()
                by_id[c['chunk_id']]=rows
                stats['cached' if cached else 'calls'] += 1
            except Exception as exc:
                errors.append({'chunk_id':c['chunk_id'],'error_type':type(exc).__name__,
                               'message':str(exc) if isinstance(exc,(Stop,RuntimeError)) else 'details suppressed'})
            n+=1
            if n%60==0:
                progress(active,before,round_number)
                if errors:
                    dump(folder/'retry-pending.json',{'round':round_number,'errors':errors})
            if stop.is_set():
                for f in futures:
                    f.cancel()
    for round_number in range(4):
        pending=[c for c in records if c['chunk_id'] not in by_id]
        if not pending or stop.is_set() or SHARED_STOP.exists():
            break
        if round_number:
            time.sleep(5*2**(round_number-1))
        errors=[]
        active=max(1,min(workers,int(lease_config().get('worker_max',60))))
        before=rate_limited
        peak_inflight=0
        with concurrent.futures.ThreadPoolExecutor(active) as ex:
            consume(ex,pending,active,before,round_number)
        if rate_limited-before>=max(3,len(pending)//10):
            workers=max(1,active//2)
        progress(active,before,round_number)
        if errors:
            dump(folder/'retry-pending.json',{'round':round_number,'errors':errors})
    rows = [r for c in records for r in by_id.get(c['chunk_id'],[])]
    dump_rows(folder/'rows.jsonl',rows)
    data={'mode':mode,'version':PROMPTS[mode][0],'prompt_sha256':digest(PROMPTS[mode][1]),
          'model':MODEL,'temperature':0,'chunks_total':len(records),'chunks_done':len(by_id),
          'rows':len(rows),'stats':dict(stats),'errors':errors,'wall_s':time.monotonic()-start,
          'cumulative_estimated_usd_before_cache':spent}
    if mode in ('graph','unified'):
        data['project_path_mismatches']=sum(
            normalize(r.get('project_extracted'))!=normalize(r.get('project')) for r in rows)
        data['relation_counts']=dict(Counter(r['relation_norm'] for r in rows))
        data['entity_type_counts']=dict(Counter(r['entity_type'] for r in rows))
    dump(folder/'stats.json',data)
    if len(by_id)!=len(records) or errors:
        raise Stop(f'{mode} incomplete: {len(by_id)}/{len(records)}, {len(errors)} errors')
    return data

class KnowledgeTable:
    def __init__(self,path=OUT/'table/rows.jsonl'):
        self.rows=read_rows(path)
        self.by_project=defaultdict(list)
        for r in self.rows:
            self.by_project[r['project']].append(r)
    def ranked_rows(self, question):
        explicit=list(dict.fromkeys(p.upper() for p in PROJECT.findall(question)))
        value_text=PROJECT.sub(' ',question)
        matches=defaultdict(set)
        for r in self.rows:
            v=str(r['value'])
            if len(v)>=2 and v in value_text and r['project']:
                matches[r['project']].add(v)
        by_value=sorted(matches,key=lambda p:(-len(matches[p]),-sum(len(v) for v in matches[p]),p))
        projects=list(dict.fromkeys([p for p in explicit if p in self.by_project]+by_value))[:3]
        rows=[r for p in projects for r in self.by_project[p]]
        # Preserve existing v2 rank: lexical item overlap then newest date.
        rows.sort(key=lambda r:(r['source'],str(r['item']),str(r['value']),str(r['chunk_id'])))
        return sorted(rows,key=lambda r:(len(terms(question)&terms(r['item'])),str(r['date'] or '')),reverse=True)
    def search(self,question,limit=50):
        return list(dict.fromkeys(r['chunk_id'] for r in self.ranked_rows(question)))[:limit]

class KnowledgeGraph:
    """Entity -> neighboring entity/fact -> evidence chunk.

    Relation edge attributes retain value, previous value, reason and provenance.
    Non-global literal facts attach to their scoped subject; names merge by
    type + NFKC normalization, except people/model names scoped to project.
    """
    def __init__(self,path=OUT/'graph/rows.jsonl'):
        self.rows=read_rows(path)
        self.adj=defaultdict(set)
        self.incident=defaultdict(set)
        self.names={}
        self.fact_edges=[]
        for i,r in enumerate(self.rows):
            p=('사업',normalize(r['project']))
            self.names[p]=str(r['project'])
            subject_type=r.get('entity_type') or '사업'
            subject=self.entity(subject_type,r.get('entity') or r['project'],r['project'])
            if subject_type=='사업' or not r.get('entity'):
                subject=p
            self.names[subject]=str(r.get('entity') or r['project'])
            self.adj[p].add(subject)
            self.adj[subject].add(p)
            self.incident[p].add(i)
            self.incident[subject].add(i)
            target=None
            if r.get('target_type'):
                target_name=r.get('target') or r['value']
                target=self.entity(r['target_type'],target_name,r['project'])
                self.names[target]=str(target_name)
                self.adj[subject].add(target)
                self.adj[target].add(subject)
                self.incident[target].add(i)
            if r.get('actor'):
                actor=self.entity('사람',r['actor'],r['project'])
                self.names[actor]=str(r['actor'])
                self.adj[subject].add(actor)
                self.adj[actor].add(subject)
                self.incident[actor].add(i)
            self.fact_edges.append({'from':subject,'to':target,'project':p,'relation':r['relation'],
                'value':r['value'],'previous_value':r.get('previous_value'),'reason':r.get('reason'),
                'source':r.get('source'),'chunk_id':r['chunk_id'],'row_id':i})
    @staticmethod
    def entity(kind,name,project):
        kind={'총판':'거래처','고객':'고객사'}.get(kind,kind)
        return (kind,normalize(name),normalize(project)) if kind in ('사람','품목','계약','발주','장비','값','일정','장소') else (kind,normalize(name))
    def entities(self,question):
        q=normalize(question)
        explicit={normalize(x) for x in PROJECT.findall(question)}
        roots={n for n,s in self.names.items() if n[0]=='사업' and n[1] in explicit}
        roots|={n for n,s in self.names.items() if len(normalize(s))>=3 and normalize(s) in q
                and (n[0]!='사업' or n[1] in explicit)}
        return roots,explicit
    def ranked_rows(self,question,hops=2):
        assert hops in (1,2)
        roots,explicit=self.entities(question)
        distances={n:0 for n in roots}
        frontier=set(roots)
        for d in range(1,hops+1):
            frontier={v for u in frontier for v in self.adj[u] if v not in distances}
            distances.update((n,d) for n in frontier)
        ids={}
        for n,d in distances.items():
            for i in self.incident[n]:
                ids[i]=min(d,ids.get(i,d))
        # Explicit project constrains results even when a company is shared.
        ids={i:d for i,d in ids.items() if not explicit or normalize(self.rows[i]['project']) in explicit}
        qt=terms(question)
        def rank(i):
            r=self.rows[i]
            # Reward relation match, then entity and value overlap. A reason
            # question gives existing reason-bearing edges a deterministic boost.
            rel=relation(r['relation'])
            score=4*len(qt & terms(r['relation']))+2*len(qt & terms(rel))+len(qt & terms(r['entity']))+len(qt & terms(r['value']))
            if ('이유' in question or '변경' in question) and r.get('reason'):
                score+=4
            # newest date is final textual tie break before stable row index
            return score,-ids[i],str(r.get('date') or ''),-i
        return [self.rows[i] for i in sorted(ids,key=rank,reverse=True)]
    def search(self,question,limit=50,hops=2):
        return list(dict.fromkeys(r['chunk_id'] for r in self.ranked_rows(question,hops)))[:limit]

def graph_export():
    g=KnowledgeGraph()
    edges=[]
    for a,neighbors in g.adj.items():
        for b in neighbors:
            if a<b:
                edges.append({'from':a,'to':b,'relation':'연결'})
    dump(OUT/'graph/graph.json',{'nodes':[{'id':n,'name':s} for n,s in sorted(g.names.items())],
                                 'adjacency':sorted(edges,key=lambda e:(e['from'],e['to'])),
                                 'facts':g.rows,'fact_edges':g.fact_edges})

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--chunks',type=Path,default=ROOT/'chunks.jsonl')
    p.add_argument('--mode',choices=['table','graph','both'],default='both')
    p.add_argument('--query')
    a=p.parse_args()
    if a.query:
        print(json.dumps((KnowledgeTable() if a.mode=='table' else KnowledgeGraph()).search(a.query),ensure_ascii=False))
        return
    # A cooperative pause prevents new calls, while already in-flight calls
    # finish and atomically persist their response cache and release leases.
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    global spent
    report=usage_report()
    spent=float(report.get('estimated_usd_before_context_cache_adjustment') or 0)
    records=chunks(a.chunks)
    for mode in (('table','graph') if a.mode=='both' else (a.mode,)):
        data=extract(mode, records)
        if mode=='graph':
            graph_export()
        cls=KnowledgeTable if mode=='table' else KnowledgeGraph
        instance=cls()
        assert all(r['chunk_id'] in {c['chunk_id'] for c in records} for r in instance.rows)
        dump(READY/f'kg-{mode}.done',{'rows':str(OUT/mode/'rows.jsonl'),
             'module':str(Path(__file__).resolve()),'class':cls.__name__,
             'function':'search(question, limit=50) -> list[shared chunk_id]',
             'chunks_sha256':hashlib.sha256(a.chunks.read_bytes()).hexdigest(),**data})
        subprocess.run(['orca','bot','item','comment','319','--text',f'V2 KG {mode}: {len(records)}/{len(records)} 청크, {data["rows"]}행 추출 완료'],check=False)

if __name__=='__main__':
    main()
