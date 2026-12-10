"""R1/R2 300-question extension, with fixed JUDGE-v1 and auditable failures.

The original S30 files remain unchanged. The shared Agent runner owns adaptive
parallelism/retries; this script judges its final rows and records measured
metrics, including failures and actual evidence denominator. It uses the
coordinator's global dollar-stop file, not the superseded per-arm token cap.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys

import g_rag_common as common
from judge import parse_verdict

DATA = common.DATASET
ROOT = common.ROOT / 'results' / 'ALL300'
GUARD = common.ROOT / 'agent-budget-stop.json'
KST = dt.timezone(dt.timedelta(hours=9))


def rows(path):
    return common.read_jsonl(path) if path.exists() else []


def write(path, obj):
    common.atomic_json(path, obj)


def golden(split):
    return rows(DATA / ('golden-' + split + '.jsonl'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_rows(rs, qs):
    by_id = {q['id']: q for q in qs}
    ids = [r['id'] for r in rs]
    if len(set(ids)) != len(ids) or set(ids) - set(by_id):
        raise ValueError('duplicate or unknown question IDs')
    errors = []
    for row in rs:
        q = by_id[row['id']]
        gold = set(common.gold_files(q))
        if row['type'] != q['type'] or set(row['gold']) != gold or row['need'] != len(gold):
            errors.append((row['id'], 'gold/type/need'))
        if row['hit'] != len(gold.intersection(row['docs'])) or len(row['docs']) > 5:
            errors.append((row['id'], 'hit/topK'))
        if any(not isinstance(p, str) or not p.startswith('documents/') or not (DATA/p).is_file() for p in row['docs']):
            errors.append((row['id'], 'document path'))
    return errors


def failure(row, arm):
    if row.get('err'):
        return row['err']
    codes = {x.get('code') for x in row.get('diag', [])}
    # Do not silently count a fallback from the arm's selected retrieval path
    # as a success; retain the raw row for audit.
    if arm == 'R2' and 'rerank-failed' in codes:
        return 'RERANK_FAILED'
    if arm == 'R1' and 'retrieval-method-fallback' in codes:
        return 'DENSE_RETRIEVAL_FALLBACK'
    return None


def judge_rows(arm, split, workers):
    outdir = ROOT / arm
    inp = outdir / (split + '.agent.jsonl')
    dst = outdir / (split + '.judged.jsonl')
    src, qs = rows(inp), golden(split)
    byq = {q['id']: q for q in qs}
    invalid = check_rows(src, qs)
    if invalid:
        raise ValueError('raw rows failed validation: ' + repr(invalid[:10]))
    have = {r['id']: r for r in rows(dst)}
    if set(have)-{r['id'] for r in src}:
        raise ValueError('existing judge rows do not match raw rows')
    # User's 15:08 decision supersedes the old per-arm cap. Never edit the
    # shared common module; modify the module constant only in this process.
    common.TOKEN_LIMIT = float('inf')
    client = common.Qwen(arm, outdir)
    started = common.now()
    def judge(r):
        if error := failure(r, arm):
            # Preserve underlying retrieval evidence for diagnosis, but failed
            # Agent requests are explicitly not successful retrieval/answers.
            return {**r, 'err':error, 'raw_docs': r['docs'], 'raw_hit': r['hit'], 'docs': [], 'hit': 0,
                    'verdict': None, 'reason': None, 'judge_err': 'AGENT_FAILED'}
        if GUARD.exists():
            return {**r, 'verdict': None, 'reason': None, 'judge_err': 'GLOBAL_COST_STOP'}
        try:
            answer = r.get('answer', '')
            if not isinstance(answer,str) or not answer.strip():
                raise common.SafeAPIError('missing model answer')
            text, usage, cached = client.chat(common.JUDGE_MODEL,'JUDGE-v1',common.judge_messages(byq[r['id']],answer))
            v = parse_verdict(text)
            return {**r,'verdict':v['verdict'],'reason':v['reason'],'judge_err':None,
                    'judge_usage':usage,'judge_cache_hit':cached}
        except Exception as e:
            return {**r,'verdict':None,'reason':None,'judge_err':str(e) if isinstance(e,common.SafeAPIError) else type(e).__name__}
    try:
        remaining = [r for r in src if r['id'] not in have]
        with ThreadPoolExecutor(max_workers=workers) as pool, dst.open('a',encoding='utf8') as f:
            for future in as_completed([pool.submit(judge,r) for r in remaining]):
                r = future.result(); have[r['id']] = r
                f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
                if len(have)%10==0 or len(have)==len(src):
                    print(f'{arm} {split}: judged {len(have)}/{len(src)}',flush=True)
        common.write_jsonl(dst,[have[r['id']] for r in src if r['id'] in have])
    finally:
        client.finish(split+'.judge', started)


def summarize(arm, split):
    d = ROOT/arm
    raw, judged, qs = rows(d/(split+'.agent.jsonl')), rows(d/(split+'.judged.jsonl')), golden(split)
    invalid = check_rows(raw,qs)
    by = {r['id']:r for r in judged}
    if len(by)!=len(judged) or set(by)-{r['id'] for r in raw}:
        raise ValueError('judge IDs do not match raw rows')
    evidence = [r for r in raw if r['need']>0]
    missing = [q['id'] for q in qs if q['id'] not in {r['id'] for r in raw}]
    errors = [r for r in raw if failure(r,arm)]
    def verdict(r,v): return not failure(r,arm) and by.get(r['id'],{}).get('verdict')==v
    waves = rows(d/(split+'.agent.jsonl.concurrency.jsonl'))
    attempts = rows(d/(split+'.agent.jsonl.attempts.jsonl'))
    summary = {
        'arm':arm,'split':split,'requested_n':len(qs),'requested_with_evidence':sum(bool(q['evidence']) for q in qs),
        'n':len(raw),'with_evidence':len(evidence),'hit_all':sum(not failure(r,arm) and r['hit']==r['need'] for r in evidence),
        'hit_any':sum(not failure(r,arm) and r['hit']>0 for r in evidence),'judged_n':len(judged),
        'correct':sum(verdict(r,'correct') for r in raw),'partial':sum(verdict(r,'partial') for r in raw),
        'wrong':sum(verdict(r,'wrong') for r in raw),'agent_failed':len(errors),
        'judge_failed':sum(bool(r.get('judge_err')) and not r.get('err') for r in judged),
        'unjudged':len(raw)-len(judged),'unexecuted':missing,
        'complete':not missing and len(raw)==len(judged) and not invalid,
        'ms_median':statistics.median(r['ms'] for r in raw) if raw else None,
        'type_counts':dict(Counter(r['type'] for r in raw)),
        'errors':[{'id':r['id'],'error':failure(r,arm)} for r in errors],
        'retry_first_attempt_rows':len(attempts), 'concurrency_waves':waves,
        'validation_problems':invalid,'raw_sha256':digest(d/(split+'.agent.jsonl')) if raw else None,
        'golden_sha256':digest(DATA/('golden-'+split+'.jsonl')),
    }
    write(d/(split+'.summary.json'),summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return summary


def usage_summary(arm):
    """Actual provider-call ledger totals, with seed costs kept separate."""
    d=ROOT/arm
    phases={s:{} for s in ('dev','test','unattributed')}
    traces={s:Counter() for s in phases}
    intervals={}
    for split in ('dev','test'):
        a,b=d/(split+'.start-kst.txt'),d/(split+'.end-kst.txt')
        if a.exists():
            intervals[split]=(dt.datetime.fromisoformat(a.read_text().strip()).timestamp(),
                              dt.datetime.fromisoformat(b.read_text().strip()).timestamp()+1 if b.exists() else float('inf'))
    def phase(t):
        return next((s for s,(a,b) in intervals.items() if a<=t<=b),'unattributed')
    def add(s,model,actual,cached,usage,error=False):
        u=phases[s].setdefault(model,dict(calls=0,cached_hits=0,prompt_tokens=0,completion_tokens=0,total_tokens=0,
                                         missing_usage_calls=0,failed_calls=0))
        u['cached_hits']+=int(cached)
        if actual:
            u['calls']+=1;u['failed_calls']+=bool(error)
            if usage is None or 'total_tokens' not in usage:u['missing_usage_calls']+=1
            for k in ('prompt_tokens','completion_tokens','total_tokens'):u[k]+=int((usage or {}).get(k,0) or 0)
    for r in rows(d/'agent-calls.jsonl'):
        qid=str(r.get('question_id',''))
        s='dev' if qid.startswith('DEV-') else 'test' if qid.startswith('TEST-') else 'unattributed'
        add(s,r['model'],r.get('api_called'),r.get('cache_hit'),r.get('usage'),r.get('error') or (r.get('http') or 0)>=400)
        if r.get('api_called'):
            traces[s]['agent_attempted']+=1;traces[s]['agent_succeeded']+=bool(r.get('trace_ok'))
    for r in rows(d/'embedding-calls.jsonl'):
        add(phase(r['time']),r['model'],not r['cache_hit'],r['cache_hit'],r.get('usage'),r.get('error') or (r.get('http') or 0)>=400)
    for r in rows(d/'qwen-calls.jsonl'):
        add(phase(r['started']/1000),r['model'],not r['cache_hit'],r['cache_hit'],r.get('usage'),r.get('error') or (r.get('http') or 0)>=400)
    # Common-client timing contains its own actual per-model usage, independent
    # of the shared Agent and relay ledgers; judge may reuse S30 cache hits.
    for s in ('dev','test'):
        p=d/(s+'.judge.timing.json')
        if not p.exists():continue
        timing=json.loads(p.read_text())
        for model,v in timing['usage'].items():
            u=phases[s].setdefault(model,dict(calls=0,cached_hits=0,prompt_tokens=0,completion_tokens=0,total_tokens=0,missing_usage_calls=0,failed_calls=0))
            for key in ('calls','cached_hits','prompt_tokens','completion_tokens','total_tokens'):u[key]+=v.get(key,0)
        for k,v in timing.get('tracing',{}).items():traces[s]['judge_'+k]=v
    total={}
    for s,models in phases.items():
        for model,v in models.items():
            t=total.setdefault(model,{k:0 for k in v})
            for k,n in v.items():t[k]+=n
    historical=common.ROOT/'results'/arm/'usage.json'
    relay_counts={'embedding':{'attempted':len(rows(d/'embedding-traces.jsonl')),'succeeded':sum(bool(r.get('trace_ok')) for r in rows(d/'embedding-traces.jsonl'))},
                  'rerank':{'attempted':sum(not r.get('cache_hit') for r in rows(d/'qwen-traces.jsonl')),'succeeded':sum(not r.get('cache_hit') and bool(r.get('ok')) for r in rows(d/'qwen-traces.jsonl'))}}
    actual=sum(v['calls'] for v in total.values())
    traced=sum(v.get('agent_succeeded',0)+v.get('judge_succeeded',0) for v in traces.values())+sum(v['succeeded'] for v in relay_counts.values())
    out={'historical_s30_and_preparation':json.loads(historical.read_text()),'extension_by_split':phases,
         'extension_total':total,'tracing_by_split':{s:dict(v) for s,v in traces.items()},
         'relay_trace_counts':relay_counts,'langsmith_actual_calls':actual,'langsmith_registered':traced,
         'langsmith_unregistered':max(0,actual-traced)}
    write(d/'extension.usage.json',out)
    return out


def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,center-half),min(1,center+half)]


def paired(left,right,predicate):
    a={r['id']:r for r in left};b={r['id']:r for r in right};ids=a.keys()&b.keys()
    if not ids:return None
    x=sum(predicate(a[i]) and not predicate(b[i]) for i in ids)
    y=sum(not predicate(a[i]) and predicate(b[i]) for i in ids)
    n=x+y;p=min(1.0,2*sum(math.comb(n,j) for j in range(min(x,y)+1))/2**n) if n else 1.
    return {'paired_n':len(ids),'arm_only_correct':x,'baseline_only_correct':y,'difference_pp':100*(x-y)/len(ids),'mcnemar_exact_p':p}


def listprice(arm,split):
    """Per-call official list-price estimate; never treat it as an invoice."""
    d=ROOT/arm; prices=json.loads(Path('/home/orca/work/qwen-usage/prices.json').read_text()); models=prices['models']
    a,b=d/(split+'.start-kst.txt'),d/(split+'.end-kst.txt')
    start=dt.datetime.fromisoformat(a.read_text().strip()).timestamp() if a.exists() else float('inf')
    end=dt.datetime.fromisoformat(b.read_text().strip()).timestamp()+1 if b.exists() else float('inf')
    totals=Counter();missing=0;calls=0
    def add(model,u):
        nonlocal missing,calls
        calls+=1
        if not u or 'total_tokens' not in u:missing+=1;return
        p=models.get(model)
        if not p:missing+=1;return
        inp=u.get('prompt_tokens')
        if inp is None and p.get('input_only'):inp=u['total_tokens']
        if inp is None:missing+=1;return
        out=u.get('completion_tokens',0)
        tiers=p['tiers'];tier=next((x for x in tiers if x['max_input'] is None or inp<=x['max_input']),None)
        if tier is None:missing+=1;return
        totals[model]+=(inp*float(tier['input'])+out*float(tier['output']))/1_000_000
    for r in rows(d/'agent-calls.jsonl'):
        if r.get('api_called') and str(r.get('question_id','')).startswith(split.upper()+'-'):
            add(r['model'],r.get('usage'))
    for r in rows(d/'embedding-calls.jsonl'):
        if not r['cache_hit'] and start<=r['time']<=end:add(r['model'],r.get('usage'))
    for r in rows(d/'qwen-calls.jsonl'):
        if not r['cache_hit'] and start<=r['started']/1000<=end:add(r['model'],r.get('usage'))
    jt=d/(split+'.judge.timing.json')
    if jt.exists():
        j=json.loads(jt.read_text());ja=dt.datetime.fromisoformat(j['start_kst']).timestamp();jb=dt.datetime.fromisoformat(j['end_kst']).timestamp()+1
        for r in rows(d/'qwen.calls.jsonl'):
            if not r.get('cache_hit') and ja<=dt.datetime.fromisoformat(r['at']).timestamp()<=jb:add(r['model'],r.get('usage'))
    return {'estimated_listprice_usd':sum(totals.values()),'by_model':dict(totals),'actual_calls':calls,'missing_price_or_usage_calls':missing,
            'price_source':prices['source'],'price_read_at_kst':prices['read_at_kst'],'basis':'official Singapore list price, no context cache adjustment; incremental extension only (old S30 retained separately)'}


def stats(arm,split):
    d=ROOT/arm; s=json.loads((d/(split+'.summary.json')).read_text());j=rows(d/(split+'.judged.jsonl'))
    baseline=ROOT/'G2'/(split+'.judged.jsonl'); br=rows(baseline)
    rbase=ROOT/'A'/(split+'.retrieval.jsonl'); rr=rows(rbase)
    ok=lambda r:not r.get('err') and r.get('verdict')=='correct'
    ev=lambda rs:[r for r in rs if r['need']>0]
    hit_all=lambda r:not r.get('err') and r['hit']==r['need']
    hit_any=lambda r:not r.get('err') and r['hit']>0
    cost=listprice(arm,split)
    seed=json.loads((d/'seed.json').read_text())['seeded_n'] if split=='dev' else 0
    new_n=max(0,s['n']-seed)
    out={'arm':arm,'split':split,'n':s['n'],'with_evidence':s['with_evidence'],
         'accuracy':s['correct']/s['n'] if s['n'] else None,'accuracy_wilson95':wilson(s['correct'],s['n']),
         'hit_all_wilson95':wilson(s['hit_all'],s['with_evidence']),'hit_any_wilson95':wilson(s['hit_any'],s['with_evidence']),
         'accuracy_baseline':'G2','accuracy_paired':paired(j,br,ok),'accuracy_baseline_source':str(baseline) if br else None,
         'retrieval_baseline':'A/R0-lite','hit_all_paired':paired(ev(j),ev(rr),hit_all),'hit_any_paired':paired(ev(j),ev(rr),hit_any),
         'retrieval_baseline_source':str(rbase) if rr else None,'new_agent_questions':new_n,
         'cost':{**cost,'estimated_usd_per_new_agent_question':cost['estimated_listprice_usd']/new_n if new_n else None},
         'failed_questions':s['agent_failed'],'judge_failed':s['judge_failed'],'unexecuted':len(s['unexecuted'])}
    write(d/(split+'.stats.json'),out);print(json.dumps(out,ensure_ascii=False,indent=2));return out


def cache_audit(arm):
    d=ROOT/arm; cache=common.ROOT/'cache'/arm; emb=common.ROOT/'cache'/'emb'
    agent=rows(d/'agent-calls.jsonl'); relay=rows(d/'qwen-calls.jsonl'); judge=rows(d/'qwen.calls.jsonl'); embeddings=rows(d/'embedding-calls.jsonl'); et=rows(d/'embedding-traces.jsonl')
    def exists(key,root=cache): return bool(key) and (root/(key+'.json')).is_file()
    missing_agent=[{'question_id':r.get('question_id'),'cache_key':r.get('cache_key'),'error':r.get('error')}
                   for r in agent if (r.get('api_called') or r.get('cache_hit')) and not exists(r.get('cache_key'))]
    missing_relay=[{'digest':r.get('digest'),'http':r.get('http'),'error':r.get('error')}
                   for r in relay if not exists(r.get('digest')) and not list(cache.glob(str(r.get('digest'))+'.*.failed.json'))]
    missing_judge=[{'cache_id':r.get('cache_id'),'error':r.get('err')} for r in judge if r.get('cache_id') and not exists(r['cache_id'])]
    missing_emb=[r['request_sha256'] for r in et if not exists(r['request_sha256'],emb)]
    out={'actual_agent_calls':sum(bool(r.get('api_called')) for r in agent),'agent_cache_hits':sum(bool(r.get('cache_hit')) for r in agent),
         'actual_rerank_calls':sum(not r.get('cache_hit') for r in relay),'actual_embedding_calls':sum(not r.get('cache_hit') for r in embeddings),
         'actual_judge_calls':sum(not r.get('cache_hit') for r in judge),'embedding_success_trace_entries':len(et),
         'missing_agent_response_cache':missing_agent,'missing_rerank_response_cache':missing_relay,
         'missing_judge_response_cache':missing_judge,'missing_embedding_response_cache':missing_emb,
         'note':'Incomplete/network-error responses may have no replayable body; preserve the call ledger rather than inventing a response.'}
    write(d/'extension.cache.validation.json',out);print(json.dumps(out,ensure_ascii=False,indent=2));return out


def freeze(arm):
    d=ROOT/arm
    config=Path(__file__).resolve().parents[1]/'configs'/('R1.json' if arm=='R1' else 'R2-in.direct.json')
    runtime_config=(d/'R2-in.json') if arm=='R2' else config
    r=json.loads(runtime_config.read_text())
    # The R2 adapter's loopback port is transport only. The frozen semantic
    # parameters include the model, topN and the exact candidate/Agent options.
    config_hash=digest(runtime_config)
    s={'arm':arm,'frozen_kst':dt.datetime.now(KST).isoformat(),'config':r,'runtime_config_sha256':config_hash,
       'template_config_sha256':digest(config),'agent_runner_sha256':digest(Path(__file__).parent/'agent_eval.mjs'),
       'prompts_sha256':digest(Path(__file__).parent/'prompts.md'),
       'dev_summary_sha256':digest(d/'dev.summary.json'),'test_outputs_read':False,
       'policy':'test once; 1 retry on an Agent error; no tuning after test; no cost cap, stop immediately on provider quota/payment exhaustion; 16:30 snapshot, continue thereafter'}
    write(d/'freeze.json',s)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('arm',choices=['R1','R2']);p.add_argument('action',choices=['judge','summary','freeze','usage','stats','cache-audit']);p.add_argument('--split',choices=['dev','test'],default='dev');p.add_argument('--workers',type=int,default=8);a=p.parse_args()
    if a.action=='judge': judge_rows(a.arm,a.split,a.workers); summarize(a.arm,a.split); usage_summary(a.arm)
    elif a.action=='summary': summarize(a.arm,a.split); usage_summary(a.arm)
    elif a.action=='usage': print(json.dumps(usage_summary(a.arm),ensure_ascii=False,indent=2))
    elif a.action=='stats': stats(a.arm,a.split)
    elif a.action=='cache-audit': cache_audit(a.arm)
    else: freeze(a.arm)
