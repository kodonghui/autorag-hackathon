import {contractFetch} from './contract.ts';
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Store,CASE,now} from '../src/db.ts';
import {type Settings,settings} from '../src/settings.ts';
import {type TraceContext,AIRuntime} from '../src/ai.ts';
import {type QwenRequest, type ModelReply} from '../src/qwen.ts';
import {type Scope, type AgentReply} from '../src/autorag.ts';
import {makeApplication} from '../src/app.ts';
import {draftDTO} from '../src/drafts.ts';
import {LABELS,REQUIRED} from '../src/knowledge.ts';
import {setTimeout as delay} from 'node:timers/promises';
import {ModelError} from '../src/errors.ts';

class TestAI extends AIRuntime {
 nodes:string[]=[]; concurrent=0; max=0; failSearch:'timeout'|'error'|false=false;
 constructor(cfg:Settings,db:Store){super(cfg,db);}
 override async node<T>(meta:TraceContext,fn:()=>T|Promise<T>){this.nodes.push(meta.node);return fn();}
 override async model<T>(_meta:TraceContext,req:QwenRequest<T>):Promise<ModelReply<T>>{
  const v=JSON.parse(req.input);
  let response:unknown;
  if(req.task==='draft')response={items:v,markdown:'# handoff'};
  else if(req.task==='alpha-questions')response={value:v.key==='po_number'?'PJ-018-PO':null,evidenceId:v.key==='po_number'?v.evidence[0]?.id??null:null,question:v.label+'은 무엇입니까?'};
  else throw Error('unexpected task');
  return {value:req.validate(response),called:true,ms:1};
 }
 override async search(_meta:TraceContext,_scope:Scope,question:string):Promise<AgentReply>{
  this.concurrent++;this.max=Math.max(this.max,this.concurrent);
  try{
   await delay(25);
   if(this.failSearch)throw new ModelError(this.failSearch,'test');
   const isPO=question.includes('발주 번호');
   return {hits:isPO?[{id:'fixture',file:'발주서.xlsx',snippet:'발주 번호: PJ-018-PO',locator:'sheet1'}]:[],answer:isPO?'PJ-018-PO':'근거 없음',ms:25,query:question,sessionId:'test',diagnosticCodes:[],toolCalls:1};
  }finally{this.concurrent--;}
 }
}
test('alpha six real graph nodes and API-07/08/09/10 preserve A values',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-alpha-'));const cfg={...settings({}),data,qwenKey:'unit-test-no-provider'};
 const app=makeApplication(cfg,(c,d)=>new TestAI(c,d));
 const ai=app.ai as TestAI;
 app.files.workScope=async()=>({root:data,documents:[],files:{}});
 const db=app.db;
 try{
  db.run("UPDATE cases SET status='draft',collection_closed=1 WHERE id=?",CASE);
  for(const k of REQUIRED.filter(k=>!['po_number','open_issues'].includes(k))){
   db.run("INSERT INTO knowledge_items(id,case_id,key,label,value,source_kind,source_file,author_role,is_latest,created_at) VALUES(?,?,?,?,?,'file','test.xlsx','system',1,?)",'test:'+k,CASE,k,LABELS[k],k==='quantity'?'6':'test',now());
  }
  const generating=app.alpha.generate('trace-1');
  assert.equal(draftDTO(db).botStatus,'running');
  await generating;
  let d=draftDTO(db);
  assert.equal(d.botStatus,'ok');
  assert.equal(d.items.find(i=>i.key==='po_number')?.value,'PJ-018-PO');
  assert(d.questions.some(q=>q.itemKey==='po_number'&&q.state==='resolved'));
  assert(d.questions.some(q=>q.itemKey==='extra_next_inspection'&&q.state==='open'));
  assert(d.questions.some(q=>q.itemKey==='extra_maintenance_contract'&&q.state==='open'));
  assert.deepEqual(d.missingItems,['open_issues']);
  assert.equal(ai.max,3);
  await new Promise<void>(r=>app.server.listen(0,'127.0.0.1',r));const addr=app.server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1';
  const call=(path:string,method='GET',body?:unknown,role='A')=>contractFetch(base+path,{method,headers:{'X-Role':role,...(body?{'content-type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  const question=d.questions.find(q=>q.itemKey==='open_issues')!;
  assert.equal((await call('/questions/'+question.id+'/answer','POST',{answer:''})).status,400);
  const reply=await call('/questions/'+question.id+'/answer','POST',{answer:'없음'});
  assert.equal(reply.status,200);d=await reply.json();assert.equal(d.canSubmit,true);
  const before=db.all('SELECT * FROM audit_logs').length;
  assert.equal((await call('/questions/'+question.id+'/answer','POST',{answer:'없음'})).status,200);
  assert.equal(db.all('SELECT * FROM audit_logs').length,before);
  assert.equal((await call('/draft/items/quantity','PATCH',{candidateId:'invalid'})).status,404);
  assert.equal((await call('/draft/items/quantity','PATCH',{value:'7'})).status,200);
  assert.equal(draftDTO(db).items.find(i=>i.key==='quantity')?.value,'7');
  ai.failSearch='error';
  db.run("DELETE FROM questions WHERE case_id=? AND item_key='extra_maintenance_contract'",CASE);
  app.alpha.successfulSearches.delete('extra_maintenance_contract');
  let again=await call('/draft','POST');
  assert.equal(again.status,200);assert.equal((await again.json()).botStatus,'running');
  await app.alpha.running;
  assert.equal(draftDTO(db).botStatus,'failed');
  assert.equal(draftDTO(db).items.find(i=>i.key==='quantity')?.value,'7');
  ai.failSearch=false;
  again=await call('/draft','POST');assert.equal(again.status,200);
  await app.alpha.running;
  assert.equal(draftDTO(db).botStatus,'ok');
  assert.equal(draftDTO(db).items.find(i=>i.key==='quantity')?.value,'7');
  ai.failSearch='timeout';
  db.run("DELETE FROM questions WHERE case_id=? AND item_key='extra_maintenance_contract'",CASE);
  app.alpha.successfulSearches.delete('extra_maintenance_contract');
  const timed=await call('/draft','POST');assert.equal(timed.status,200);await app.alpha.running;
  assert.equal(draftDTO(db).botStatus,'ok');
  assert(draftDTO(db).questions.some(q=>q.itemKey==='extra_maintenance_contract'&&q.state==='open'));
  assert.deepEqual(new Set(ai.nodes),new Set(['read_knowledge','compare_candidates','write_draft','search_materials','make_question','apply_reply']));
  db.run("UPDATE drafts SET status='pending' WHERE case_id=?",CASE);
  assert.equal((await call('/draft/items/quantity','PATCH',{value:'8'})).status,409);
  assert.equal((await call('/draft','POST')).status,409);
  assert.equal((await call('/questions/'+question.id+'/answer','POST',{answer:'없음'})).status,409);
  assert.equal((await call('/draft','GET',undefined,'B')).status,403);
 }finally{await app.alpha.running;await new Promise<void>(r=>app.server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
