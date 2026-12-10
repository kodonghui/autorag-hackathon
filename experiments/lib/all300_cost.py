"""Corrected deduplicated per-arm expansion cost from shared usage audit."""
from pathlib import Path
import sys,json,datetime as dt,decimal
sys.path.insert(0,'/home/orca/work/qwen-usage')
from audit import collect
from report import calculate_cost,summarize
from usage_common import HERE,KST
ROOT=Path('/home/orca/work/qwen-exp/results')
OUT=ROOT/'ALL300'
freeze=dt.datetime(2026,12,10,15,3,tzinfo=KST)
arms=['R0','R1','R2','R2-reference','R3','R3-tool','R4','R4-X','R4-K','R5','R0-X','R0-K','G1','G2','G2-K']+[p.name for p in OUT.glob('*-Q4') if (p/'selection.json').exists()]
def read(path):
    if not path.exists():return []
    result=[]
    for line in path.read_text().splitlines():
        try:result.append(json.loads(line))
        except ValueError:pass
    return result
def ids(p):return {r['id'] for r in read(p) if 'id'in r}
rows,warnings,hits,dups=collect(freeze.date())
prices=json.loads((HERE/'prices.json').read_text())
all_total,_,full_bycaller,_,_=summarize(rows,prices)
new=[]
for r in rows:
    try:
        if dt.datetime.fromisoformat(r['time'])>=freeze:new.append(r)
    except Exception:pass
total,_,bycaller,_,_=summarize(new,prices)
stop_file=Path('/home/orca/work/qwen-exp/langsmith-stop.json')
trace_stop=dt.datetime.fromisoformat(json.loads(stop_file.read_text())['at_kst']) if stop_file.exists() else None
post_trace={}
for r in new:
    if trace_stop and dt.datetime.fromisoformat(r['time'])>=trace_stop:
        post_trace[r['caller']]=post_trace.get(r['caller'],0)+1
out={'as_of_kst':dt.datetime.now(KST).isoformat(timespec='seconds'),'freeze':freeze.isoformat(),'official_corrected_total':all_total.json(),'expansion_total_all_callers':total.json(),
     'official_by_caller':{k:v.json() for k,v in full_bycaller.items()},
     'expansion_by_caller':{k:v.json() for k,v in bycaller.items()},'by_arm':{},'warnings':warnings,'dedup':dups}
for a in arms:
    path=OUT/a; old=ids(ROOT/a/'s30.jsonl')
    if a=='R2-reference':
        d=ids(OUT/'R2'/'dev.reference.jsonl');t=ids(OUT/'R2'/'test.reference.jsonl');old=ids(ROOT/'R2'/'reference.s30.jsonl')
    elif a in ('R3','G1','G2','G2-K') or a.endswith('-Q4'):
        d=ids(path/'dev.judged.jsonl'); t=ids(path/'test.judged.jsonl'); old=ids(ROOT/a/('f100.judged.jsonl' if a.startswith('G') else 's30.judged.jsonl'))
    else:
        d=ids(path/'dev.agent.jsonl'); t=ids(path/'test.agent.jsonl')
    n=len(d|t); fresh=len((d|t)-old)
    if a=='R3-tool':
        # Coordinator explicitly froze R3-tool at S30 connection check.
        d=old; n=len(old); fresh=0; remaining=0
    else:remaining=300-n
    tally=bycaller.get('exp:'+a)
    cost=tally.cost if tally else decimal.Decimal(0)
    per=cost/fresh if fresh else None
    out['by_arm'][a]={'dev_n':len(d),'test_n':len(t),'total_n':n,'new_n_excluding_prior':fresh,'prior_overlap_n':len((d|t)&old),
                       'actual_expansion_cost_usd':str(cost),'cost_per_new_question_usd':str(per) if per is not None else None,
                       'remaining_n':remaining,'forecast_remaining_usd':str(per*remaining) if per is not None else None,
                       'usage':tally.json() if tally else None,
                       'langsmith_unregistered_after_quota_n':post_trace.get('exp:'+a,0),
                       'all_day_usage':full_bycaller['exp:'+a].json() if 'exp:'+a in full_bycaller else None}
# R3-tool is a connection check only, no extra forecast.
out['by_arm']['R3-tool']['forecast_remaining_usd']='0'
out['by_arm']['R3-tool']['forecast_basis']='S30 only, coordinator scope decision'
# For not-yet-running mirrored sparse Agent use R0's per-question cost as an explicitly non-measured estimate.
for a in ('R0-X','R0-K'):
    x=out['by_arm'][a]
    if x['forecast_remaining_usd'] is None and out['by_arm']['R0']['cost_per_new_question_usd']:
        x['forecast_remaining_usd']=str(decimal.Decimal(out['by_arm']['R0']['cost_per_new_question_usd'])*x['remaining_n'])
        x['forecast_basis']='R0 measured new-question cost proxy, not this arm'
out['forecast_sum_known_usd']=str(sum(decimal.Decimal(x['forecast_remaining_usd']) for x in out['by_arm'].values() if x['forecast_remaining_usd'] is not None))
out['experiment_expansion_total_usd']=str(sum(decimal.Decimal(x['actual_expansion_cost_usd']) for x in out['by_arm'].values()))
(OUT/'cost-projection.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('Snapshot',out['as_of_kst'],'corrected total',out['official_corrected_total']['estimated_usd'])
print('| arm | dev/test | new n | actual $ since freeze | $/new q | remaining n | projected $ |')
print('|---|---|---:|---:|---:|---:|---:|')
for a,x in out['by_arm'].items():
    per=x['cost_per_new_question_usd']; forecast=x['forecast_remaining_usd']
    per_text=f"{float(per):.5f}" if per is not None else '—'
    forecast_text=f"{float(forecast):.3f}" if forecast is not None else '미확인'
    if x.get('forecast_basis'):forecast_text+=f" ({x['forecast_basis']})"
    print(f"| {a} | {x['dev_n']}/{x['test_n']} | {x['new_n_excluding_prior']} | {float(x['actual_expansion_cost_usd']):.4f} | {per_text} | {x['remaining_n']} | {forecast_text} |")
print('Projected remaining known:',out['forecast_sum_known_usd'])
