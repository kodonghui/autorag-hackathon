"""Encode original V2 chunks (including line breaks) directly via native KURE Sparse."""
import json
import math
import os
from pathlib import Path
import urllib.request
import sys
import re
from v2_prep import ROOT, CHUNKS, INDEX, READY, read_jsonl, atomic_json, write_jsonl, sha256_file, now, kst, signal

def encode(texts,url):
    body=json.dumps({'inputs':texts},ensure_ascii=False).encode()
    req=urllib.request.Request(url+'/embed_sparse',data=body,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=600) as r:
        values=json.load(r)
    assert len(values)==len(texts)
    for vec in values:
        assert vec and all(isinstance(v['index'],int) and math.isfinite(v['value']) for v in vec)
    return values

def from_agent():
    """Reuse the native KURE vectors after exact token-ID equivalence proof."""
    import lance
    start=now()
    meta=json.loads((READY/'index-agent-bm25-kure.done').read_text())
    proof=json.loads((READY/'kure-token-equivalence.json').read_text())
    chunks=read_jsonl(CHUNKS)
    assert proof['equal']==len(chunks) and not proof['different']
    assert meta['lance_count']['unique_doc_ids']==len(chunks)
    path=Path(meta['path'])/'.minsync'/'store'/'documents.lance'
    rows=lance.dataset(str(path)).to_table(columns=['path','sparse_model','sparse_indices','sparse_values']).to_pylist()
    out=[]
    for r in rows:
        n=int(re.search(r'chunk-(\d+)\.md',r['path'])[1])
        assert r['sparse_model']=='nlpai-lab/KURE-Sparse-nano'
        assert r['sparse_indices'] and len(r['sparse_indices'])==len(r['sparse_values'])
        out.append(dict(id=n,indices=r['sparse_indices'],values=r['sparse_values']))
    out.sort(key=lambda r:r['id'])
    assert [r['id'] for r in out]==list(range(len(chunks)))
    # Direct original-text partial sample verifies shared float vectors.
    partial=INDEX/'kure.sparse.partial'
    sample=read_jsonl(partial)
    max_delta=0
    for r in sample:
        a=dict(zip(r['indices'],r['values']))
        b=dict(zip(out[r['id']]['indices'],out[r['id']]['values']))
        assert a.keys()==b.keys()
        max_delta=max(max_delta,max(abs(a[k]-b[k]) for k in a))
    assert max_delta<0.001
    output=INDEX/'kure.sparse.jsonl'
    write_jsonl(output,out)
    url='http://127.0.0.1:'+(ROOT/'kure-server'/'port').read_text().strip()
    signal('index-kure', dict(path=str(output),backend='native-kure-tei-sparse-dot',
        url=url,query_endpoint=url+'/embed_sparse',model='nlpai-lab/KURE-Sparse-nano',
        query_prefix='[Q] ',passage_prefix='[D] ',chunks_sha256=sha256_file(CHUNKS),
        chunks=len(chunks),sha256=sha256_file(output),start_kst=kst(start),end_kst=kst(now()),
        text_normalization='none for general RAG; all original vs Agent normalized text KURE token IDs identical',
        shared_index=meta['workspace'],tokenizer_equivalence=proof,
        direct_vector_comparison={'samples':len(sample),'max_absolute_float_delta':max_delta},
        same_as_R0='same native KURE Sparse model and [Q]/[D] prefixes; same local model served over TEI'))

if __name__=='__main__':
    if '--from-agent' in sys.argv:
        from_agent()
        raise SystemExit(0)
    start=now()
    chunks=read_jsonl(CHUNKS)
    port=(ROOT/'kure-server'/'port').read_text().strip()
    url=f'http://127.0.0.1:{port}'
    output=INDEX/'kure.sparse.jsonl'
    tmp=output.with_suffix('.partial')
    rows=read_jsonl(tmp) if tmp.exists() else []
    assert all(row['id']==i for i,row in enumerate(rows))
    with tmp.open('a') as f:
        for i in range(len(rows),len(chunks),16):
            batch=chunks[i:i+16]
            vectors=encode(['[D] '+c['text'] for c in batch],url)
            for c,vec in zip(batch,vectors):
                row=dict(id=c['id'],indices=[x['index'] for x in vec],values=[x['value'] for x in vec])
                f.write(json.dumps(row,separators=(',',':'))+'\n')
            f.flush()
            if i%64==0:print('KURE',i+len(batch),'/',len(chunks),flush=True)
    os.replace(tmp,output)
    assert len(read_jsonl(output))==len(chunks)
    signal('index-kure',dict(path=str(output),backend='native-kure-tei-sparse-dot',
          url=url,query_endpoint=url+'/embed_sparse',model='nlpai-lab/KURE-Sparse-nano',
          query_prefix='[Q] ',passage_prefix='[D] ',chunks_sha256=sha256_file(CHUNKS),
          chunks=len(chunks),sha256=sha256_file(output),start_kst=kst(start),end_kst=kst(now()),
          text_normalization='none; original line breaks preserved'))
