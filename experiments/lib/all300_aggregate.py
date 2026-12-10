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
 ('R3-tool Agent (S30 연결 검증)','R3-tool','agent','s30.jsonl','s30.judged.jsonl'),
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
COMPONENTS={
 'A / R0-lite':'AutoRAG Lite: 희소 KURE + BM25, top5',
 'A / top50':'AutoRAG Lite: 희소 KURE + BM25, 후보 top50',
 'G1':'일반 RAG: text-embedding-v4 밀집 임베딩, cosine, 1000자 청크 top5',
 'G2':'일반 RAG: Okapi BM25, 단어 + 한글 음절 2-gram, 1000자 청크 top5',
 'G2-K':'일반 RAG: Okapi BM25 + Kiwi cong 형태소, 1000자 청크 top5',
 'R0 Agent':'Agent: BM25 + 희소 KURE',
 'R1 retrieval':'MinSync: BM25 + 희소 KURE + text-embedding-v4 밀집 임베딩',
 'R1 Agent':'Agent: BM25 + 희소 KURE + text-embedding-v4 밀집 임베딩',
 'R2 reference':'AutoRAG Lite 후보 top50 + Agent 밖 qwen3-rerank → top5',
 'R2-in Agent':'Agent: BM25 + 희소 KURE + qwen3-rerank(topN25, 로컬 프로토콜 어댑터)',
 'R3 RRF + GEN':'Agent(R0: BM25 + 희소 KURE) → Agent 밖 지식 그래프 후보 RRF(k=60) → GEN-v1 top5',
 'R3-tool Agent (S30 연결 검증)':'Agent: BM25 + 희소 KURE + kg_lookup 지식 그래프 도구(실제 호출 2/30)',
 'R4 Agent':'Agent: BM25 단독, 원본 색인',
 'R4-X retrieval':'MinSync: BM25 단독, 원문 미러 X',
 'R4-K retrieval':'MinSync: BM25 단독 + Kiwi cong, 미러 K',
 'R4-X Agent':'Agent: BM25 단독, 원문 미러 X',
 'R4-K Agent':'Agent: BM25 단독 + Kiwi cong, 미러 K 및 초기 질문',
 'R5 RRF + GEN':'Agent: BM25 + 희소 KURE + text-embedding-v4 + qwen3-rerank(topN25), Agent topK25 → Agent 밖 지식 그래프 RRF(k=60) → GEN-v1 top5',
 'R5 raw Agent top25':'Agent: BM25 + 희소 KURE + text-embedding-v4 + qwen3-rerank(topN25), 원시 Agent topK25 답변(그래프 RRF 전)',
 'R0-X retrieval':'MinSync: BM25 + 희소 KURE, 원문 미러 X',
 'R0-K retrieval':'MinSync: BM25 + 희소 KURE + Kiwi cong, 미러 K',
 'R0-X Agent':'Agent: BM25 + 희소 KURE, 원문 미러 X',
 'R0-K Agent':'Agent: BM25 + 희소 KURE + Kiwi cong, 미러 K 및 초기 질문',
}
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
    for qid,row in list(j.items()):
        if qid in r and not (r[qid].get('err') or row.get('err') or row.get('judge_err')) and r[qid].get('answer') is not None and row.get('answer') is not None and r[qid]['answer']!=row['answer']:
            problems.append(f'{label}/{split}: stale judged answer {qid}')
            del j[qid]
            continue
        r.setdefault(qid,row)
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
    out['failed_questions']=len({id for id,x in r.items() if x.get('err')} |
        {id for id,x in j.items() if x.get('judge_err') or x.get('err') or x.get('verdict') not in ('correct','partial','wrong')})
    for metric in ('hit_all','hit_any','accuracy'):
        v=vector_metric(r,j,metric); k=sum(v.values()); n=len(v)
        out[metric]={'k':k,'n':n,'ci95':wilson(k,n),'rate':k/n if n else None}
    ms=[x.get('agent_ms',x['ms'])+x.get('graph_ms',0) if 'agent_ms' in x else x['ms']
        for x in r.values() if isinstance(x.get('ms'),(int,float))]
    out['median_retrieval_or_agent_ms']=statistics.median(ms) if ms else None
    answer_ms=[]
    for x in j.values():
        if isinstance(x.get('answer_ms'),(int,float)):
            answer_ms.append(x['answer_ms'])
        elif isinstance(x.get('gen_ms'),(int,float)):
            answer_ms.append(x['ms']+x['gen_ms'])
        elif isinstance(x.get('ms'),(int,float)):
            answer_ms.append(x['ms'])
    out['median_answer_path_ms']=statistics.median(answer_ms) if answer_ms else None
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
                 'G2-K':'G2','R1 Agent':'R0 Agent','R2-in Agent':'R0 Agent','R3-tool Agent (S30 연결 검증)':'R0 Agent',
                 'R3 RRF + GEN':'R0 Agent','R4 Agent':'R0 Agent','R5 RRF + GEN':'R0 Agent'}
    all_results={}
    for label,split_map in data_by.items():
        all_results[label]={'components':COMPONENTS[label]}
        for s,(r,j) in split_map.items():
            expected=(0 if s=='test' else 30) if label.startswith('R3-tool') else (300 if s=='all' else len(gold[s]))
            out=result(r,j,expected)
            out['components']=COMPONENTS[label]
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
                if metric=='accuracy':
                    gr,gj=data_by['G1'][s]
                    out['paired'][metric]['embedding_only_baseline']={'baseline':'G1',**(mcnemar(v,vector_metric(gr,gj,metric)) or {})}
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
    cost_path=O/'cost-projection.json'
    cost=json.loads(cost_path.read_text()) if cost_path.exists() else None
    obj={'snapshot_kst':now,'primary_split':'test','accuracy_baseline':'G2','retrieval_baseline':'A / R0-lite','results':all_results,'concurrency':con,'sources':sources,'validation_problems':problems,'budget_latest':budget[-1] if budget else None,'cost_projection':cost}
    eligible=[(label,x['test']['accuracy']) for label,x in all_results.items()
              if x['test']['accuracy']['n']==200 and label!='R5 raw Agent top25']
    if eligible:
        best_label,best_metric=max(eligible,key=lambda x:x[1]['k'])
        r,j=data_by[best_label]['test'];rr,rj=data_by['R3 RRF + GEN']['test']
        obj['highest_completed_test']={'label':best_label,'accuracy':best_metric,
            'paired_vs_R3':mcnemar(vector_metric(r,j,'accuracy'),vector_metric(rr,rj,'accuracy')),
            'completed_eligible_n':len(eligible)}
    # Stable flat rows for the presentation deck: primary test, dev secondary.
    obj['deck_rows']={}
    for split in ('test','dev'):
        deck=[]
        for label,arm,*_ in CELLS:
            x=all_results[label][split]; acc=x['accuracy']; p=x['paired']['accuracy']
            target=x['target_n']; n=x['judge_n'] if label not in NO_ANSWER else x['n']
            cost_arm='R2-reference' if label=='R2 reference' else arm
            usage=(cost or {}).get('by_arm',{}).get(cost_arm,{})
            deck.append({'arm':arm,'label':label,'components':COMPONENTS[label],'split':split,'target_n':target,
                         'status':'해당 없음' if not target else '완료' if n==target else '미완',
                         'n':n,'correct':acc['k'] if label not in NO_ANSWER else None,
                         'accuracy':acc['rate'],'wilson95':acc['ci95'],
                         'baseline':p['baseline'],'paired_n':p.get('paired_n'),
                         'delta_pp':p.get('delta_pp'),'mcnemar_p':p.get('p_exact'),
                         'hit_all':x['hit_all'],'hit_any':x['hit_any'],
                         'failed_questions':x['failed_questions'],'search_errors':x['search_errors'],'judge_errors':x['judge_errors'],
                         'cost_per_new_question_usd':usage.get('cost_per_new_question_usd'),
                         'usage_corrected':usage.get('usage')})
        obj['deck_rows'][split]=deck
    atomic_json(a.out/'aggregate.json',obj)
    lines=['# 1,062개 원본 문서 검색 실험 — 300문항 집계',f'집계 시각: {now}. 기본 비교 test 200, 보조 dev 100 및 합계 300. 설정: [FREEZE.md](FREEZE.md).',
    '검색 지표는 근거가 있는 문항만, 답 정확도는 채점 결과가 기록된 실제 문항 전체를 분모로 사용합니다. 오류는 성공으로 치지 않습니다. 괄호: 비율 및 Wilson 95% 신뢰구간(%). 미완은 실제 측정 n/목표 n입니다.',
    '비교 기준: 검색 A/R0-lite, 정확도 G2. Δ와 p는 같은 분할·같은 문항 ID의 정답 여부만 비교한 paired exact 양측 McNemar (다중비교 보정 없음); 비교 n은 paired n. Kiwi 대조군 및 Agent R0 비교는 별도 표.',
    'A/top50 및 R5 raw Agent top25는 후보 풀/원시 답으로, top5 검색과 직접 우열 비교하지 않습니다. G1 검색 test 지연은 질의 임베딩 배치 후 cosine 순위 계산 시간; dev는 기존 배치 임베딩 지연 포함 여부가 달라 직접 시간 비교하지 않습니다.',
    '지연: 검색/Agent 원시 기록과 답변 경로를 분리합니다. R3 답변 경로는 기록된 R0 지연+R3 추가 실측의 합(동일 경로 전체 재실행 아님). R5 dev의 답변 경로는 최종 채점 포함 전체 처리 시간이며 test의 answer_ms는 생성 완료까지로, 두 지연은 직접 비교하지 않습니다.']
    if 'highest_completed_test' in obj:
        h=obj['highest_completed_test']
        lines.append(f'완료된 test 200문항 칸 중 최고: {h["label"]} {fmt_metric(h["accuracy"])}. R3 대비 {fmt_pair(h["paired_vs_R3"])}. 2단계 선택은 16:00 기준 승인대로 R3 한 번만 유지합니다.')
    for s in ('test','dev','all'):
        lines += [f'\n## {s} 결과', '| 칸 | 검색 n | 답 n | hit_all | hit_any | 정확도 | partial | 검색/채점 오류 | Δ hit_all·p | Δ hit_any·p | Δ 정확도·p | 검색/Agent 중앙값(ms) | 답변 경로 중앙값(ms) |',
        '|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|']
        for label, ares in all_results.items():
            x=ares[s]; n=x['n']; target=x['target_n']; jn=x['judge_n']
            sn='해당 없음' if target==0 else f'{n}/{target}'+(' 미완' if n<target else '')
            ja='—' if label in NO_ANSWER or target==0 else f'{jn}/{target}'+(' 미완' if jn<target else '')
            pairs=[]
            for metric in ('hit_all','hit_any','accuracy'):
                xx=x['paired'][metric]
                pairs.append(fmt_pair(xx if 'paired_n' in xx and xx['baseline']!=label else None))
            latency=x['median_retrieval_or_agent_ms']
            answer_latency=x['median_answer_path_ms']
            lines.append('| '+' | '.join([label,sn,ja,fmt_metric(x['hit_all']),fmt_metric(x['hit_any']),fmt_metric(x['accuracy']),str(x['partial']) if jn else '—',f'{x["search_errors"]}/{x["judge_errors"] if jn else "—"}',*pairs,f'{latency:.0f}' if latency is not None else '—',f'{answer_latency:.0f}' if answer_latency is not None else '—'])+' |')
    lines += ['\n## 대응 대조군과의 차이 (동일 문항)', '| 칸 | 대조군 | split | hit_all Δ/p/n | hit_any Δ/p/n | accuracy Δ/p/n |','|---|---|---|---|---|---|']
    for label,base in comparisons.items():
        for s in ('all','dev','test'):
            x=all_results[label][s]
            metrics=[fmt_pair(p if 'paired_n' in p else None) for p in (x['paired'][m].get('matched_control',{}) for m in ('hit_all','hit_any','accuracy'))]
            lines.append(f'| {label} | {base} | {s} | '+ ' | '.join(metrics)+' |')
    q4=[]
    for d in sorted(O.glob('*-Q4')):
        m=d/'prepare.json'
        if not m.exists() or not (d/'selection.json').exists():continue
        manifest=json.loads(m.read_text())
        winner=manifest['winner']
        label={'R3':'R3 RRF + GEN','R5':'R5 RRF + GEN'}.get(winner,winner)
        if label not in data_by:continue
        jd={s:read(d/f'{s}.judged.jsonl',s) for s in splits}
        jd['all']={**jd['dev'],**jd['test']}
        q4.append((d,manifest,label,jd))
    if q4:
        lines += ['\n## 2단계: 최고 조합의 최종 답변 모델 qwen4-max',
            '이 단계는 1단계 결과로 조합을 선택한 후 같은 dev/test를 재사용한 사후 비교입니다. 독립 test가 아닙니다. 검색·질문 분해·근거·GEN-v1을 유지하고 마지막 모델만 교체, JUDGE-v1/qwen3.8-max는 동일.',
            '| 조합 | split | 채점 n | qwen3.7-plus 정확도 | qwen4-max 정확도 | Δ/p/n (동일 문항) | 실패 수 |',
            '|---|---|---:|---|---|---|---:|']
        obj['qwen4']={}
        for d,manifest,label,jd in q4:
            selection=json.loads((d/'selection.json').read_text())
            obj['qwen4'][d.name]={'manifest':manifest,'selection':selection,'splits':{}}
            for s in ('all','dev','test'):
                j=jd[s]; r={id:x for id,x in j.items()}
                x=result(r,j,300 if s=='all' else len(gold[s]))
                old=data_by[label][s]
                pair=mcnemar(vector_metric(r,j,'accuracy'),vector_metric(*old,'accuracy'))
                base=result(*old,x['target_n'])
                obj['qwen4'][d.name]['splits'][s]={**x,'paired_original':pair}
                n=f'{len(j)}/{x["target_n"]}'+(' 미완' if len(j)<x['target_n'] else '')
                lines.append(f'| {label} | {s} | {n} | {fmt_metric(base["accuracy"])} | {fmt_metric(x["accuracy"])} | {fmt_pair(pair)} | {x["judge_errors"]} |')
            lines.append(f'\n선택 근거: {selection["basis"]}. 원본 GEN 캐시 검증 {manifest["old_final_gen_cache_verified_n"]}/{manifest["n"]}, 예측 생성 비용 USD {manifest["qwen4_final_gen_cost_estimate_usd"]:.4f}(채점 별도).')
    lines += ['\n## 실행 자원·비용', '실행 시작 전/Phase 3 준비 시점 자원: [resources.txt](resources.txt).', '| Agent 칸 | dev 동시 실행 범위 | test 동시 실행 범위 |','|---|---|---|']
    for label,x in con.items():
        vals=[f'{x[s]["min"]}–{x[s]["max"]} (wave {x[s]["waves"]})' if s in x else '미확인/미실행' for s in splits]
        lines.append(f'| {label} | '+ ' | '.join(vals)+' |')
    obj['kiwi_sparse_index_checks']={}
    for suffix in ('X','K'):
        idx=ROOT/'ws'/f'K{suffix}-SB'/'.autorag'/'refresh-progress.json'
        if idx.exists():
            try:
                x=json.loads(idx.read_text())
                m=x.get('minsync',{})
                rec={'state':x.get('state'),'synced':m.get('synced'),'target':m.get('total'),'source':str(idx)}
                verify=O/f'R0-{suffix}'/'minsync-verify.json'; channel=O/f'R0-{suffix}'/'sparse-channel-dev-check.json'
                if verify.exists():
                    v=json.loads(verify.read_text());rec.update(verify_all_passed=v.get('all_passed'),verify_source=str(verify))
                if channel.exists():
                    v=json.loads(channel.read_text());rec.update(sparse_dev_check_n=len(v),sparse_modes=sorted({r['mode'] for r in v}),channel_source=str(channel))
                obj['kiwi_sparse_index_checks'][f'R0-{suffix}']=rec
                lines.append(f'- R0-{suffix} 색인: 상태 {x.get("state","미확인")}, 문서 동기화 {m.get("synced","—")}/{m.get("total","—")} (원본 미러 문서 목표 976), 기록 시각 {x.get("updatedAt","—")}, verify 통과 {rec.get("verify_all_passed","미확인")}, 희소 단독 dev 확인 후보 {rec.get("sparse_dev_check_n","미확인")}개. 근거 `{idx}`, `{verify}`, `{channel}`.')
            except ValueError:pass
    # Service demo protection was an operational constraint, not a retrieval
    # parameter or test-set adjustment.
    demo_log=O/'demo-slot-events.jsonl'
    demo={'start_kst':'2026-12-10T16:35:00+09:00','pre_drain_kst':'2026-12-10T16:32:00+09:00',
          'end_kst':'2026-12-10T17:10:00+09:00','global_slot_cap':8,'observed_peak_leased_slots':None}
    if demo_log.exists():
        # The path was also used by a separately dispatched evaluator. Its
        # leases (including slots >7) are not this ALL300 Agent benchmark.
        owners={int(p.name.rsplit('-',1)[1]) for a in ('R0-X','R0-K')
                for p in (O/a).glob('parallel-workspaces-*') if p.name.rsplit('-',1)[1].isdigit()}
        live=set();peak=0;event_n=0;other_n=0
        for line in demo_log.read_text().splitlines():
            try:
                ev=json.loads(line); slot=ev['slot']
                if ev.get('pid') not in owners:
                    other_n+=1;continue
                if ev['event']=='acquire':live.add(slot)
                elif ev['event']=='release':live.discard(slot)
                event_n+=1;peak=max(peak,len(live))
            except (ValueError,KeyError):continue
        demo.update(observed_peak_leased_slots=peak,slot_event_n=event_n,other_shared_log_event_n=other_n,
                    benchmark_parent_pids=sorted(owners),source=str(demo_log))
    obj['demo_protection']=demo
    lines.append(f'- 서비스 녹화 보호: 16:32 사전 drain, 16:35–17:10 KST 본 ALL300 Agent 전역 최대 8개 동시 문항, 17:10 이후 adaptive 복귀. 본 실행 부모 PID의 관측 peak lease {demo["observed_peak_leased_slots"] if demo["observed_peak_leased_slots"] is not None else "미실행"} / 8. 공유 로그의 별도 실행 이벤트 {demo.get("other_shared_log_event_n",0)}건은 제외했습니다.')
    if cost:
        lines += ['\n## 칸별 신규 호출 실측 비용 및 잔여 예상',
        f'집계 시각 {cost["as_of_kst"]}; 15:03 이후 실제 provider 응답의 중복 제거된 report.py/audit.py 기준. 과거 S30/F100 재사용 제외 신규 문항 수를 분모로 비용을 계산합니다(진행 중 호출 비용 포함, 보수적). 미등록은 quota stop 이후 확인된 실제 호출 수이며 stop 전 미등록은 추가될 수 있습니다.',
        '| 칸 | dev/test 실측 n | 신규 n | 호출 수 | 입력/출력 토큰 | 추정 USD | USD/신규 문항 | 잔여 n | 잔여 추정 USD | LangSmith 미등록(최소 n) |',
        '|---|---|---:|---:|---|---:|---:|---:|---:|---:|']
        for arm,c in cost['by_arm'].items():
            u=c['usage'] or {}
            per=c['cost_per_new_question_usd']; rem=c['forecast_remaining_usd']
            lines.append(f'| {arm} | {c["dev_n"]}/{c["test_n"]} | {c["new_n_excluding_prior"]} | {u.get("calls",0):,} | {u.get("input_tokens",0):,}/{u.get("output_tokens",0):,} | {float(c["actual_expansion_cost_usd"]):.4f} | '+(f'{float(per):.5f}' if per is not None else '—')+f' | {c["remaining_n"]} | '+(f'{float(rem):.3f}' if rem is not None else '미확인')+f' | {c.get("langsmith_unregistered_after_quota_n",0)} |')
        lines.append('잔여 예상은 현재 문항당 비용을 동일하게 적용한 산술 추정입니다. R0-X/K 미실행 시 R0 대용 추정. R3-tool은 S30 연결 검증 범위로 종료. 실제 청구·키 잔액은 미확인.')
        total=cost["official_corrected_total"]
        exp_total=sum(float(c["actual_expansion_cost_usd"]) for c in cost['by_arm'].values())
        lines.append(f'본 ALL300 신규 실험 호출 비용 합계 추정 USD {exp_total:.4f}. 보정된 전체 당일(다른 실험/서비스/준비 호출 포함): {total["calls"]:,} 호출, 입력 {total["input_tokens"]:,}/출력 {total["output_tokens"]:,} 토큰, 추정 USD {float(total["estimated_usd"]):.4f}. 기존 중첩 원장 중복 보정 전후: 15:23:00 USD 27.1290 → 15:23:47 USD 12.3793 (집계 시각 상이). [사용량 도구 변경](usage-tools-change.md).')
        if 'official_by_caller' in cost and 'exp:judge-v2' in cost['official_by_caller']:
            v=cost['official_by_caller']['exp:judge-v2']
            lines.append(f'- 별도 호출자 exp:judge-v2: 당일 {v["calls"]:,}호출, 추정 USD {float(v["estimated_usd"] or 0):.4f}. 본 ALL300 실험 소계에 포함하지 않습니다.')
    obj['r3_pipeline_cost_list_price']={}
    for split in splits:
        p=O/'R3'/f'{split}.stats.json'
        if p.exists():
            rd=json.loads(p.read_text())
            full=rd.get('full_R0_agent_plus_R3_eval_cost')
            inc=rd.get('cost_with_seed_S30')
            if full and inc:
                obj['r3_pipeline_cost_list_price'][split]={'n':rd['n'],'source':str(p),
                    'incremental_R3':inc,'full_R0_plus_R3':full,'price_policy':rd['cost_policy']}
                lines.append(f'- R3 {split} n={rd["n"]}: 추가 GEN/채점 정가 추정 USD {inc["known_list_usd_per_question"]:.6f}/문항, 공유 R0 Agent를 포함한 평가 경로 정가 추정 USD {full["known_list_usd_per_question"]:.6f}/문항(usage 미확인 {full["unknown_price_or_usage_calls"]}호출). 실제 공용 사용액에 공유 R0를 중복 더하지 않습니다. 근거 `{p}`.')
    if budget:
        b=budget[-1];lines.append('\n최근 사용량 스냅샷: `'+json.dumps(b,ensure_ascii=False)+'`. 가격 출처: 사용량 report.py의 Alibaba Cloud Singapore International 단가. 실제 청구는 미확인.')
    lines+=['\n## 증거 파일', '아래 파일의 실제 행을 검증하고 합산했습니다. [aggregate.json](aggregate.json)에 파일 SHA-256/문항 수, Wilson 구간, discordant pair counts, 비교 n을 기록했습니다.', '| 파일 | 검증 행 n |','|---|---:|']
    for path,x in sorted(sources.items()):lines.append(f'| `{path}` | {x["n"]} |')
    lines += ['\n검증 문제: '+('; '.join(problems) if problems else '없음(질문 ID, 근거 파일 집합, hit 재계산).')]
    # Include second-stage results and its source hashes added above.
    atomic_json(a.out/'aggregate.json',obj)
    atomic_text(a.out/'REPORT.md','\n'.join(lines)+'\n')
if __name__=='__main__':main()
