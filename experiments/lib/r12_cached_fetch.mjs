// Cache Qwen responses (including streaming chat completions), track actual
// upstream calls/usage and send metadata-only PII-safe LangSmith traces.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync, renameSync, existsSync, appendFileSync, openSync, closeSync, unlinkSync } from 'node:fs';
import { join } from 'node:path';
import { traceLLM } from './lstrace.mjs';

export const QWEN_BASE = (process.env.QWEN_BASE_URL ?? 'https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1').replace(/\/$/,'');
export const RERANK_BASE = (process.env.QWEN_RERANK_BASE_URL ?? QWEN_BASE.replace('/compatible-mode/v1','/compatible-api/v1')).replace(/\/$/,'');
const TOKEN_LIMIT = Number(process.env.AGENT_TOKEN_CAP ?? 3_000_000) || Infinity;
const ROOT = '/home/orca/work/qwen-exp';
const ALLOWED = new Set(['qwen3.7-plus', 'qwen3.8-max', 'qwen3.8-flash', 'qwen3-rerank', 'text-embedding-v4']);
export const tokenTotal = u => u?.total_tokens ?? ((u?.prompt_tokens ?? 0) + (u?.completion_tokens ?? 0));
const redactSecret = s => ['QWEN_API_KEY','LANGSMITH_API_KEY'].reduce((a,k) => process.env[k] ? a.split(process.env[k]).join('[SECRET]') : a, String(s));
const canonical = x => Array.isArray(x) ? x.map(canonical) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k,canonical(x[k])])) : x;
function usageFrom(text) {
  try { return JSON.parse(text).usage ?? {}; } catch {}
  let usage = {};
  for (const line of text.split(/\r?\n/)) if (line.startsWith('data:')) {
    try { const j=JSON.parse(line.slice(5)); if (j.usage) usage = j.usage; } catch {}
  }
  return usage;
}
function safeWrite(path,obj) {
  const tmp=path+`.${process.pid}.${Math.random().toString(16).slice(2)}.tmp`;
  writeFileSync(tmp,JSON.stringify(obj),{mode:0o600}); renameSync(tmp,path);
}
export function sumCalls(rows) {
  const total={};
  for (const r of rows) {
    const u=total[r.model] ??= {calls:0,cached_hits:0,prompt_tokens:0,completion_tokens:0,total_tokens:0,usage_missing_calls:0};
    if(r.cache_hit)u.cached_hits++;
    else {
      u.calls++;
      const v=r.usage ?? {};
      u.prompt_tokens += v.prompt_tokens ?? v.input_tokens ?? 0;
      u.completion_tokens += v.completion_tokens ?? v.output_tokens ?? 0;
      u.total_tokens += tokenTotal(v);
      if (!Object.keys(v).length) u.usage_missing_calls++;
    }
  }
  return total;
}

export function installCache({arm,outDir,phase='eval'}) {
  if (!process.env.QWEN_API_KEY) throw new Error('QWEN_API_KEY missing');
  mkdirSync(outDir,{recursive:true});
  const cacheDir = join(ROOT,'cache',arm), ledger=join(outDir,'qwen-calls.jsonl'), traceLog=join(outDir,'qwen-traces.jsonl');
  mkdirSync(cacheDir,{recursive:true,mode:0o700});
  const original=globalThis.fetch;
  // Avoid a second tracing interception when invoking shared helpers; this one
  // deliberately does not send any source, question or answer text.
  globalThis.__origFetch=original;
  let qid=null;
  const history=[], pending=new Set();
  const budgetPath=join(outDir,'agent-budget.json');
  // Share the exact budget file/lock of agent_eval.mjs across processes, so
  // the Agent chat calls and reranking relay cannot independently spend 3M.
  async function withBudget(fn){
    const lock=budgetPath+'.lock';let fd;
    const deadline=Date.now()+15_000;
    for(;;){try{fd=openSync(lock,'wx',0o600);break;}catch(e){
      if(e.code!=='EEXIST'||Date.now()>deadline)throw new Error('budget lock unavailable');
      await new Promise(r=>setTimeout(r,40));
    }}
    try{
      const b=existsSync(budgetPath)?JSON.parse(readFileSync(budgetPath,'utf8')):{spent:0,unknown_reserved:0,inflight:{}};
      const result=fn(b);safeWrite(budgetPath,b);return result;
    }finally{closeSync(fd);unlinkSync(lock);}
  }
  async function reserve(id,tokens){return withBudget(b=>{
    if(b.spent+b.unknown_reserved+Object.values(b.inflight).reduce((s,x)=>s+x,0)+tokens>=TOKEN_LIMIT)return false;
    b.inflight[id]=tokens;return true;
  });}
  async function settle(id,usage){return withBudget(b=>{
    if(Number.isFinite(usage?.total_tokens))b.spent+=usage.total_tokens;
    else b.unknown_reserved+=(b.inflight[id]??0);
    delete b.inflight[id];
  });}
  function record(r) {
    history.push(r);
    appendFileSync(ledger,JSON.stringify(r)+'\n',{mode:0o600});
  }
  function tokenSpend() {
    let rows=[];
    for(const name of ['qwen-calls.jsonl','embedding-calls.jsonl']){
      const p=join(outDir,name);
      if(existsSync(p))rows.push(...readFileSync(p,'utf8').trim().split('\n').filter(Boolean).map(l=>JSON.parse(l)));
    }
    return rows.filter(r=>!r.cache_hit).reduce((s,r)=>s+tokenTotal(r.usage),0);
  }
  function logTrace(r) {
    // Text only consists of known non-PII labels and the digest. No raw text.
    const p=traceLLM({arm,name:r.kind+':'+r.model,model:r.model,
      inputs:{request_sha256:r.digest,request_characters:r.input_chars}, outputs:{http:r.http,cache_hit:r.cache_hit,response_characters:r.response_chars},
      usage:r.usage,start:new Date(r.started),end:new Date(r.ended),
      error:r.error ?? (r.http >= 400 ? `HTTP ${r.http}` : null),
      metadata:{phase:r.phase,question_id:r.id,endpoint:r.kind,cache_hit:r.cache_hit},tags:[r.phase]})
      .then(id=>appendFileSync(traceLog,JSON.stringify({digest:r.digest,id:r.id,ok:Boolean(id),cache_hit:r.cache_hit})+'\n',{mode:0o600}))
      .catch(()=>appendFileSync(traceLog,JSON.stringify({digest:r.digest,id:r.id,ok:false})+'\n',{mode:0o600}));
    pending.add(p);p.finally(()=>pending.delete(p));
  }
  const makeResponse=v=>new Response(v.text || null,{status:v.http,headers:{'content-type':v.content_type??'application/json'}});
  globalThis.fetch=async(input,init)=>{
    const url=typeof input==='string'?input:input instanceof URL?input.href:input.url;
    if(!(url.startsWith(QWEN_BASE+'/')||url.startsWith(RERANK_BASE+'/')))return original(input,init);
    const started=Date.now(); let body;
    try { body=JSON.parse(typeof init?.body==='string'?init.body:await input.clone().text()); }
    catch { throw new Error('Qwen request body not readable'); }
    if(!ALLOWED.has(body.model))throw new Error('Non-Qwen model forbidden');
    if(body.model==='qwen3.7-plus'||body.model==='qwen3.8-max'){
      body.enable_thinking=false;body.temperature=0;
      if(body.stream)body.stream_options={...body.stream_options,include_usage:true};
    }
    const kind=url.slice(url.lastIndexOf('/')+1);
    const promptVersion=kind==='reranks'?'RERANK-v1':kind==='rerank'?'RERANK-direct-v1':'AGENT-v1';
    const serialized=JSON.stringify(canonical(body));
    const digest=createHash('sha256').update(`${body.model}\n${promptVersion}\n${serialized}`).digest('hex');
    const path=join(cacheDir,digest+'.json');
    const row={id:qid,phase,model:body.model,kind,url,digest,started,input_chars:serialized.length};
    if(existsSync(path)){
      const v=JSON.parse(readFileSync(path,'utf8'));
      if(v.http&&typeof v.text==='string'){
        const r={...row,cache_hit:true,http:v.http,usage:v.usage??{},ended:Date.now(),response_chars:v.text.length};
        record(r);logTrace(r);return makeResponse(v);
      }
    }
    // Reserve a conservative input-byte upper bound plus requested completion.
    if(tokenSpend()+Buffer.byteLength(serialized,'utf8')+(body.max_tokens??body.max_completion_tokens??0)>=TOKEN_LIMIT)throw new Error('arm token limit');
    const reservation=`rerank-${process.pid}-${digest}-${started}`;
    if(!await reserve(reservation,Buffer.byteLength(serialized,'utf8')+(body.max_tokens??body.max_completion_tokens??0)+2048))throw new Error('arm token limit');
    let res,text;
    try{
      res=await original(input,{...init,body:JSON.stringify(body)});
      text=redactSecret(await res.text());
    }catch(e){
      const r={...row,cache_hit:false,usage:{},ended:Date.now(),error:e?.name??'network error'};
      record(r);logTrace(r);
      safeWrite(join(cacheDir,`${digest}.${started}.failed.json`),{http:null,error:r.error,usage:{}});
      await settle(reservation,null);
      throw e;
    }
    const v={http:res.status,content_type:res.headers.get('content-type'),text,usage:usageFrom(text)};
    const r={...row,cache_hit:false,http:res.status,usage:v.usage,ended:Date.now(),response_chars:text.length};
    // Persist all completed responses; transient upstream errors go into
    // attempt files, not the replayable success cache.
    safeWrite(res.ok||res.status===404?path:join(cacheDir,`${digest}.${started}.failed.json`),v);
    record(r);logTrace(r);
    await settle(reservation,v.usage);
    return makeResponse(v);
  };
  return {history,setQuestion:id=>{qid=id;},async flush(){await Promise.allSettled([...pending]);}};
}
