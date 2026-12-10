"""Diagnostic only: test documented native query/document role separation.

Keeps G1's original compatible-API run and corpus vectors intact. Calls the
same Qwen host/model; cache keys contain the role and endpoint variant.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import statistics
import time

from g1_sanity import load_original, norm, batches, basic_metrics
from g_rag_common import (ROOT, EMBED_MODEL, Qwen, SafeAPIError, atomic_json,
                          cache_key, canonical, now, read_jsonl, write_jsonl)


ARM='G1-Q'
OUT=ROOT/'results'/ARM


def native_embed(client, texts, role):
    version='emb-native-'+role+'-v1'
    payload={'model':EMBED_MODEL,'input':{'texts':texts},
             'parameters':{'dimension':1024,'text_type':role,'output_type':'dense'}}
    key=cache_key(EMBED_MODEL,version,canonical(payload))
    response,_=client._request('/services/embeddings/text-embedding/text-embedding',EMBED_MODEL,version,payload,
                 ROOT/'cache'/'emb'/'batches'/(key+'.json'),sum(len(t.encode('utf-8')) for t in texts)+1024)
    # DashScope's native shape places embeddings under output and labels their
    # source positions text_index (some response versions use index).
    data=response.get('output',response).get('embeddings')
    if not isinstance(data,list):
        raise SafeAPIError('native embedding response shape not recognized')
    ordered=sorted(data,key=lambda x:x.get('text_index',x.get('index',-1)))
    if [x.get('text_index',x.get('index',-1)) for x in ordered]!=list(range(len(texts))):
        raise SafeAPIError('native embedding index mismatch')
    vecs=[x['embedding'] for x in ordered]
    if any(len(v)!=1024 or not all(math.isfinite(x) for x in v) or norm(v)==0 for v in vecs):
        raise SafeAPIError('native embedding dimensions/norm invalid')
    return vecs


def cosine(a,b):
    return math.sumprod(a,b)/(norm(a)*norm(b))


def main():
    started=now()
    OUT.mkdir(parents=True, exist_ok=True)
    folder,chunks,_,questions,rows,old,_,_=load_original()
    client=Qwen(ARM,OUT)
    client.base=client.base.split('/compatible-mode/',1)[0]+'/api/v1'
    try:
        # Ten fixed evenly spaced corpus chunks; no selection using results.
        control=[chunks[i]['text'] for i in range(0,len(chunks),math.ceil(len(chunks)/10))]
        new_docs=native_embed(client,control,'document')
        scores=[cosine(old[t],v) for t,v in zip(control,new_docs)]
        # Do not mix routes if document controls differ materially.
        control_info={'n':len(control),'min_cosine':min(scores),'median_cosine':statistics.median(scores)}
        atomic_json(OUT/'document_control.json',control_info)
        if min(scores)<0.999:
            raise SafeAPIError('native document vectors not equivalent to compatible-API corpus controls')
        question_texts=[q['question'] for q in questions]
        vectors={}; milliseconds={}
        def query_batch(batch):
            t=time.perf_counter(); v=native_embed(client,batch,'query'); ms=(time.perf_counter()-t)*1000
            return list(zip(batch,v,[ms]*len(batch)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            for batch in pool.map(query_batch,batches(question_texts)):
                for text,v,ms in batch:
                    vectors[text]=v; milliseconds[text]=ms
        norms=[norm(v) for v in rows]
        result=[]; compare=[]
        for q in questions:
            text=q['question']; v=vectors[text]; compare.append(cosine(old[text],v))
            t=time.perf_counter(); qnorm=norm(v)
            scores=[math.sumprod(doc,v)/(dn*qnorm) for doc,dn in zip(rows,norms)]
            top=sorted(range(len(scores)),key=lambda i:(-scores[i],i))[:5]
            docs=list(dict.fromkeys(chunks[i]['doc'] for i in top)); gold=sorted({e['file'] for e in q['evidence']})
            result.append({'id':q['id'],'type':q['type'],'gold':gold,'docs':docs,'hit':len(set(gold)&set(docs)),
                           'need':len(gold),'ms':milliseconds[text]+(time.perf_counter()-t)*1000,'err':None,
                           'chunks':[{k:chunks[i][k] for k in ('id','doc','start')} for i in top]})
        write_jsonl(OUT/'f100.retrieval.jsonl',result)
        write_jsonl(OUT/'query_rank_inputs.jsonl',[{'id':q['id'],'vector':vectors[q['question']]} for q in questions])
        old_rows={r['id']:r for r in read_jsonl(folder/'f100.jsonl')}
        report={'role':'query','document_control':control_info,'query_cosine_to_original':{'n':len(compare),'min':min(compare),
                'median':statistics.median(compare),'max':max(compare)},'retrieval':basic_metrics(result),
                'same_top5_chunk_order':sum(old_rows[r['id']]['chunks']==r['chunks'] for r in result),
                'same_document_order':sum(old_rows[r['id']]['docs']==r['docs'] for r in result)}
        atomic_json(OUT/'query_role.json',report); print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:
        client.finish('role_check',started)


if __name__=='__main__': main()
