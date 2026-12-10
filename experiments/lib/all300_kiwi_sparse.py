"""R0-X/K fixed sparse+BM25 mirror retrieval, 4 query workers, no Qwen."""
import argparse,json,time,subprocess
from concurrent.futures import ThreadPoolExecutor,as_completed
from all300_eval import O,rows,retrieval_row,save_line
from g_rag_common import ROOT,DATASET,read_jsonl
p=argparse.ArgumentParser();p.add_argument('arm',choices=['R0-X','R0-K']);a=p.parse_args()
arm=a.arm; ws=ROOT/'ws'/('K'+arm[-1]+'-SB')/'.autorag/minsync'
cmd=['minsync','query','--format','json','--vector=false','--sparse=true','--bm25=true','-k','5']
for split in ['dev','test']:
    qs=read_jsonl(O/'R0-K'/f'{split}.questions.k.jsonl') if arm.endswith('K') else rows(split)
    def one(q):
        t=time.perf_counter()
        try:
            hits=json.loads(subprocess.check_output(cmd+[q['question_k' if arm.endswith('K') else 'question']],cwd=ws,timeout=120,stderr=subprocess.DEVNULL))
            docs=list(dict.fromkeys(h['path'][6:-6] for h in hits))
            assert all((DATASET/d).is_file() for d in docs)
            return retrieval_row(q,docs,(time.perf_counter()-t)*1000)
        except Exception as e:
            r=retrieval_row(q,[],(time.perf_counter()-t)*1000);r['err']=type(e).__name__;return r
    dst=O/arm/f'{split}.retrieval.jsonl'
    with dst.open('x') as f,ThreadPoolExecutor(max_workers=4) as pool:
        fs=[pool.submit(one,q) for q in qs]
        for i,r in enumerate(as_completed(fs),1):
            save_line(f,r.result())
            if i%10==0:print(arm,split,i,len(qs),flush=True)
