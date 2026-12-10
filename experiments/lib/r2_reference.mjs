// R2 retrieval-only reference: rerank all 50 original Arm A candidate
// chunks, keep the first 5 chunks, then deduplicate their document paths (as
// in the Arm A Lite top-5 baseline). No Agent or answer generation here.
import { readFileSync, existsSync, appendFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { installCache, RERANK_BASE, sumCalls } from './r12_cached_fetch.mjs';

const root='/home/orca/work/qwen-exp';
const outDir=join(root,'results','R2');
const golden='/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl';
const candidates=join(root,'results','A','dev.cands50.jsonl');
const [sample,outName='reference.s30.jsonl']=process.argv.slice(2);
if(!sample)throw new Error('usage: r2_reference.mjs <sample file|all> [output basename]');
const rowsOf=p=>readFileSync(p,'utf8').trim().split('\n').filter(Boolean).map(JSON.parse);
const qs=rowsOf(golden),qMap=new Map(qs.map(q=>[q.id,q]));
const cs=rowsOf(candidates),cMap=new Map(cs.map(c=>[c.id,c]));
const ids=sample==='all'?qs.map(q=>q.id):readFileSync(sample,'utf8').trim().split(/\s+/);
const out=join(outDir,outName);
if(ids.some(id=>!qMap.has(id)||!cMap.has(id))||new Set(ids).size!==ids.length)throw new Error('invalid reference sample');
const cache=installCache({arm:'R2',outDir,phase:'retrieval-only'});
const existing=existsSync(out)?rowsOf(out):[];
const have=new Set(existing.map(r=>r.id));
const started=Date.now();
let completed=existing.length;
// Sequential to avoid adding unbounded simultaneous upstream asks while the
// other experiment arms share the same credits and CPU. Cache handles repeats.
for(const id of ids){
  if(have.has(id))continue;
  const q=qMap.get(id),c=cMap.get(id),begin=Date.now();
  if(c.cands.length!==50||c.cands.some(x=>typeof x.chunk_text!=='string'))throw new Error('invalid 50-candidate row');
  const gold=[...new Set(q.evidence.map(e=>e.file))];
  if(gold.length!==c.gold.length||gold.some(g=>!c.gold.includes(g)))throw new Error('candidate/golden mismatch');
  const before=cache.history.length;
  cache.setQuestion(id);
  let docs=[],selected=[],error=null;
  try{
    const response=await fetch(RERANK_BASE+'/reranks',{method:'POST',
      headers:{'content-type':'application/json',authorization:`Bearer ${process.env.QWEN_API_KEY}`},
      body:JSON.stringify({model:'qwen3-rerank',query:q.question,documents:c.cands.map(x=>x.chunk_text)}),
      signal:AbortSignal.timeout(120000)});
    if(!response.ok)throw new Error('HTTP '+response.status);
    const b=await response.json();
    if(!Array.isArray(b.results)||b.results.length<5)throw new Error('rerank response has fewer than five candidates');
    const used=new Set();
    for(const r of b.results)if(!Number.isInteger(r.index)||r.index<0||r.index>=50||used.has(r.index)||!Number.isFinite(r.relevance_score))throw new Error('invalid rerank result');else used.add(r.index);
    selected=[...b.results].sort((a,b)=>b.relevance_score-a.relevance_score).slice(0,5).map(r=>({candidate_rank:r.index+1,doc:c.cands[r.index].doc,score:r.relevance_score}));
    docs=[...new Set(selected.map(s=>s.doc))];
  }catch(e){error=e?.message==='arm token limit'?'TOKEN_BUDGET_LIMIT':e?.message?.startsWith('HTTP ')?e.message:e?.name??'error';}
  const row={id,type:q.type,gold,docs,hit:gold.filter(g=>docs.includes(g)).length,need:gold.length,ms:Date.now()-begin,
    err:error,answer:null,usage:sumCalls(cache.history.slice(before)),selected};
  if(error==='TOKEN_BUDGET_LIMIT'){
    console.log(`R2 reference: budget guard after ${completed}/${ids.length}`);break;
  }
  appendFileSync(out,JSON.stringify(row)+'\n',{mode:0o600});
  completed++;
  console.log(`R2 reference: ${completed}/${ids.length} ${id} ms=${row.ms} error=${Boolean(error)}`);
}
await cache.flush();
writeFileSync(join(outDir,outName+'.timing.json'),JSON.stringify({start:new Date(started).toISOString(),end:new Date().toISOString(),wall_ms:Date.now()-started,requested:ids.length,completed,usage:sumCalls(cache.history)},null,2));
if(completed!==ids.length)process.exitCode=1;
