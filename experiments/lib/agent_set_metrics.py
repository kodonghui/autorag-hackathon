"""Validate and summarize extended Agent runs without crediting failed questions."""
import argparse
from collections import Counter, defaultdict
import hashlib, json, csv, os
from pathlib import Path
import re, statistics
from datetime import datetime
import g_rag_common as common

E=Path('/home/orca/work/qwen-exp')
DS=Path('/home/orca/data/bootcamp-dummynator-scale')
FIELDS=('calls','cached_hits','prompt_tokens','completion_tokens','total_tokens','missing_usage')
ap=argparse.ArgumentParser()
ap.add_argument('arm',choices=['R0','R4','R4-X','R4-K'])
ap.add_argument('split',choices=['dev','test'])
ap.add_argument('phase',choices=['prepare','finalize'])
a=ap.parse_args(); arm=a.arm; split=a.split
out=E/'results'/'ALL300'/arm
raw=out/(split+'.agent.jsonl')
scored=out/(split+'.agent.score.jsonl')
golden=DS/('golden-'+split+'.jsonl')
def rows(p): return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
def obj(p): return json.loads(p.read_text())
def write(p,x): p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
questions={q['id']:q for q in rows(golden)}
rr=rows(raw)
assert len(rr)==len(set(r['id'] for r in rr)) and all(r['id'] in questions for r in rr)
assert all(r['type']==questions[r['id']]['type'] and set(r['gold'])=={e['file'] for e in questions[r['id']]['evidence']} and r['need']==len(set(r['gold'])) for r in rr)
normalized=[]
for r in rr:
    assert len(r['docs'])<=5 and all((DS/d).is_file() for d in r['docs'])
    assert r['hit']==len(set(r['docs'])&set(r['gold']))
    if r.get('err') or not r.get('answer','').strip():
        normalized.append({**r,'raw_hit':r['hit'],'docs':[],'hit':0,'answer':'','err':r.get('err') or 'EMPTY_ANSWER'})
    else: normalized.append(r)
if a.phase=='prepare':
    assert not scored.exists(), 'set score file already exists'
    scored.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in normalized))
    print(f'{arm} {split}: n={len(rr)}/{len(questions)} failed={sum(bool(r.get("err")) for r in normalized)}')
    raise SystemExit(0)

judged=rows(out/(split+'.agent.judged.jsonl'))
assert len(judged)==len(normalized) and [r['id'] for r in judged]==[r['id'] for r in normalized]
assert all(not r.get('err') or r.get('verdict') is None for r in judged)
ids={r['id'] for r in rr}
new_calls=[c for c in rows(out/'agent-calls.jsonl') if c['question_id'] in ids]
prior_dir=E/'results'/arm
seed_rows={r['id']:r for r in rows(prior_dir/'s30.jsonl') if not r.get('err')} if split=='dev' else {}
seed_ids={r['id'] for r in rr if r['id'] in seed_rows and r==seed_rows[r['id']]}
seed_calls=[c for c in rows(prior_dir/'agent-calls.jsonl') if c['question_id'] in seed_ids]
seed_judged={r['id']:r for r in rows(prior_dir/'s30.judged.jsonl')}
judge_phase=obj(out/(split+'.agent.score.judge.timing.json'))
judge_start=datetime.fromisoformat(judge_phase['start_kst'])
judge_end=datetime.fromisoformat(judge_phase['end_kst'])
judge_calls=[c for c in rows(out/'qwen.calls.jsonl')
             if 'at' in c and judge_start <= datetime.fromisoformat(c['at']) <= judge_end]
def empty(): return {k:0 for k in FIELDS}
def agg(calls):
    u=defaultdict(empty)
    for c in calls:
        x=u[c['model']]
        if c.get('cache_hit'): x['cached_hits']+=1
        elif c.get('api_called'):
            x['calls']+=1
            if c.get('usage') is None: x['missing_usage']+=1
            else:
                for k in FIELDS[2:5]: x[k]+=c['usage'].get(k,0)
    return dict(u)
def add(a,b):
    return {m:{k:a.get(m,{}).get(k,0)+b.get(m,{}).get(k,0) for k in FIELDS} for m in a.keys()|b.keys()}
new_agent=agg(new_calls)
historic_agent=agg(seed_calls)
judge_by_id={}
for r in judged:
    if not r.get('answer','').strip(): continue
    digest=common.cache_key(common.JUDGE_MODEL,'JUDGE-v1',common.canonical(common.judge_messages(questions[r['id']],r['answer'])))
    judge_by_id[r['id']]=[c for c in judge_calls if c.get('cache_id')==digest and c.get('version')=='JUDGE-v1']
def judge_stats(qid):
    cs=judge_by_id.get(qid,[])
    v=empty()
    for c in cs:
        if c.get('cache_hit'): v['cached_hits']+=1
        else:
            v['calls']+=1
            u=c.get('usage') or {}
            if not u: v['missing_usage']+=1
            for k in FIELDS[2:5]: v[k]+=u.get(k,0)
    return v
new_judge={common.JUDGE_MODEL:empty()}
historical_judge={common.JUDGE_MODEL:empty()}
per_question=[]
for r in judged:
    qid=r['id']
    calls=[c for c in new_calls+seed_calls if c['question_id']==qid]
    au=agg(calls).get('qwen3.7-plus',empty())
    ju=judge_stats(qid)
    for k in FIELDS: new_judge[common.JUDGE_MODEL][k]+=ju[k]
    old=seed_judged.get(qid) if qid in seed_ids else None
    old_used=old.get('judge_usage',{}) if old and r.get('judge_cache_hit') else {}
    if old_used and not old.get('judge_cache_hit'):
        historical_judge[common.JUDGE_MODEL]['calls']+=1
        for k in FIELDS[2:5]: historical_judge[common.JUDGE_MODEL][k]+=old_used.get(k,0)
    per_question.append({'id':qid,'type':r['type'],'seeded_S30':qid in seed_ids,'agent_calls':au['calls'],'agent_cache_hits':au['cached_hits'],
                         'agent_observed_tokens':au['total_tokens'],'agent_missing_usage_calls':au['missing_usage'],
                         'judge_new_calls':ju['calls'],'judge_new_cache_hits':ju['cached_hits'],'judge_new_observed_tokens':ju['total_tokens'],
                         'judge_prior_observed_tokens':old_used.get('total_tokens',0),'failed':bool(r.get('err') or r.get('judge_err'))})
with (out/(split+'.agent.question-usage.csv')).open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(per_question[0]),lineterminator='\n'); w.writeheader(); w.writerows(per_question)
new_usage=add(new_agent,new_judge)
historical=add(historic_agent,historical_judge)
full=add(new_usage,historical)
judge_usage_matches_timing=all(new_judge.get(m,{}).get(k,0)==u.get(k,0)
                               for m,u in judge_phase['usage'].items() for k in FIELDS[:5])
local_traces=[]
for c in new_calls:
    if c.get('api_called'):
        local_traces.append({'phase':'agent','arm':arm,'split':split,'question_id':c['question_id'],
          'model':c['model'],'input':'[MASKED]','output':'[MASKED]','usage':c.get('usage'),
          'http':c.get('http'),'registered':bool(c.get('trace_ok'))})
for c in judge_calls:
    if not c.get('cache_hit') and c.get('version')=='JUDGE-v1':
        local_traces.append({'phase':'judge','arm':arm,'split':split,'model':c['model'],
          'input':'[MASKED]','output':'[MASKED]','usage':c.get('usage'),'cache_id':c.get('cache_id'),
          'registered':'see aggregate judge_trace'})
(out/(split+'.local-masked-traces.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in local_traces))
retr=obj(out/(split+'.agent.summary.json'))
judge_summary=obj(out/(split+'.agent.score.judge.summary.json'))
assert retr['questions']==judge_summary['n']==len(rr)
wave=rows(out/(split+'.agent.jsonl.concurrency.jsonl'))
attempts=rows(out/(split+'.agent.jsonl.attempts.jsonl'))
resources=(out/(split+'.agent.resources.before.txt')).read_text()
t=lambda f:(out/f).read_text().strip()
result={'arm':arm,'split':split,'target_n':len(questions),'n':len(rr),'n_with_evidence':retr['with_evidence'],
        'completion':'complete' if len(rr)==len(questions) else '미완',
        'hit_all':retr['all_found'],'hit_any':retr['any_found'],'latency_median_ms':retr['ms_median'],
        'correct':judge_summary['correct'],'partial':judge_summary['partial'],'wrong':judge_summary['wrong'],
        'agent_failed':sum(bool(r.get('err')) for r in judged),'judge_failed_nonagent':sum(not r.get('err') and bool(r.get('judge_err')) for r in judged),
        'failed_ids':[r['id'] for r in judged if r.get('err') or r.get('judge_err')],
        'seeded_s30':len(seed_ids),'new_usage':new_usage,'historical_seed_usage':historical,'full_observed_usage':full,
        'new_agent_actual_trace_success':sum(c.get('api_called') and bool(c.get('trace_ok')) for c in new_calls),
        'new_agent_actual_trace_failed':sum(c.get('api_called') and not c.get('trace_ok') for c in new_calls),
        'judge_trace':judge_phase['tracing'],'judge_usage_matches_timing':judge_usage_matches_timing,
        'langsmith_unregistered_new_calls':sum(c.get('api_called') and not c.get('trace_ok') for c in new_calls)
            + max(0,sum(v['calls'] for v in new_judge.values())-judge_phase['tracing']['succeeded']),
        'local_masked_traces_path':str(out/(split+'.local-masked-traces.jsonl')),
        'concurrency_waves':wave,'max_concurrency':max((x['concurrency'] for x in wave),default=1),'retries_logged':len(attempts),
        'resources_before':resources,'start_kst':t(split+'.agent.start.kst'),'agent_end_kst':t(split+'.agent.end.kst'),
        'end_kst':t(split+'.judge.end.kst'),'agent_wall_seconds':float(t(split+'.agent.wall_seconds')),
        'judge_wall_seconds':float(t(split+'.judge.wall_seconds')),
        'raw_path':str(raw),'scored_path':str(scored),'judged_path':str(out/(split+'.agent.judged.jsonl')),
        'raw_sha256':sha(raw),'golden_sha256':sha(golden),'config_sha256':sha(Path(__file__).parent.parent/'configs'/(arm+'.json'))}
write(out/(split+'.agent.result.json'),result)
print(json.dumps(result,ensure_ascii=False))
