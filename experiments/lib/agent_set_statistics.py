"""Wilson intervals, paired exact McNemar and list-price observed costs for frozen sets."""
import argparse, json, math
from decimal import Decimal
from datetime import datetime
from pathlib import Path
import g_rag_common as common

E=common.ROOT
O=E/'results'/'ALL300'
PRICE=Path('/home/orca/work/qwen-usage/prices.json')
prices=json.loads(PRICE.read_text())
ap=argparse.ArgumentParser()
ap.add_argument('arm',choices=['R0','R4','R4-X','R4-K'])
ap.add_argument('split',choices=['dev','test'])
a=ap.parse_args(); arm=a.arm; split=a.split
d=O/arm
def rows(p): return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
def obj(p): return json.loads(p.read_text())
result=obj(d/(split+'.agent.result.json'))
judged=rows(d/(split+'.agent.judged.jsonl'))
raw=rows(d/(split+'.agent.jsonl'))
assert len(raw)==len(judged)==result['n']
ids={r['id'] for r in raw}
def wilson(k,n):
    if n==0:return None
    z=1.959963984540054; p=k/n; den=1+z*z/n
    center=(p+z*z/(2*n))/den
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,center-h),min(1,center+h)]
def correctness(rs):return {r['id']:r.get('verdict')=='correct' and not r.get('err') and not r.get('judge_err') for r in rs}
def compare(x,y):
    shared=x.keys()&y.keys()
    if not shared:return None
    up=sum(x[i] and not y[i] for i in shared); down=sum(y[i] and not x[i] for i in shared)
    n=up+down
    return {'paired_n':len(shared),'improved':up,'worse':down,'delta_pp':100*(up-down)/len(shared),
            'p_exact':1.0 if not n else min(1,2*sum(math.comb(n,i) for i in range(min(up,down)+1))/2**n)}
basepaths=[O/'G2'/(split+'.judged.jsonl')]
if split=='dev':basepaths.insert(0,E/'results'/'G2'/'f100.judged.jsonl')
base={}
for p in basepaths:base.update(correctness(rows(p)))
vs={'G2':compare(correctness(judged),base)}
if arm=='R4-K':vs['R4-X']=compare(correctness(judged),correctness(rows(O/'R4-X'/(split+'.agent.judged.jsonl'))))
if arm=='R4':vs['R0']=compare(correctness(judged),correctness(rows(O/'R0'/(split+'.agent.judged.jsonl'))))

def cost(model,usage):
    if not usage or 'prompt_tokens' not in usage or 'completion_tokens' not in usage:return None
    p=usage['prompt_tokens']; c=usage['completion_tokens']
    tier=next((t for t in prices['models'][model]['tiers'] if t['max_input'] is None or p<=t['max_input']),None)
    if tier is None:return None
    return (Decimal(p)*Decimal(tier['input'])+Decimal(c)*Decimal(tier['output']))/Decimal(prices['unit_tokens'])
agent_calls=[(c['model'],c.get('usage')) for c in rows(d/'agent-calls.jsonl') if c.get('api_called') and c['question_id'] in ids]
phase=obj(d/(split+'.agent.score.judge.timing.json'))
start=datetime.fromisoformat(phase['start_kst']); end=datetime.fromisoformat(phase['end_kst'])
judge_events=[c for c in rows(d/'qwen.calls.jsonl') if c.get('version')=='JUDGE-v1' and not c.get('cache_hit') and start<=datetime.fromisoformat(c['at'])<=end]
new=agent_calls+[(c['model'],c.get('usage')) for c in judge_events]
reconciled_path=d/(split+'.agent.usage-reconciled.json')
if reconciled_path.exists():
    reconciled=obj(reconciled_path)
    relay=rows(d/(split+'.relay-masked-traces.jsonl'))
    proxy_agent=(split=='test' or arm in ('R4-X','R4-K'))
    def relay_usage(r):
        if r.get('input_tokens') is None or r.get('output_tokens') is None:return None
        return {'prompt_tokens':r['input_tokens'],'completion_tokens':r['output_tokens']}
    new=[(r['model'],relay_usage(r)) for r in relay if r['model']=='qwen3.8-max' or proxy_agent]
    if not proxy_agent:
        new += agent_calls+[(c['model'],c.get('usage')) for c in reconciled['orphan_cache_responses']]
historical=[]
if split=='dev':
    prior=E/'results'/arm
    seed={r['id']:r for r in rows(prior/'s30.jsonl') if not r.get('err')}
    seed_ids={r['id'] for r in raw if seed.get(r['id'])==r}
    historical += [(c['model'],c.get('usage')) for c in rows(prior/'agent-calls.jsonl') if c.get('api_called') and c['question_id'] in seed_ids]
    oldjudge={r['id']:r for r in rows(prior/'s30.judged.jsonl')}
    for r in judged:
        old=oldjudge.get(r['id'])
        if r['id'] in seed_ids and r.get('judge_cache_hit') and old and not old.get('judge_cache_hit') and old.get('judge_usage'):
            historical.append((common.JUDGE_MODEL,old['judge_usage']))
def cost_summary(cs):
    values=[cost(m,u) for m,u in cs]
    known=sum((v for v in values if v is not None),Decimal(0))
    return {'actual_calls':len(cs),'unknown_price_or_usage_calls':sum(v is None for v in values),'known_list_usd':float(known),
      'known_list_usd_per_question':float(known/Decimal(result['n'])) if result['n'] else None}
out={'arm':arm,'split':split,'n':result['n'],'n_with_evidence':result['n_with_evidence'],'correct':result['correct'],
     'correct_rate':result['correct']/result['n'] if result['n'] else None,'wilson95':wilson(result['correct'],result['n']),
     'paired_accuracy':vs,'cost_new_calls':cost_summary(new),'cost_with_seed_S30':cost_summary(new+historical),
     'price_source':prices['source'],'price_checked_at_kst':prices['read_at_kst'],
     'cost_policy':'Observed token list-price estimate, excludes cache discounts and unknown usage; actual invoice unverified.',
     'cost_measurement_source':'relay actual calls when proxied, local ledger and complete orphan cache responses when direct' if reconciled_path.exists() else 'local call ledger'}
(d/(split+'.agent.stats.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(out,ensure_ascii=False))
