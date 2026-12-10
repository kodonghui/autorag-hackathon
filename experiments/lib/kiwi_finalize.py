"""Record interrupted-call audit markers and compare arm usage with the local relay."""
import argparse, json, shutil
from collections import Counter
from pathlib import Path
E=Path('/home/orca/work/qwen-exp')
parser=argparse.ArgumentParser()
parser.add_argument('arm',choices=['R4-X','R4-K'])
parser.add_argument('--audit-only',action='store_true')
args=parser.parse_args()
arm=args.arm
p=E/'results'/arm
def read(path): return json.loads(path.read_text())
def rows(path): return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
def write(path,x): path.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
calls=rows(p/'agent-calls.jsonl')
cache=E/'cache'/arm
errors=[]
for c in calls:
    if c.get('api_called') and not c.get('cached_written') and c.get('error'):
        # No complete provider response exists. Keep metadata only; never replay it.
        error={k:c.get(k) for k in ('call_id','question_id','model','cache_key','http','error','usage')}
        error['replayable']=False
        target=cache/(c['cache_key']+'.'+c['call_id']+'.failed.json')
        write(target,error)
        errors.append(error)
write(p/'interrupted-call-audit.json',{'arm':arm,'interrupted_calls':len(errors),'calls':errors})
if args.audit_only: raise SystemExit(0)
t=lambda name:(p/name).read_text().strip()
timing={'arm':arm,'sample':'S30','n':30,'agent_start_kst':t('agent.start.kst'),'agent_end_kst':t('agent.end.kst'),
        'judge_start_kst':t('judge.start.kst'),'end_kst':t('end.kst'),
        'agent_wall_seconds':float(t('agent.wall_seconds')),'judge_wall_seconds':float(t('judge.wall_seconds')),
        'elapsed_seconds':(int(t('end.ns'))-int(t('agent.start.ns')))/1e9}
timing['elapsed_minutes']=timing['elapsed_seconds']/60
write(p/'timing.json',timing)
usage=read(p/'usage.json')
proxy=Path('/home/orca/work/qwen-usage/usage.jsonl')
relay=rows(proxy)
stats={}
for model,u in usage.items():
    r=[x for x in relay if x.get('caller')=='exp:'+arm and x.get('model')==model]
    v={'calls':len(r),'prompt_tokens':sum(x.get('input_tokens') or 0 for x in r),
       'completion_tokens':sum(x.get('output_tokens') or 0 for x in r),
       'missing_usage':sum(x.get('input_tokens') is None or x.get('output_tokens') is None for x in r),
       'http_status':dict(Counter(str(x.get('http_status')) for x in r)),
       'outcomes':dict(Counter(x.get('outcome') for x in r))}
    v['total_tokens']=v['prompt_tokens']+v['completion_tokens']
    v['matches_observed_usage']=all(v[k]==u.get(k,0) for k in ('calls','prompt_tokens','completion_tokens','total_tokens','missing_usage'))
    stats[model]=v
write(p/'proxy-verification.json',{'source':str(proxy),'caller':'exp:'+arm,'models':stats,
      'all_observed_usage_matches':all(x['matches_observed_usage'] for x in stats.values())})
print(json.dumps({'arm':arm,'timing':timing,'proxy':stats,'interrupted_calls':len(errors)},ensure_ascii=False))
