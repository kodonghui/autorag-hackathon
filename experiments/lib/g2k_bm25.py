"""G2-K: change only G2's word+2gram tokenizer to Kiwi cong morphology."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from g2_bm25 import BM25, K1, B, tokenize as bigram_tokenize
from g_rag_common import (ROOT, GOLDEN, LIB, atomic_json, generation_rows,
                          gold_files, kst, now, read_jsonl, sha256_file, write_jsonl)


class KiwiTokenizer:
    def __init__(self):
        import kiwipiepy
        if kiwipiepy.__version__ != '0.25.1':
            raise RuntimeError('G2-K requires kiwipiepy 0.25.1')
        self.version = kiwipiepy.__version__
        self.kiwi = kiwipiepy.Kiwi(model_type='cong')

    def __call__(self, text):
        # Exactly KiWi A: tokenize each newline-delimited line separately,
        # retain all POS, flatten the forms for BM25 and lowercase.
        return [token.form.lower() for line in text.splitlines()
                for token in self.kiwi.tokenize(line) if token.form.strip()]


def record_phase(path, phase, start):
    end=now()
    record={'phase':phase,'start_kst':kst(start),'end_kst':kst(end),
            'wall_seconds':(end-start).total_seconds(),'usage':{},
            'tracing':{'succeeded':0,'failed':0,'skipped':0}}
    atomic_json(path,record)
    return record


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--tokenizer',choices=['kiwi','bigram'],required=True)
    p.add_argument('--questions',type=Path,default=GOLDEN)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--retrieval-only',action='store_true')
    args=p.parse_args()
    if sha256_file(args.questions)!=sha256_file(GOLDEN):
        raise ValueError('G2-K must use the identical golden-dev questions')
    if args.tokenizer=='bigram' and not args.retrieval_only:
        raise ValueError('bigram option is only for a local search parity check')
    arm='G2-K' if args.tokenizer=='kiwi' else 'G2-parity'
    out=args.out; out.parent.mkdir(parents=True,exist_ok=True)
    qrows=read_jsonl(args.questions)
    if len(qrows)!=100: raise ValueError('expected F100')
    start=now()
    chunk_path=ROOT/'results'/'G2'/'chunks.jsonl'
    chunks=read_jsonl(chunk_path)
    # The input file is read directly from G2, not copied or re-chunked.
    tokenizer=KiwiTokenizer() if args.tokenizer=='kiwi' else bigram_tokenize
    bm25=BM25(chunks,tokenizer=tokenizer)
    meta={'arm':arm,'chunks':len(chunks),'documents':len({c['doc'] for c in chunks}),
          'chunk_source':str(chunk_path),'chunks_sha256':sha256_file(chunk_path),
          'golden_sha256':sha256_file(args.questions),'tokenizer':args.tokenizer,
          'kiwi_version':getattr(tokenizer,'version',None),'kiwi_model_type':'cong' if args.tokenizer=='kiwi' else None,
          'kiwi_PJ018_tokens':tokenizer('PJ-018'),'g2_PJ018_tokens':bigram_tokenize('PJ-018'),
          'k1':K1,'b':B,'idf':'log(1+(N-df+0.5)/(df+0.5))','avgdl':bm25.avgdl,'vocabulary':len(bm25.postings)}
    atomic_json(out.parent/'index.json',meta)
    record_phase(out.parent/(out.stem+'.index.timing.json'),'index',start)
    print(f'{arm}: {len(chunks)} chunks, {len(bm25.postings)} terms',flush=True)

    start=now(); result=[]; selected={}
    for q in qrows:
        t=time.perf_counter(); top=bm25.retrieve(q['question']); ms=(time.perf_counter()-t)*1000
        docs=list(dict.fromkeys(c['doc'] for c in top)); gold=gold_files(q)
        result.append({'id':q['id'],'type':q['type'],'gold':gold,'docs':docs,'hit':len(set(gold)&set(docs)),
                       'need':len(gold),'ms':ms,'err':None,
                       'chunks':[{k:c[k] for k in ('id','doc','start')} for c in top]})
        selected[q['question']]=(top,ms)
    retrieval_path=out.with_suffix('.retrieval.jsonl')
    write_jsonl(retrieval_path,result)
    record_phase(out.parent/(out.stem+'.retrieval.timing.json'),'retrieval',start)
    search_summary=subprocess.run([sys.executable,str(LIB/'summarize.py'),str(retrieval_path)],
                                  capture_output=True,text=True,check=True)
    atomic_json(out.with_suffix('.retrieval.summary.json'),json.loads(search_summary.stdout))
    print(f'{arm}: retrieval-only finished ({len(result)} questions, Qwen calls 0)',flush=True)
    if args.retrieval_only:
        return
    # Use the exact already-measured ranking and include its measured search
    # duration in the end-to-end generation latency, as in G1's batch timing.
    generation_rows(arm,out,None,lambda question:selected[question],workers=args.workers)


if __name__=='__main__': main()
