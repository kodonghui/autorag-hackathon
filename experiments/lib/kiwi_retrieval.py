"""BM25-only F100 on the shared KX-B/KK-B mirror indexes, no Qwen calls."""
import argparse, json, os, re, subprocess, time
from pathlib import Path
P=Path('/home/orca/work/qwen-exp')
DOC=Path('/home/orca/data/bootcamp-dummynator-scale')
ap=argparse.ArgumentParser()
ap.add_argument('cell',choices=['X','K'])
a=ap.parse_args().cell
out=P/'results'/('R4-'+a)
ws=P/'ws'/('K'+a+'-B')/'.autorag/minsync'
qs=[json.loads(s) for s in (P/'kiwi/questions.k.jsonl').read_text().splitlines()]
assert len(qs)==100
assert json.loads((out/'minsync-verify.json').read_text())['all_passed']
cmd=['nice','-n','19','env','CANDLE_NUM_THREADS=4','RAYON_NUM_THREADS=4','MATMUL_NUM_THREADS=4','TOKIO_WORKER_THREADS=2',
     'minsync','query','--format','json','--vector=false','--sparse=false','--bm25=true','-k','5']
fn=out/'f100.retrieval.jsonl'
assert not fn.exists()
with fn.open('w') as f:
    for q in qs:
        t=time.perf_counter()
        hits=json.loads(subprocess.check_output(cmd+[q['question_k' if a=='K' else 'question']],cwd=ws,timeout=120))
        ms=(time.perf_counter()-t)*1000
        assert isinstance(hits,list) and len(hits)<=5
        docs=[]
        for h in hits:
            assert h['mode']=='bm25' and h['path'].startswith('files/documents/') and h['path'].endswith('.md.md')
            p=h['path'][6:-6]
            assert (DOC/p).is_file() and (P/'kiwi'/a/(p+'.md')).is_file()
            if p not in docs: docs.append(p)
        gold=list(dict.fromkeys(e['file'] for e in q['evidence']))
        r={'id':q['id'],'type':q['type'],'gold':gold,'docs':docs,'hit':len(set(gold)&set(docs)),'need':len(gold),'ms':ms,'err':None,
           'pj_number_question':bool(re.search(r'PJ\s*-\s*\d+',q['question'],re.I))}
        f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
