"""R1/R5 per-arm cached loopback embedding and rerank wire relay."""
import argparse, hashlib, json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import g_rag_common as common
from g_rag_common import ROOT,Qwen,canonical,cache_key,atomic_json
from g1_dense import batched
p=argparse.ArgumentParser(); p.add_argument('arm',choices=['R1','R5']); a=p.parse_args()
out=ROOT/'results'/'ALL300'/a.arm
common.TOKEN_LIMIT=float('inf') # shared USD stop is checked by Agent parent
client=Qwen(a.arm,out)
locks={}; lock=threading.Lock()
def request_rerank(body):
    payload={'model':'qwen3-rerank','query':body['query'],'documents':body['documents']}
    digest=cache_key(payload['model'],'RERANK-v1',canonical(payload))
    with lock: klock=locks.setdefault(digest,threading.Lock())
    with klock:
        response,_=client._request('/reranks',payload['model'],'RERANK-v1',payload,client.cache/(digest+'.json'),len(canonical(payload).encode())+1024)
    result=sorted(response['results'],key=lambda x:-x['relevance_score'])[:body.get('top_n',len(payload['documents']))]
    return {'model':payload['model'],'results':result,'usage':response.get('usage',{})}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        try:
            b=json.loads(self.rfile.read(int(self.headers['content-length'])))
            if self.path in ('/v1/embeddings','/embeddings','/v1/v1/embeddings') and b['model']=='text-embedding-v4':
                texts=b['input']; texts=[texts] if isinstance(texts,str) else texts
                vectors=[]
                for batch in batched(texts): vectors.extend(client.embed(batch))
                obj={'object':'list','model':'text-embedding-v4','data':[{'index':i,'object':'embedding','embedding':v} for i,v in enumerate(vectors)],'usage':{'prompt_tokens':0,'total_tokens':0}}
            elif self.path=='/rerank' and a.arm=='R5' and b['model']=='qwen3-rerank':
                obj=request_rerank(b)
            else: raise ValueError('unsupported route')
            status=200
        except Exception as e:
            status=429 if isinstance(e,common.SafeAPIError) and str(e)=='HTTP 429' else 502
            obj={'error':type(e).__name__}
        raw=json.dumps(obj).encode()
        self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
atomic_json(out/'relay.json',{'baseUrl':f'http://127.0.0.1:{server.server_port}','pid':os.getpid(),'arm':a.arm})
try: server.serve_forever()
finally: client.finish('relay',common.now())
