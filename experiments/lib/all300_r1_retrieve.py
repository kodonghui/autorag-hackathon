"""R1 hybrid MinSync query: dense + SPLADE + BM25. Test measured once."""
import subprocess, json, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from all300_eval import O, rows, retrieval_row, save_line
from g_rag_common import ROOT, DATASET
ws=ROOT/'ws/R1-all300/.autorag/minsync'
cmd=['nice','-n','19','minsync','query','--format','json','--vector=true','--sparse=true','--bm25=true','-k','5']
def one(q):
    t=time.perf_counter()
    try:
        hits=json.loads(subprocess.check_output(cmd+[q['question']],cwd=ws,timeout=120,stderr=subprocess.DEVNULL))
        assert all(h['mode']=='vector+sparse+bm25' and h['path'].startswith('files/documents/') for h in hits)
        docs=list(dict.fromkeys(h['path'][6:-3] for h in hits))
        assert all((DATASET/d).is_file() for d in docs)
        return retrieval_row(q,docs,(time.perf_counter()-t)*1000)
    except Exception as e:
        r=retrieval_row(q,[],(time.perf_counter()-t)*1000); r['err']=type(e).__name__; return r
for split in ('dev','test'):
    qs=rows(split)
    dst=O/'R1'/(split+'.retrieval.jsonl')
    with dst.open('x') as f, ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(one,q) for q in qs]
        for i,future in enumerate(as_completed(futures),1):
            save_line(f,future.result())
            if i%10==0: print('R1',split,i,len(qs),flush=True)
