"""Frozen R5 combination: R1+R2-in Agent topK=25, KT RRF k=60, GEN/JUDGE-v1."""
import argparse,json,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from all300_eval import O,rows,retrieval_row,save_line
from g_rag_common import ROOT,Qwen,GEN_MODEL,JUDGE_MODEL,gen_messages,judge_messages,now
from r3_graph import KnowledgeGraph,rrf
from r3_eval import load_parsed
from judge import parse_verdict
import g_rag_common
g_rag_common.TOKEN_LIMIT=float('inf')
p=argparse.ArgumentParser();p.add_argument('split',choices=['dev','test']);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
out=O/'R5'; split=a.split
gold={q['id']:q for q in rows(split)}
graph=KnowledgeGraph(ROOT/'results'/'R3'/'kt.rows.jsonl')
paths=load_parsed()
client=Qwen('R5',out); started=now()
def one(agent):
    q=gold[agent['id']]
    t=time.perf_counter()
    expanded=graph.expand(q['question']); fused=rrf(agent['docs'],expanded['graph_docs'])
    docs=[x['doc'] for x in fused[:5]]
    graph_ms=(time.perf_counter()-t)*1000
    row=retrieval_row(q,docs,graph_ms,agent_docs=agent['docs'],agent_err=agent.get('err'),agent_ms=agent['ms'],graph_ms=graph_ms,fused=fused[:25])
    # Preserve pipeline failure even if graph alone returns candidates.
    row['err']=agent.get('err')
    def grade(answer):
        if not answer: return {'verdict':None,'judge_err':'missing answer'}
        try:
            v,usage,cache=client.chat(JUDGE_MODEL,'JUDGE-v1',judge_messages(q,answer))
            return {**parse_verdict(v),'judge_err':None,'judge_usage':usage,'judge_cache_hit':cache}
        except Exception as e:return {'verdict':None,'judge_err':type(e).__name__}
    try:
        evidence=[{'doc':d,'text':paths[d].read_text()} for d in docs]
        answer,usage,cache=client.chat(GEN_MODEL,'GEN-v1',gen_messages(q['question'],evidence))
        row.update(answer=answer,usage=usage,cache_hit=cache,answer_ms=(time.perf_counter()-t)*1000+agent['ms'])
        row.update(grade(answer))
    except Exception as e: row.update(answer='',err=type(e).__name__,verdict=None,judge_err='generation failed')
    agent_only={**agent,**grade(agent.get('answer',''))}
    row['ms']=(time.perf_counter()-t)*1000+agent['ms']
    return row,agent_only
src=out/(split+'.agent.jsonl')
dst=out/(split+'.judged.jsonl'); dst_agent=out/(split+'.agent.judged.jsonl')
assert not dst.exists() and not dst_agent.exists()
try:
    # Process all available rows; preserve partial work if Agent budget stops.
    with dst.open('x') as f,dst_agent.open('x') as fa,ThreadPoolExecutor(max_workers=a.workers) as pool:
        agents=[json.loads(x) for x in src.read_text().splitlines() if x]
        futures=[pool.submit(one,r) for r in agents]
        for i,future in enumerate(as_completed(futures),1):
            combined,agent=future.result();save_line(f,combined);save_line(fa,agent)
            if i%10==0: print(split,i,len(agents),flush=True)
finally: client.finish(split+'.finalize',started)
