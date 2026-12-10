// OpenRouter's /rerank request/response is translated to the Qwen /reranks API.
// No retrieval or scoring is done outside the underlying Qwen call; this is a
// wire-format adapter, preserving Agent's candidate pool and requested topN.
import { createServer } from 'node:http';
import { RERANK_BASE, installCache } from './r12_cached_fetch.mjs';
import { readFileSync, writeFileSync, appendFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export async function startRerankAdapter(outDir) {
  const records=[];
  const server=createServer(async(req,res)=>{
    const record={started:Date.now(),path:req.url};
    records.push(record);
    function reply(status,obj){
      record.http=status;record.ended=Date.now();
      if(outDir)appendFileSync(join(outDir,'adapter-calls.jsonl'),JSON.stringify(record)+'\n',{mode:0o600});
      res.writeHead(status,{'content-type':'application/json'});res.end(JSON.stringify(obj));
    }
    try{
      if(req.method!=='POST'||req.url?.split('?')[0]!=='/rerank')return reply(404,{error:'unsupported route'});
      const bytes=[];for await(const c of req)bytes.push(c);
      const body=JSON.parse(Buffer.concat(bytes).toString('utf8'));
      if(body.model!=='qwen3-rerank'||typeof body.query!=='string'||!Array.isArray(body.documents)||body.documents.some(d=>typeof d!=='string'))return reply(400,{error:'invalid rerank payload'});
      record.documents=body.documents.length;record.top_n=body.top_n;
      const r=await fetch(RERANK_BASE+'/reranks',{
        method:'POST',headers:{'content-type':'application/json',authorization:`Bearer ${process.env.QWEN_API_KEY}`},
        body:JSON.stringify({model:body.model,query:body.query,documents:body.documents}),
        signal:AbortSignal.timeout(60000)
      });
      record.upstream_http=r.status;
      if(!r.ok)return reply(r.status,{error:`Qwen reranks HTTP ${r.status}`});
      const data=await r.json();
      if(!Array.isArray(data.results))return reply(502,{error:'missing Qwen results'});
      // Stable descending relevance-score order, preserving original indexes.
      const results=data.results.map(x=>({index:x.index,relevance_score:x.relevance_score}))
        .sort((a,b)=>b.relevance_score-a.relevance_score).slice(0,body.top_n??data.results.length);
      record.returned=results.length;
      return reply(200,{model:body.model,results,usage:data.usage});
    }catch(e){return reply(502,{error:e?.name??'adapter error'});}
  });
  // Permit restarting only the transport relay at the same loopback address
  // after dev; the frozen Agent/reranker configuration remains identical.
  const port=Number(process.env.RERANK_ADAPTER_PORT??0);
  if(!Number.isSafeInteger(port)||port<0||port>65535)throw new Error('invalid adapter port');
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',resolve);});
  return {baseUrl:`http://127.0.0.1:${server.address().port}`,records,close:()=>new Promise(r=>server.close(r))};
}

if(process.argv[1]===fileURLToPath(import.meta.url)){
  const [outDir,template]=process.argv.slice(2);
  if(!outDir||!template)throw new Error('usage: r2_adapter.mjs <outDir> <direct config>');
  const config=JSON.parse(readFileSync(template,'utf8'));
  const cache=installCache({arm:config.arm??'R2',outDir,phase:'rerank-in'});
  const adapter=await startRerankAdapter(outDir);
  config.rerank.baseUrl=adapter.baseUrl;
  writeFileSync(join(outDir,(config.arm??'R2')+'-in.json'),JSON.stringify(config,null,2));
  console.log(`${config.arm??'R2'} wire adapter ready: ${adapter.baseUrl}`);
  for(const signal of ['SIGINT','SIGTERM'])process.once(signal,async()=>{await adapter.close();await cache.flush();process.exit(0);});
}
