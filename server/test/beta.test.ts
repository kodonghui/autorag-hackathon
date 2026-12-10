import {contractFetch} from './contract.ts';
import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {makeApplication} from '../src/app.ts';import {settings,type Settings} from '../src/settings.ts';
import {CASE,Store} from '../src/db.ts';import {blank,markdown,type DraftItem} from '../src/drafts.ts';
import {commitVersion,approvedDocuments} from '../src/versions.ts';import {rowsFor} from '../src/knowledge.ts';
import {AIRuntime,type TraceContext} from '../src/ai.ts';import {type QwenRequest,type ModelReply} from '../src/qwen.ts';
import {type Scope,type AgentReply,type SearchHit} from '../src/autorag.ts';
import {ModelError} from '../src/errors.ts';
class BetaAI extends AIRuntime{
 seen:number[]=[];failAgent=false;failModel=false;classifyHook?:()=>void;
 constructor(c:Settings,d:Store){super(c,d);}
 override async model<T>(meta:TraceContext,req:QwenRequest<T>):Promise<ModelReply<T>>{
  if(this.failModel)throw new ModelError('timeout','fixture');
  const input=JSON.parse(req.input);
  assert(!JSON.stringify(input).includes('private@example.com'));
  let answer:unknown;
  if(req.task==='classify_scope'){
   this.classifyHook?.();this.classifyHook=undefined;
   answer={scope:input.question.includes('외부 질문')?'out_of_scope':'in_scope'};
  }else if(req.task==='compose_answer'){
   answer={text:input.knowledge[0]?.key==='extra_next_inspection'?'다음 정기 점검은 2027년 1월 15일이며 담당자는 C입니다.':input.knowledge[0]?.value??null,evidenceIds:input.evidence.map((e:any)=>e.id)};
  }else throw Error('unexpected model task');
  return {value:req.validate(answer),called:true,ms:1};
 }
 override async search(meta:TraceContext,scope:Scope,q:string):Promise<AgentReply>{
  this.seen.push(meta.version!);
  if(this.failAgent)throw new ModelError('timeout','fixture');
  const key=q.includes('유지보수')?'extra_maintenance_contract':q.includes('점검')?'extra_next_inspection':'quantity';
  const doc=scope.documents.find(d=>d.itemKey===key);
  let hits:SearchHit[]=doc?[{id:doc.id,file:doc.file,itemKey:key,snippet:doc.text}]:[];
  if(key==='extra_maintenance_contract'&&!doc){
   // H7 regression: simulate a stale index returning the unknown row and
   // unrelated evidence. Neither must turn a missing fact into an answer.
   const bad=rowsFor(this.db,meta.version!,key)[0];
   if(bad)hits.push({id:bad.id,file:'A 작성',itemKey:key,snippet:'유지보수 계약 체결 여부: 모름'});
   const unrelated=scope.documents.find(d=>d.itemKey==='quantity');
   if(unrelated)hits.push({id:unrelated.id,file:unrelated.file,itemKey:'quantity',snippet:unrelated.text});
  }
  return {hits,answer:doc?doc.text:'근거 없음',ms:12,query:q,sessionId:'fixture',diagnosticCodes:[],toolCalls:2};
 }
}
test('API-16 all answer states, H7 unknown, pinned ready version when v2 building/failed and A/C source kinds',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-beta-'));const cfg={...settings({}),data,qwenKey:'unit-test-no-provider'};
 const app=makeApplication(cfg,(c,d)=>new BetaAI(c,d));
 const ai=app.ai as BetaAI,db=app.db;
 app.versions.scope=async v=>({root:data,documents:approvedDocuments(db,v),files:{}});
 const item=(key:string,value:string,kind:'A'|'C'|'file',state:'filled'|'unknown'='filled'):DraftItem=>({...blank(key),value,source:{kind,...(kind==='file'?{file:'approved.xlsx'}:{})},state});
 const v1=[item('quantity','6','file'),item('extra_next_inspection','2027-01-15 담당 C','A'),item('extra_maintenance_contract','모름','A','unknown')];
 const rows=(items:DraftItem[])=>items.map(i=>({key:i.key,label:i.label,value:i.value,source_kind:i.source!.kind,source_file:i.source!.file,author_role:i.source!.kind==='file'?'system':i.source!.kind}));
 try{
  await new Promise<void>(r=>app.server.listen(0,'127.0.0.1',r));const addr=app.server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1/ask';
  const call=(question:string,role='B')=>contractFetch(base,{method:'POST',headers:{'X-Role':role,'Content-Type':'application/json'},body:JSON.stringify({question})});
  assert.equal((await call('수량')).status,403);
  db.tx(()=>commitVersion(db,'review','approval',v1,rows(v1),markdown(v1)));
  assert.equal((await call('수량','A')).status,403);
  assert.equal((await call(' ')).status,400);
  let ans=await (await call('수량')).json();assert.equal(ans.reason,'index_building');assert.equal(ans.trace.autorag.called,false);
  db.run("UPDATE rag_indexes SET status='failed' WHERE version=1");
  ans=await (await call('수량')).json();assert.equal(ans.reason,'index_failed');
  db.run("UPDATE rag_indexes SET status='ready' WHERE version=1");
  const normal=await call('수량 private@example.com');ans=await normal.json();
  assert.equal(ans.status,'ok');assert.equal(ans.text,'6');assert.equal(ans.version,1);
  assert.equal(ans.trace.requestTraceId,normal.headers.get('x-trace-id'));assert.equal(ans.trace.autorag.toolCalls,2);
  assert(!db.get('SELECT trace_json FROM answers WHERE id=?',ans.id)!.trace_json.includes('private@example.com'));
  ans=await (await call('다음 정기 점검 날짜와 담당')).json();assert.equal(ans.status,'ok');assert.equal(ans.evidence[0].sourceKind,'A');
  ans=await (await call('유지보수 계약 체결 여부')).json();assert.equal(ans.status,'unknown');assert.deepEqual(ans.evidence,[]);assert.equal(ans.trace.autorag.called,true);
  ans=await (await call('외부 질문')).json();assert.equal(ans.status,'out_of_scope');assert.equal(ans.trace.autorag.called,false);
  ai.failAgent=true;ans=await (await call('수량')).json();assert.equal(ans.status,'failed');assert.equal(ans.reason,'timeout');assert.equal(ans.trace.autorag.called,true);ai.failAgent=false;
  ai.failModel=true;ans=await (await call('수량')).json();assert.equal(ans.status,'failed');assert.equal(ans.reason,'timeout');assert.equal(ans.trace.autorag.called,false);ai.failModel=false;
  const v2=[...v1.filter(i=>i.key!=='extra_maintenance_contract'),item('extra_maintenance_contract','계약 체결됨','C')];
  db.tx(()=>commitVersion(db,'inquiry','inquiry',v2,rows(v2),markdown(v2)));
  ans=await (await call('유지보수 계약 체결 여부')).json();assert.equal(ans.status,'unknown');assert.equal(ans.version,1);assert.equal(ans.latestVersion,2);
  db.run("UPDATE rag_indexes SET status='failed' WHERE version=2");
  ans=await (await call('수량')).json();assert.equal(ans.status,'ok');assert.equal(ans.version,1);assert.equal(ans.latestVersion,2);
  // v2 becomes ready during classification; this request remains pinned to v1.
  ai.classifyHook=()=>db.run("UPDATE rag_indexes SET status='ready' WHERE version=2");
  ans=await (await call('유지보수 계약 체결 여부')).json();assert.equal(ans.status,'unknown');assert.equal(ans.version,1);
  ans=await (await call('유지보수 계약 체결 여부')).json();assert.equal(ans.status,'ok');assert.equal(ans.version,2);assert.equal(ans.evidence[0].sourceKind,'C');
  assert.equal(ai.seen.at(-1),2);
 }finally{await new Promise<void>(r=>app.server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
