"""Native KURE model: cache exact token inputs, group by length to reduce padding."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import urllib.request
import lance
from v2_prep import ROOT, READY, CHUNKS, read_jsonl, atomic_json, now, kst

sys.path.insert(0,'/home/orca/.cache/uv/archive-v0/wzbzieoN0267P7Zb')
from tokenizers import Tokenizer
TOKENIZER_PATH=next(Path('/home/orca/work/qwen-prep/home/.cache/im-not-llm/models/models--nlpai-lab--KURE-Sparse-nano/snapshots').rglob('tokenizer.json'))
MODEL='nlpai-lab/KURE-Sparse-nano'
TOK=Tokenizer.from_file(str(TOKENIZER_PATH))
TOK_SHA=hashlib.sha256(TOKENIZER_PATH.read_bytes()).hexdigest()
CACHE=ROOT/'cache'/'kure-sparse-v2'
BASE='http://127.0.0.1:'+(ROOT/'kure-server'/'port').read_text().strip()

def key(text):
    ids=TOK.encode(text).ids
    k=hashlib.sha256((MODEL+'\n'+TOK_SHA+'\n'+','.join(map(str,ids))).encode()).hexdigest()
    return CACHE/(k+'.json'),len(ids)

def native(texts):
    raw=json.dumps({'inputs':texts},ensure_ascii=False).encode()
    req=urllib.request.Request(BASE+'/embed_sparse',data=raw,headers={'content-type':'application/json'})
    with urllib.request.urlopen(req,timeout=600) as r: rows=json.load(r)
    assert len(rows)==len(texts) and all(row for row in rows)
    return rows

def populate():
    start=now()
    old=ROOT/'agent-indexes-singleline'/'bm25-kure'/'.autorag'/'minsync'/'.minsync'/'store'/'documents.lance'
    rows=lance.dataset(str(old)).to_table(columns=['text','sparse_model','sparse_indices','sparse_values']).to_pylist()
    recovered=0
    for r in rows:
        if r['sparse_model']!=MODEL or not r['sparse_indices']:continue
        path,_=key('[D] '+r['text'])
        if not path.exists():
            atomic_json(path,[{'index':i,'value':v} for i,v in zip(r['sparse_indices'],r['sparse_values'])])
            recovered+=1
    chunks=read_jsonl(CHUNKS)
    texts={key('[D] '+c['text'])[0]:('[D] '+c['text'],key('[D] '+c['text'])[1]) for c in chunks}
    pending=sorted([(length,path,text) for path,(text,length) in texts.items() if not path.exists()],
        key=lambda x:(x[0],str(x[1])))
    print('recovered exact native vectors',recovered,'missing unique token inputs',len(pending),flush=True)
    for idx in range(0,len(pending),32):
        batch=pending[idx:idx+32]
        began=time.monotonic()
        results=native([x[2] for x in batch])
        for (_,path,_),vec in zip(batch,results):
            assert all(isinstance(v['index'],int) and math.isfinite(v['value']) for v in vec)
            atomic_json(path,vec)
        print('KURE cached',idx+len(batch),'/',len(pending),'len',batch[0][0],batch[-1][0],
              'seconds',round(time.monotonic()-began,2),flush=True)
    missing=[str(p) for p in texts if not p.exists()]
    assert not missing
    atomic_json(READY/'kure-cache-complete.json',{'unique_token_inputs':len(texts),'recovered_vectors':recovered,
        'computed_vectors':len(pending),'tokenizer_sha256':TOK_SHA,'model':MODEL,'start_kst':kst(start),'end_kst':kst(now()),
        'batching':'length-sorted native TEI batches of up to 32; same token IDs, model, prefix'})

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,status,obj):
        raw=json.dumps(obj,separators=(',',':')).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/health':self.respond(200,{'status':'ok'})
        else:self.respond(404,{'error':'unknown route'})
    def do_POST(self):
        try:
            assert self.path.rstrip('/')=='/embed_sparse'
            n=int(self.headers['Content-Length'])
            body=json.loads(self.rfile.read(n))
            texts=body['inputs']
            if isinstance(texts,str):texts=[texts]
            out=[]
            for text in texts:
                p,_=key(text)
                if not p.exists():
                    if text.startswith('[D] '):raise RuntimeError('unexpected missing passage token cache')
                    out.append(native([text])[0])
                else:out.append(json.loads(p.read_text()))
            self.respond(200,out)
        except Exception as exc:self.respond(502,{'error':type(exc).__name__})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['populate','serve']);a=p.parse_args()
    if a.phase=='populate':populate()
    else:
        server=HTTPServer(('127.0.0.1',0),Handler)
        atomic_json(ROOT/'kure-cache-relay.json',{'baseUrl':f'http://127.0.0.1:{server.server_port}','pid':__import__('os').getpid()})
        server.serve_forever()
