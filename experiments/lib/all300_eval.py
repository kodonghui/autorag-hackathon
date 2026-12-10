"""Frozen 300-question expansion. Existing dev rows are reused, test once."""
import argparse, heapq, json, math, os, subprocess, time
from array import array
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from g_rag_common import (ROOT, DATASET, Qwen, GEN_MODEL, JUDGE_MODEL, gen_messages,
    judge_messages, gold_files, read_jsonl, now, write_jsonl, cache_key, EMBED_MODEL)
from judge import parse_verdict
from g2_bm25 import BM25
from g2k_bm25 import KiwiTokenizer
from g1_dense import DIMENSIONS, batched

O = ROOT/'results'/'ALL300'
def rows(split): return read_jsonl(DATASET/('golden-'+split+'.jsonl'))
def save_line(f, row):
    f.write(json.dumps(row,ensure_ascii=False)+'\n'); f.flush()

def retrieval_row(q,docs,ms,**details):
    gold=gold_files(q)
    return dict(id=q['id'],type=q['type'],gold=gold,docs=docs,need=len(gold),
                hit=len(set(docs)&set(gold)),ms=ms,err=None,**details)

def run_retrieval(arm,split,permit_embeddings=False):
    qs=rows(split)
    dst=O/arm/(split+'.retrieval.jsonl')
    if dst.exists(): raise RuntimeError('retrieval already measured; will not repeat')
    if arm in ('G1','G2','G2-K'):
        chunks=read_jsonl(ROOT/'results'/'G2'/'chunks.jsonl')
        client=None
        if arm=='G1':
            cwd=ROOT/'results'/'G1'
            assert chunks==read_jsonl(cwd/'chunks.jsonl')
            cache=ROOT/'cache'/'emb'
            missing=[q for q in qs if not (cache/(cache_key(EMBED_MODEL,'emb-v1',q['question'])+'.json')).exists()]
            print(f'G1 {split}: {len(missing)}/{len(qs)} query embeddings missing',flush=True)
            if missing and not permit_embeddings:
                return False
            start=now()
            if missing:
                client=Qwen(arm,O/arm)
                with ThreadPoolExecutor(max_workers=4) as pool:
                    list(pool.map(client.embed,batched([q['question'] for q in missing])))
                client.finish(split+'.embed',start)
            def vector(q):
                data=json.loads((cache/(cache_key(EMBED_MODEL,'emb-v1',q)+'.json')).read_text())
                return data['response']['data'][0]['embedding']
            flat=array('f')
            with (cwd/'vectors.f32').open('rb') as f: flat.fromfile(f,len(chunks)*DIMENSIONS)
            vecs=[flat[i:i+DIMENSIONS] for i in range(0,len(flat),DIMENSIONS)]
            norms=[math.sqrt(math.sumprod(v,v)) for v in vecs]
            def retrieve(text):
                query=vector(text); norm=math.sqrt(math.sumprod(query,query))
                top=heapq.nlargest(5,range(len(vecs)),key=lambda i:(math.sumprod(vecs[i],query)/(norms[i]*norm),-i))
                return [chunks[i] for i in top]
        else:
            model=BM25(chunks,**({'tokenizer':KiwiTokenizer()} if arm=='G2-K' else {}))
            retrieve=model.retrieve
        with dst.open('x') as f:
            for q in qs:
                t=time.perf_counter(); top=retrieve(q['question']); ms=(time.perf_counter()-t)*1000
                docs=list(dict.fromkeys(c['doc'] for c in top))
                save_line(f,retrieval_row(q,docs,ms,chunks=[{k:c[k] for k in ('id','doc','start')} for c in top]))
    else:
        suffix=arm[-1]; sparse=arm.startswith('R0')
        ws=ROOT/'ws'/('K'+suffix+('-SB' if sparse else '-B'))/'.autorag/minsync'
        if suffix=='K':
            import kiwipiepy
            assert kiwipiepy.__version__=='0.25.1'
            kiwi=kiwipiepy.Kiwi(model_type='cong')
            query=lambda s:'\n'.join(' '.join(t.form for t in kiwi.tokenize(line) if t.form.strip()) for line in s.splitlines())
        else:
            query=lambda s:s
        cmd=['nice','-n','19','minsync','query','--format','json','--vector=false',f'--sparse={str(sparse).lower()}','--bm25=true','-k','5']
        with dst.open('x') as f:
            for q in qs:
                t=time.perf_counter()
                hits=json.loads(subprocess.check_output(cmd+[query(q['question'])],cwd=ws,timeout=120))
                docs=list(dict.fromkeys(h['path'][6:-6] for h in hits))
                assert all((DATASET/p).is_file() for p in docs)
                save_line(f,retrieval_row(q,docs,(time.perf_counter()-t)*1000))
    return True

def generate(arm,split,workers):
    qs={q['id']:q for q in rows(split)}
    src=read_jsonl(O/arm/(split+'.retrieval.jsonl'))
    assert len(src)==len(qs) and set(r['id'] for r in src)==qs.keys()
    dst=O/arm/(split+'.judged.jsonl')
    if dst.exists(): raise RuntimeError('already evaluated')
    chunks=read_jsonl(ROOT/'results'/'G2'/'chunks.jsonl')
    client=Qwen(arm,O/arm); started=now()
    def one(r):
        q=qs[r['id']]
        selected=[chunks[c['id']] for c in r['chunks']]
        assert all(c['doc']==rc['doc'] for c,rc in zip(selected,r['chunks']))
        row=dict(r); t=time.perf_counter()
        try:
            ans,usage,cached=client.chat(GEN_MODEL,'GEN-v1',gen_messages(q['question'],selected))
            row.update(answer=ans,usage=usage,cache_hit=cached,gen_ms=(time.perf_counter()-t)*1000)
            try:
                verdict,usage,cached=client.chat(JUDGE_MODEL,'JUDGE-v1',judge_messages(q,ans))
                row.update(parse_verdict(verdict),judge_usage=usage,judge_cache_hit=cached,judge_err=None)
            except Exception as e: row.update(verdict=None,judge_err=type(e).__name__)
        except Exception as e:
            row.update(answer='',err=type(e).__name__,verdict=None,judge_err='generation failed')
        return row
    try:
        with dst.open('x') as f, ThreadPoolExecutor(max_workers=workers) as pool:
            futures=[pool.submit(one,r) for r in src]
            for i,future in enumerate(as_completed(futures),1):
                save_line(f,future.result())
                if i%10==0: print(arm,split,'generated+judged',i,len(src),flush=True)
    finally: client.finish(split+'.genjudge',started)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('arm'); p.add_argument('split',choices=['dev','test']);p.add_argument('phase',choices=['retrieval','genjudge'])
    p.add_argument('--permit-embeddings',action='store_true'); p.add_argument('--workers',type=int,default=8)
    a=p.parse_args()
    if a.phase=='retrieval': run_retrieval(a.arm,a.split,a.permit_embeddings)
    else: generate(a.arm,a.split,a.workers)
if __name__=='__main__':main()
