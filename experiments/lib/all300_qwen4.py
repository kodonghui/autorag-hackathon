"""Second-stage, post-hoc qwen4-max final GEN only; reuse frozen top5 inputs.

The old GEN-v1 cache key and cached answer are verified before making the new
model call. Retrieval and query decomposition are not rerun.
"""
import argparse,hashlib,json,time,os
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from all300_eval import O,rows,save_line
from g_rag_common import ROOT,Qwen,GEN_MODEL,JUDGE_MODEL,cache_key,canonical,gen_messages,judge_messages,atomic_json,read_jsonl,now
from r3_eval import load_parsed
from judge import parse_verdict
from qwen_quota_guard import STOP
import g_rag_common
g_rag_common.TOKEN_LIMIT=float('inf')
p=argparse.ArgumentParser();p.add_argument('winner',choices=['G1','G2','G2-K','R3','R5']);p.add_argument('--prepare-only',action='store_true');p.add_argument('--workers',type=int,default=8);a=p.parse_args()
winner=a.winner; src=O/winner; arm=f'{winner}-Q4'; out=O/arm; out.mkdir(exist_ok=True)
model='qwen4-max'
paths=load_parsed()
chunks=read_jsonl(ROOT/'results'/'G2'/'chunks.jsonl') if winner.startswith('G') else []
prepared=[]; estimated_input=estimated_output=0; missing_usage=0
for split in ('dev','test'):
    qs={q['id']:q for q in rows(split)}
    j={r['id']:r for r in read_jsonl(src/f'{split}.judged.jsonl')}
    assert j.keys()==qs.keys(),f'{winner} {split}: 300 complete answers required'
    ret={r['id']:r for r in read_jsonl(src/f'{split}.retrieval.jsonl')} if winner!='R5' else j
    r0={r['id']:r for r in read_jsonl(O/'R0'/f'{split}.agent.jsonl')} if winner=='R3' else {}
    for qid,q in qs.items():
        old=j[qid]; ranking=ret[qid]; evidence=[]
        if winner.startswith('G'):
            evidence=[chunks[c['id']] for c in ranking['chunks']]
            assert [c['doc'] for c in evidence]==[c['doc'] for c in ranking['chunks']]
        elif winner=='R3':
            for e in ranking['evidence']:
                d=e['doc']
                if e['mode']=='parsed_full':text=paths[d].read_text(encoding='utf-8')
                elif e['mode']=='r0_excerpt':
                    es=[ev.get('excerpt','') for result in r0[qid].get('results',[]) if result['source']==d for ev in result.get('evidence',[])]
                    text='\n'.join(dict.fromkeys(x for x in es if isinstance(x,str) and x.strip()))
                else:text=''
                assert hashlib.sha256(text.encode()).hexdigest()==e['sha256']
                evidence.append({'doc':d,'text':text})
        else:
            evidence=[{'doc':d,'text':paths[d].read_text(encoding='utf-8')} for d in ranking['docs']]
        messages=gen_messages(q['question'],evidence)
        digest=cache_key(GEN_MODEL,'GEN-v1',canonical(messages))
        cache=ROOT/'cache'/winner/(digest+'.json')
        match=False
        if cache.exists():
            response=json.loads(cache.read_text())['response']
            match=response['choices'][0]['message']['content']==old.get('answer')
        # A prior failure may have no successful GEN response. Never invent
        # an original final prompt or regenerate an unchanged failed retrieval.
        if not match and old.get('answer') and not old.get('err'):
            raise ValueError(f'{winner}/{split}/{qid}: original GEN prompt/answer cache mismatch')
        u=old.get('usage') or {}
        inp=u.get('prompt_tokens',u.get('input_tokens')); op=u.get('completion_tokens',u.get('output_tokens'))
        if inp is None or op is None:missing_usage+=1
        else:estimated_input+=inp;estimated_output+=op
        prepared.append((split,q,old,ranking,messages,digest,match))
manifest={'winner':winner,'model':model,'prior_model':GEN_MODEL,'judge_model':JUDGE_MODEL,'prompt':'GEN-v1','n':len(prepared),
          'old_final_gen_cache_verified_n':sum(x[-1] for x in prepared),'old_usage_missing_n':missing_usage,
          'observed_old_gen_input_tokens':estimated_input,'observed_old_gen_output_tokens':estimated_output,
          'qwen4_final_gen_cost_estimate_usd':estimated_input*1.5/1_000_000+estimated_output*4.5/1_000_000,
          'pricing':'report.py prices.json qwen4-max list price input 1.5 / output 4.5 USD per 1M; grading extra',
          'ids_and_old_prompt_hashes':[{ 'split':s,'id':q['id'],'old_cache_sha256':d,'old_answer_verified':m} for s,q,o,r,msg,d,m in prepared],
          'design':'post-hoc same test reused; no ranking or query decomposition rerun'}
atomic_json(out/'prepare.json',manifest)
print('Prepared',winner,len(prepared),'verified old prompts',manifest['old_final_gen_cache_verified_n'],'estimated final gen USD',manifest['qwen4_final_gen_cost_estimate_usd'],flush=True)
if a.prepare_only:raise SystemExit(0)
client=Qwen(arm,out)
run_started=now()
def one(job):
    split,q,old,ranking,messages,digest,match=job
    row={k:ranking[k] for k in ('id','type','gold','docs','hit','need','ms','err') if k in ranking}
    row.update(old_prompt_cache_verified=match,prior_verdict=old.get('verdict'),prior_answer_error=old.get('err'),model=model)
    start=time.perf_counter()
    if not match:
        return {**row,'answer':'','err':'prior final GEN prompt unavailable','verdict':None,'judge_err':'not generated'}
    try:
        ans,usage,cached=client.chat(model,'GEN-v1',messages)
        row.update(answer=ans,usage=usage,cache_hit=cached,gen_ms=(time.perf_counter()-start)*1000)
        v,ju,jc=client.chat(JUDGE_MODEL,'JUDGE-v1',judge_messages(q,ans))
        row.update(parse_verdict(v),judge_usage=ju,judge_cache_hit=jc,judge_err=None)
    except Exception as e:row.update(verdict=None,judge_err=type(e).__name__)
    return row
try:
    for split in ('dev','test'):
        jobs=[x for x in prepared if x[0]==split]; dst=out/f'{split}.judged.jsonl'
        have={r['id'] for r in read_jsonl(dst)} if dst.exists() else set()
        started=now()
        with dst.open('a') as f,ThreadPoolExecutor(max_workers=a.workers) as pool:
            fs=[pool.submit(one,x) for x in jobs if x[1]['id'] not in have]
            for i,r in enumerate(as_completed(fs),1):
                save_line(f,r.result())
                if i%10==0:print(arm,split,i,len(fs),flush=True)
        if STOP.exists():break
finally:client.finish('qwen4-final-stage',run_started)
