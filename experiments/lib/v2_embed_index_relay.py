"""Loopback-only cached prep adapter for MinSync's OpenAI embeddings."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from v2_prep import ROOT, PrepQwen, atomic_json

os.environ['QWEN_BASE_URL']='http://127.0.0.1:18765/exp:v2-prep/compatible-mode/v1'
client=PrepQwen('v2-prep-agent-index',ROOT/'PREP-agent-embedding')
client.emb_cache=ROOT/'cache'/'emb-agent-v2'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def respond(self,status,value):
        body=json.dumps(value,separators=(',',':')).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        try:
            if self.path.rstrip('/') not in ('/v1/embeddings','/v1/v1/embeddings','/embeddings'):
                return self.respond(404,{'error':{'message':'unsupported route'}})
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<20_000_000:raise ValueError()
            obj=json.loads(self.rfile.read(n))
            if obj.get('model')!='text-embedding-v4':raise ValueError()
            texts=obj['input']
            if isinstance(texts,str):texts=[texts]
            if not isinstance(texts,list) or not texts or not all(isinstance(t,str) for t in texts):raise ValueError()
            vectors=[]
            for i in range(0,len(texts),10):
                vectors.extend(client.embed(texts[i:i+10]))
            self.respond(200,{'object':'list','model':'text-embedding-v4',
                'data':[{'object':'embedding','index':i,'embedding':v} for i,v in enumerate(vectors)],
                'usage':{'prompt_tokens':0,'total_tokens':0}})
        except Exception as exc:
            self.respond(502,{'error':{'message':type(exc).__name__}})

if __name__=='__main__':
    server=HTTPServer(('127.0.0.1',0),Handler)
    atomic_json(ROOT/'PREP-agent-embedding-relay.json',
                {'baseUrl':f'http://127.0.0.1:{server.server_port}/v1','pid':os.getpid()})
    server.serve_forever()
