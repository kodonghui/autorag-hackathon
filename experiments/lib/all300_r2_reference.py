"""R2 reference (not Agent): frozen Lite top50 chunks -> qwen3-rerank -> top5."""
import json,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from all300_eval import O,rows,retrieval_row,save_line
from g_rag_common import ROOT,Qwen,cache_key,canonical,read_jsonl,now,atomic_json,sha256_file
import g_rag_common
g_rag_common.TOKEN_LIMIT=float('inf')
model='qwen3-rerank'; version='RERANK-v1'; arm='R2-reference'
rdir=O/'R2'; udir=O/arm; udir.mkdir(exist_ok=True)
client=Qwen(arm,udir)
config={'model':model,'version':version,'top_candidates':50,'top_selected_chunks':5,'dedup_document_paths_after_top5':True,
        'candidate_source':'A frozen Lite.retrieve top50','prior_s30_source':str(ROOT/'results/R2/reference.s30.jsonl')}
started=now()
def eval_split(split):
    qs={q['id']:q for q in rows(split)}
    candidates={r['id']:r for r in read_jsonl(O/'A'/f'{split}.cands50.jsonl')}
    assert candidates.keys()==qs.keys()
    dst=rdir/f'{split}.reference.jsonl'
    existing={}
    if split=='dev':
        for r in read_jsonl(ROOT/'results/R2/reference.s30.jsonl'):
            if r.get('err'):continue
            c=candidates[r['id']]
            assert all(c['cands'][x['candidate_rank']-1]['doc']==x['doc'] for x in r['selected'])
            existing[r['id']]=r
    def one(q):
        c=candidates[q['id']]; assert len(c['cands'])==50
        t=time.perf_counter(); docs=[]; selected=[]; err=None; usage={}
        try:
            payload={'model':model,'query':q['question'],'documents':[x['chunk_text'] for x in c['cands']]}
            digest=cache_key(model,version,canonical(payload))
            response,cached=client._request('/reranks',model,version,payload,client.cache/(digest+'.json'),len(canonical(payload).encode())+2048)
            assert len(response['results'])>=5 and len({x['index'] for x in response['results']})==len(response['results'])
            top=sorted(response['results'],key=lambda x:-x['relevance_score'])[:5]
            selected=[{'candidate_rank':x['index']+1,'doc':c['cands'][x['index']]['doc'],'score':x['relevance_score']} for x in top]
            docs=list(dict.fromkeys(x['doc'] for x in selected));usage=response.get('usage',{})
        except Exception as e:err=type(e).__name__
        row=retrieval_row(q,docs,(time.perf_counter()-t)*1000,selected=selected,usage=usage)
        row['err']=err
        return row
    with dst.open('x') as f,ThreadPoolExecutor(max_workers=8) as pool:
        for row in existing.values():save_line(f,row)
        fs=[pool.submit(one,q) for id,q in qs.items() if id not in existing]
        for i,r in enumerate(as_completed(fs),len(existing)+1):
            save_line(f,r.result())
            if i%10==0:print(split,i,len(qs),flush=True)
    assert len(read_jsonl(dst))==len(qs)
try:
    atomic_json(udir/'config.json',config)
    eval_split('dev')
    atomic_json(udir/'test-freeze.json',{**config,'at':now().isoformat(),'dev_cands_sha256':sha256_file(O/'A/dev.cands50.jsonl'),
                  'test_cands_sha256':sha256_file(O/'A/test.cands50.jsonl')})
    eval_split('test')
finally:client.finish('reference.all300',started)
