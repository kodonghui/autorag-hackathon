"""Aggregate current actual per-question results. No test-set tuning; read-only."""
from pathlib import Path
import argparse, json, math, statistics, collections, datetime, hashlib
from g_rag_common import ROOT, DATASET, read_jsonl, gold_files, atomic_json, atomic_text
O=ROOT/'results'/'ALL300'
P=ROOT/'results'
splits=('dev','test')
gold={s:{q['id']:q for q in read_jsonl(DATASET/f'golden-{s}.jsonl')} for s in splits}
# Each entry names exact result artifacts; legacy S30 is fallback when expansion
# hasn't reached a dev ID. No borrowing from a different configuration.
CELLS=[
 ('A / R0-lite','A','retrieval',None,None),
 ('A / top50','A','top50','dev.top50.jsonl',None),
 ('G1','G1','retrieval','f100.retrieval.jsonl','f100.judged.jsonl'),
 ('G2','G2','retrieval','f100.retrieval.jsonl','f100.judged.jsonl'),
 ('G2-K','G2-K','retrieval','f100.retrieval.jsonl','f100.judged.jsonl'),
 ('R0 Agent','R0','agent','s30.jsonl','s30.judged.jsonl'),
 ('R1 retrieval','R1','retrieval',None,None),
 ('R1 Agent','R1','agent','s30.jsonl','s30.judged.jsonl'),
 ('R2 reference','R2','reference','reference.s30.jsonl',None),
 ('R2-in Agent','R2','agent','s30.jsonl','s30.judged.jsonl'),
 ('R3 RRF + GEN','R3','retrieval','s30.retrieval.jsonl','s30.judged.jsonl'),
 ('R3-tool Agent','R3-tool','agent','s30.jsonl','s30.judged.jsonl'),
 ('R4 Agent','R4','agent','s30.jsonl','s30.judged.jsonl'),
 ('R4-X retrieval','R4-X','retrieval','f100.retrieval.jsonl',None),
 ('R4-K retrieval','R4-K','retrieval','f100.retrieval.jsonl',None),
 ('R4-X Agent','R4-X','agent','s30.jsonl','s30.judged.jsonl'),
 ('R4-K Agent','R4-K','agent','s30.jsonl','s30.judged.jsonl'),
 ('R5 RRF + GEN','R5','judged',None,None),
 ('R5 raw Agent top25','R5','agent',None,None),
 ('R0-X retrieval','R0-X','retrieval',None,None),
 ('R0-K retrieval','R0-K','retrieval',None,None),
 ('R0-X Agent','R0-X','agent',None,None),
 ('R0-K Agent','R0-K','agent',None,None),
]
ANSWER_ARMS={'G1','G2','G2-K','R3 RRF + GEN','R5 RRF + GEN'}
NO_ANSWER={'A / R0-lite','A / top50','R1 retrieval','R2 reference','R4-X retrieval','R4-K retrieval','R0-X retrieval','R0-K retrieval'}
sources={}
problems=[]
def read(path,split):
    if not path.exists():return {}
    data=path.read_bytes()
    rr=[]
    for line in data.splitlines():
        try: rr.append(json.loads(line))
        except json.JSONDecodeError:
            # A concurrently-written final partial line isn't counted.
            problems.append(f'{path}: incomplete JSON line')
    ans={}
    for r in rr:
        if r.get('id') not in gold[split]:
            problems.append(f'{path}: unexpected ID {r.get("id")}');continue
        q=gold[split][r['id']]
        if r['id'] in ans:
            problems.append(f'{path}: duplicate {r["id"]}');continue
        g=gold_files(q)
        docs=r.get('docs') or []
        if sorted(set(x.lstrip('/') for x in r.get('gold',[])))!=g or r.get('need')!=len(g) or r.get('hit')!=len(set(docs)&set(g)):
            problems.append(f'{path}: mismatched gold/hit {r["id"]}');continue
        ans[r['id']]=r
    sources[str(path)]={'n':len(ans),'sha256':hashlib.sha256(data).hexdigest()}
    return ans
def merge(paths,split):
    ans={}
    for p in paths: ans.update(read(p,split))
    return ans
def data(cell,split):
    label,arm,kind,legacy,legacy_j=cell
    x=O/arm
    r_paths=[]
    j_paths=[]
    if split=='dev' and legacy:r_paths.append(P/arm/legacy)
    if split=='dev' and legacy_j:j_paths.append(P/arm/legacy_j)
    if kind=='retrieval':
        r_paths += [x/f'{split}.retrieval.jsonl']
        if arm in ['G1','G2','G2-K','R3']:
            if arm=='R3':
                r_paths += [x/f'{split}.jsonl']
            j_paths += [x/f'{split}.judged.jsonl']
    elif kind=='agent':
        r_paths += [x/f'{split}.agent.jsonl']
        if arm=='R5': j_paths += [x/f'{split}.agent.judged.jsonl']
        else: j_paths += [x/f'{split}.judged.jsonl',x/f'{split}.agent.judged.jsonl']
    else:
        r_paths += [x/f'{split}.{kind}.jsonl']
        if kind=='judged':j_paths += r_paths
    r=merge(r_paths,split); j=merge(j_paths,split)
    # Generation output can supply retrieval only when the ranking matches
    # the same configured arm and retrieval result has not been written yet.
    for qid,row in j.items():r.setdefault(qid,row)
    return r,j

def wilson(k,n):
    if n==0:return None
    z=1.959963984540054; p=k/n; d=1+z*z/n
    mid=(p+z*z/(2*n))/d; half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,mid-half),min(1,mid+half)]

def mcnemar(a,b):
    ids=a.keys()&b.keys()
    if not ids:return None
    up=sum(a[x] and not b[x] for x in ids); down=sum(b[x] and not a[x] for x in ids)
    n=up+down
    p=1.0 if not n else min(1,2*sum(math.comb(n,k) for k in range(min(up,down)+1))/2**n)
    return {'paired_n':len(ids),'up':up,'down':down,'delta_pp':100*(up-down)/len(ids),'p_exact':p}
def vector_metric(r,j,metric):
    if metric=='accuracy':return {id:bool(v.get('verdict')=='correct' and not v.get('err') and not v.get('judge_err')) for id,v in j.items()}
    return {id:bool(not v.get('err') and (v['hit']==v['need'] if metric=='hit_all' else v['hit']>0)) for id,v in r.items() if v['need']>0}

def result(r,j,expected):
    out={'n':len(r),'target_n':expected,'search_errors':sum(bool(x.get('err')) for x in r.values()),'judge_n':len(j),
         'judge_errors':sum(bool(x.get('judge_err') or x.get('err')) or x.get('verdict') not in ('correct','partial','wrong') for x in j.values()),
         'partial':sum(x.get('verdict')=='partial' and not x.get('judge_err') and not x.get('err') for x in j.values())}
    for metric in ('hit_all','hit_any','accuracy'):
        v=vector_metric(r,j,metric); k=sum(v.values()); n=len(v)
        out[metric]={'k':k,'n':n,'ci95':wilson(k,n),'rate':k/n if n else None}
    ms=[r['ms'] for r in r.values() if isinstance(r.get('ms'),(int,float))]
    out['median_retrieval_or_agent_ms']=statistics.median(ms) if ms else None
    genms=[x['ms']+x['gen_ms'] for x in j.values() if isinstance(x.get('gen_ms'),(int,float))]
    if genms:out['median_retrieval_plus_generation_ms']=statistics.median(genms)
    return out

def fmt_metric(m):
    if not m['n']:return '—'
    lo,hi=m['ci95'];return f'{m["k"]}/{m["n"]} ({100*m["rate"]:.1f}%; {100*lo:.1f}–{100*hi:.1f})'
def fmt_pair(x):
    if not x:return '—'
    return f'{x["delta_pp"]:+.1f}pp; p={x["p_exact"]:.3g}; n={x["paired_n"]}'

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    data_by={c[0]:{s:data(c,s) for s in splits} for c in CELLS}
    for label,split_map in data_by.items():
        split_map['all']=({**split_map['dev'][0],**split_map['test'][0]},{**split_map['dev'][1],**split_map['test'][1]})
    comparisons={'R4-K retrieval':'R4-X retrieval','R4-K Agent':'R4-X Agent',
                 'R0-K retrieval':'R0-X retrieval','R0-K Agent':'R0-X Agent',
                 'G2-K':'G2','R1 Agent':'R0 Agent','R2-in Agent':'R0 Agent','R3-tool Agent':'R0 Agent',
                 'R3 RRF + GEN':'R0 Agent','R4 Agent':'R0 Agent','R5 RRF + GEN':'R0 Agent'}
    all_results={}
    for label,split_map in data_by.items():
        all_results[label]={}
        for s,(r,j) in split_map.items():
            out=result(r,j,300 if s=='all' else len(gold[s]))
            if label not in NO_ANSWER:out['accuracy_target_n']=out['target_n']
            out['paired']={}
            for metric in ('hit_all','hit_any','accuracy'):
                base='G2' if metric=='accuracy' else 'A / R0-lite'
                br,bj=data_by[base][s]
                v=vector_metric(r,j,metric); bv=vector_metric(br,bj,metric)
                out['paired'][metric]={'baseline':base,**(mcnemar(v,bv) or {})}
                if label in comparisons:
                    ref=comparisons[label];rr,rj=data_by[ref][s]
                    out['paired'][metric]['matched_control']={'baseline':ref,**(mcnemar(v,vector_metric(rr,rj,metric)) or {})}
            all_results[label][s]=out
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec='seconds')
    budget=[]
    bp=O/'budget-monitor.jsonl'
    if bp.exists():
        for line in bp.read_text().splitlines():
            try: budget.append(json.loads(line))
            except json.JSONDecodeError:pass
    con={}
    for label,arm,kind,*_ in CELLS:
        if kind!='agent' and label!='R5 RRF + GEN':continue
        con[label]={}
        for s in splits:
            p=O/arm/f'{s}.agent.jsonl.concurrency.jsonl'
            if p.exists():
                try:
                    waves=read_jsonl(p)
                    con[label][s]={'waves':len(waves),'min':min(w['concurrency'] for w in waves),'max':max(w['concurrency'] for w in waves)}
                except Exception:pass
    obj={'snapshot_kst':now,'results':all_results,'concurrency':con,'sources':sources,'validation_problems':problems,'budget_latest':budget[-1] if budget else None}
    atomic_json(a.out/'aggregate.json',obj)
    lines=['# 1,062개 원본 문서 검색 실험 — 300문항 집계',f'집계 시각: {now}. dev 100, test 200, 합계 300. 설정: [FREEZE.md](FREEZE.md).',
    '검색 지표는 근거가 있는 문항만, 답 정확도는 채점 결과가 기록된 실제 문항 전체를 분모로 사용합니다. 오류는 성공으로 치지 않습니다. 괄호: 비율 및 Wilson 95% 신뢰구간(%). 미완은 실제 측정 n/목표 n입니다.',
    '비교 기준: 검색 A/R0-lite, 정확도 G2. Δ와 p는 같은 분할·같은 문항 ID의 정답 여부만 비교한 paired exact 양측 McNemar (다중비교 보정 없음); 비교 n은 paired n. Kiwi 대조군 및 Agent R0 비교는 별도 표.',
    'A/top50 및 R5 raw Agent top25는 후보 풀/원시 답으로, top5 검색과 직접 우열 비교하지 않습니다. G1 검색 test 지연은 질의 임베딩 배치 후 cosine 순위 계산 시간; dev는 기존 배치 임베딩 지연 포함 여부가 달라 직접 시간 비교하지 않습니다.']
    for s in ('all','dev','test'):
        lines += [f'\n## {s} 결과', '| 칸 | 검색 n | 답 n | hit_all | hit_any | 정확도 | partial | 검색/채점 오류 | Δ hit_all·p | Δ hit_any·p | Δ 정확도·p | 지연 중앙값(ms) |',
        '|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|']
        for label, ares in all_results.items():
            x=ares[s]; n=x['n']; target=x['target_n']; jn=x['judge_n']
            sn=f'{n}/{target}'+(' 미완' if n<target else '')
            ja='—' if label in NO_ANSWER else f'{jn}/{target}'+(' 미완' if jn<target else '')
            pairs=[]
            for metric in ('hit_all','hit_any','accuracy'):
                xx=x['paired'][metric]
                pairs.append(fmt_pair(xx if 'paired_n' in xx and xx['baseline']!=label else None))
            latency=x.get('median_retrieval_plus_generation_ms',x['median_retrieval_or_agent_ms'])
            lines.append('| '+' | '.join([label,sn,ja,fmt_metric(x['hit_all']),fmt_metric(x['hit_any']),fmt_metric(x['accuracy']),str(x['partial']) if jn else '—',f'{x["search_errors"]}/{x["judge_errors"] if jn else "—"}',*pairs,f'{latency:.0f}' if latency is not None else '—'])+' |')
    lines += ['\n## 대응 대조군과의 차이 (동일 문항)', '| 칸 | 대조군 | split | hit_all Δ/p/n | hit_any Δ/p/n | accuracy Δ/p/n |','|---|---|---|---|---|---|']
    for label,base in comparisons.items():
        for s in ('all','dev','test'):
            x=all_results[label][s]
            metrics=[fmt_pair(p if 'paired_n' in p else None) for p in (x['paired'][m].get('matched_control',{}) for m in ('hit_all','hit_any','accuracy'))]
            lines.append(f'| {label} | {base} | {s} | '+ ' | '.join(metrics)+' |')
    lines += ['\n## 실행 자원·비용', '실행 시작 전/Phase 3 준비 시점 자원: [resources.txt](resources.txt).', '| Agent 칸 | dev 동시 실행 범위 | test 동시 실행 범위 |','|---|---|---|']
    for label,x in con.items():
        vals=[f'{x[s]["min"]}–{x[s]["max"]} (wave {x[s]["waves"]})' if s in x else '미확인/미실행' for s in splits]
        lines.append(f'| {label} | '+ ' | '.join(vals)+' |')
    if budget:
        b=budget[-1];lines.append('\n최근 사용량 스냅샷: `'+json.dumps(b,ensure_ascii=False)+'`. 가격 출처: 사용량 report.py의 Alibaba Cloud Singapore International 단가. 실제 청구는 미확인.')
    lines+=['\n## 증거 파일', '아래 파일의 실제 행을 검증하고 합산했습니다. [aggregate.json](aggregate.json)에 파일 SHA-256/문항 수, Wilson 구간, discordant pair counts, 비교 n을 기록했습니다.', '| 파일 | 검증 행 n |','|---|---:|']
    for path,x in sorted(sources.items()):lines.append(f'| `{path}` | {x["n"]} |')
    lines += ['\n검증 문제: '+('; '.join(problems) if problems else '없음(질문 ID, 근거 파일 집합, hit 재계산).')]
    atomic_text(a.out/'REPORT.md','\n'.join(lines)+'\n')
if __name__=='__main__':main()
