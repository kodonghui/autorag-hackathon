"""Verify frozen-set cache/usage evidence, and audit interrupted responses without replay."""
import argparse, json, hashlib, os
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta

E=Path('/home/orca/work/qwen-exp')
O=E/'results'/'ALL300'
ap=argparse.ArgumentParser()
ap.add_argument('arm',choices=['R0','R4','R4-X','R4-K'])
ap.add_argument('split',choices=['dev','test'])
a=ap.parse_args(); arm=a.arm; split=a.split
d=O/arm; cache=E/'cache'/arm
def rows(p): return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
def obj(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
rr=rows(d/(split+'.agent.jsonl')); jj=rows(d/(split+'.agent.judged.jsonl')); result=obj(d/(split+'.agent.result.json'))
ids={r['id'] for r in rr}
calls=[r for r in rows(d/'agent-calls.jsonl') if r['question_id'] in ids]
missing_cache=[]; interrupted=[]
for c in calls:
    if not (c.get('api_called') or c.get('cache_hit')):continue
    path=cache/(c['cache_key']+'.json')
    if c.get('api_called') and not c.get('cached_written') and c.get('error'):
        rec={k:c.get(k) for k in ('call_id','question_id','model','cache_key','http','error','usage')}
        rec['replayable']=False
        (cache/(c['cache_key']+'.'+c['call_id']+'.failed.json')).write_text(json.dumps(rec,indent=2)+'\n')
        interrupted.append(rec)
    elif not path.exists() or obj(path).get('usage')!=c.get('usage'):
        missing_cache.append(c['call_id'])
start=datetime.fromisoformat((d/(split+'.agent.start.kst')).read_text().strip())
agent_end=datetime.fromisoformat((d/(split+'.agent.end.kst')).read_text().strip())+timedelta(seconds=1)
end=datetime.fromisoformat((d/(split+'.judge.end.kst')).read_text().strip())+timedelta(seconds=1)
relay_lines=Path('/home/orca/work/qwen-usage/usage.jsonl').read_bytes().splitlines()
relay=[]; relay_partial_last=False
for i,line in enumerate(relay_lines):
    try:relay.append(json.loads(line))
    except json.JSONDecodeError:
        if i!=len(relay_lines)-1:raise
        relay_partial_last=True
relay=[r for r in relay if r.get('caller')=='exp:'+arm and start<=datetime.fromisoformat(r['started_at'])<=end]
relay_stats={}
for m in {r['model'] for r in relay}:
    rs=[r for r in relay if r['model']==m]
    relay_stats[m]={'calls':len(rs),'prompt_tokens':sum(r.get('input_tokens') or 0 for r in rs),
                   'completion_tokens':sum(r.get('output_tokens') or 0 for r in rs),
                   'missing_usage':sum(r.get('input_tokens') is None or r.get('output_tokens') is None for r in rs),
                   'outcomes':dict(Counter(r.get('outcome') for r in rs))}
    relay_stats[m]['total_tokens']=relay_stats[m]['prompt_tokens']+relay_stats[m]['completion_tokens']
    relay_stats[m]['matches_local_known_usage']=all(relay_stats[m][k]==result['new_usage'].get(m,{}).get(k,0)
        for k in ('calls','prompt_tokens','completion_tokens','total_tokens','missing_usage'))
# A child killed before its final ledger append may still have written a
# complete cache response. Reconcile those known calls without inventing
# a question ID or missing usage.
recorded_actual_keys={c['cache_key'] for c in calls if c.get('api_called')}
orphan_cache=[]
for p in cache.glob('*.json'):
    if p.stem in recorded_actual_keys or not (start.timestamp()<=p.stat().st_mtime<=agent_end.timestamp()):continue
    c=obj(p)
    if 'status' not in c or 'body' not in c:continue
    orphan_cache.append({'cache_key':p.stem,'model':'qwen3.7-plus','http':c['status'],'usage':c.get('usage')})
new={m:dict(u) for m,u in result['new_usage'].items()}
proxy_agent=(split=='test' or arm in ('R4-X','R4-K'))
for m,r in relay_stats.items():
    if m=='qwen3.7-plus' and not proxy_agent:continue
    u=new.setdefault(m,{})
    for k in ('calls','prompt_tokens','completion_tokens','total_tokens','missing_usage'):u[k]=r[k]
if not proxy_agent:
    u=new.setdefault('qwen3.7-plus',{})
    for c in orphan_cache:
        u['calls']=u.get('calls',0)+1
        if c['usage'] is None:u['missing_usage']=u.get('missing_usage',0)+1
        else:
            for k in ('prompt_tokens','completion_tokens','total_tokens'):u[k]=u.get(k,0)+c['usage'].get(k,0)
historic=result['historical_seed_usage']
fields=('calls','cached_hits','prompt_tokens','completion_tokens','total_tokens','missing_usage')
full={m:{k:new.get(m,{}).get(k,0)+historic.get(m,{}).get(k,0) for k in fields} for m in new.keys()|historic.keys()}
orphans=sum(max(0,new.get(m,{}).get('calls',0)-result['new_usage'].get(m,{}).get('calls',0)) for m in new)
direct_child_exit=not proxy_agent and any('CHILD_EXIT' in (r.get('err') or '') for r in
    rr+rows(d/(split+'.agent.jsonl.attempts.jsonl')))
reconciled={'arm':arm,'split':split,'n':result['n'],'new_observed_usage':new,'full_observed_usage':full,
            'recovered_actual_calls_without_local_ledger':orphans,
            'orphan_cache_responses':orphan_cache,'direct_unobserved_calls_possible':direct_child_exit,
            'langsmith_confirmed_unregistered_new_calls':result['langsmith_unregistered_new_calls']+(orphans if split=='test' else 0),
            'additional_calls_registration_unknown':0 if split=='test' else orphans,
            'method':'relay actual calls and known tokens for proxy; local ledger plus complete orphan cache responses for direct; cache hits observed in local ledger'}
(d/(split+'.agent.usage-reconciled.json')).write_text(json.dumps(reconciled,indent=2)+'\n')
masked=[{'arm':arm,'split':split,'model':r['model'],'started_at':r['started_at'],'input':'[MASKED]','output':'[MASKED]',
         'input_tokens':r.get('input_tokens'),'output_tokens':r.get('output_tokens'),'http':r.get('http_status'),'outcome':r.get('outcome')} for r in relay]
(d/(split+'.relay-masked-traces.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in masked))
checks={'ids_and_counts':len(rr)==len(ids)==len(jj)==result['n'],
        'failed_not_credited':all(not r.get('err') or (r['hit']==0 and r.get('verdict') is None) for r in jj),
        'all_replayable_agent_calls_cached':not missing_cache,
        'agent_call_ids_unique':len({c['call_id'] for c in calls})==len(calls),
        'judge_usage_matches_phase_ledger':result['judge_usage_matches_timing'],
        'concurrency_max_32':result['max_concurrency']<=32,
        'local_masked_traces_exist':(d/(split+'.local-masked-traces.jsonl')).is_file()}
if split=='test':
    freeze=obj(d/'test.freeze.json'); cfg=Path(__file__).parent.parent/'configs'/(arm+'.json')
    input_path=O/'R0-K'/'test.questions.k.jsonl' if arm=='R4-K' else Path('/home/orca/data/bootcamp-dummynator-scale/golden-test.jsonl')
    checks['frozen_config_unchanged']=sha(cfg)==freeze['config_sha256']
    checks['frozen_prompts_unchanged']=sha(Path(__file__).with_name('prompts.md'))==freeze['prompts_sha256']
    checks['frozen_test_input_unchanged']=sha(input_path)==freeze['test_input_sha256']
    checks['prior_dev_result_unchanged']=sha(d/'dev.agent.result.json')==freeze['dev_result_sha256']
    checks['frozen_index_config_unchanged']=sha(Path(freeze['workspace'])/'.autorag/minsync/.minsync/config.toml')==freeze['index_config_sha256']
# Full-text local traces have no source text by construction.
traces=rows(d/(split+'.local-masked-traces.jsonl'))
checks['local_trace_text_masked']=all(x.get('input')=='[MASKED]' and x.get('output')=='[MASKED]' for x in traces)
secrets=[os.environ[k].encode() for k in ('QWEN_API_KEY','LANGSMITH_API_KEY') if os.environ.get(k)]
paths=[p for p in d.iterdir() if p.is_file()]+list(cache.glob('*.json'))
secret_matches=sum(any(s in p.read_bytes() for s in secrets) for p in paths) if secrets else None
if secrets:checks['no_key_values_in_checked_files']=secret_matches==0
v={'arm':arm,'split':split,'n':result['n'],'checks':checks,'structure_passed':all(checks.values()),
   'agent_missing_usage_calls':sum(c.get('api_called') and c.get('usage') is None for c in calls),
   'interrupted_unreplayable_calls':len(interrupted),'interrupted_calls':interrupted,
   'cache_missing_or_usage_mismatch':len(missing_cache),'relay_observed_usage':relay_stats,
   'recovered_actual_calls_without_local_ledger':orphans,'orphan_cache_responses':len(orphan_cache),
   'relay_scope':'all test Agent and judge; dev R0/R4 judge only, dev R4-X/K both; timestamps exclude historic S30',
   'relay_concurrent_partial_last_line_ignored':relay_partial_last,
   'secret_scan':{'checked':bool(secrets),'files_checked':len(paths),'files_with_key':secret_matches}}
(d/(split+'.agent.validation.json')).write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps({k:v[k] for k in ('arm','split','n','structure_passed','agent_missing_usage_calls','interrupted_unreplayable_calls','cache_missing_or_usage_mismatch','relay_observed_usage','secret_scan')},ensure_ascii=False))
