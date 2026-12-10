import {contractFetch} from './contract.ts';
import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';import {setTimeout as delay} from 'node:timers/promises';
import {makeApplication} from '../src/app.ts';import {settings,type Settings} from '../src/settings.ts';
import {CASE,Store,now} from '../src/db.ts';import {blank,markdown,type DraftItem} from '../src/drafts.ts';
import {commitVersion} from '../src/versions.ts';import {rowsFor} from '../src/knowledge.ts';
import {AIRuntime,type TraceContext} from '../src/ai.ts';import {type ModelReply,type QwenRequest} from '../src/qwen.ts';import {ModelError} from '../src/errors.ts';
class InquiryAI extends AIRuntime {
 calls=0;fail=false;
 constructor(c:Settings,d:Store){super(c,d);}
 override async model<T>(_meta:TraceContext,req:QwenRequest<T>):Promise<ModelReply<T>>{
  assert.equal(req.task,'compose_inquiry');this.calls++;await delay(25);
  if(this.fail)throw new ModelError('timeout','fixture');
  return {value:req.validate({draft:'업무 사실을 확인해 주세요.'}),called:true,ms:25};
 }
}
test('API-17/18/19/21/22: unknown only, no inquiry on failure, concurrent idempotence and v2/v3 notifications',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-inquiries-'));const cfg={...settings({}),data,qwenKey:'unit-test-no-provider'};
 const app=makeApplication(cfg,(c,d)=>new InquiryAI(c,d)),ai=app.ai as InquiryAI,db=app.db;
 app.ai.librarian.scope=async(_label,docs)=>({root:data,documents:docs,files:{}});
 const items:DraftItem[]=[{...blank('quantity'),value:'6',source:{kind:'A'},state:'filled'},{...blank('extra_maintenance_contract'),value:'모름',source:{kind:'A'},state:'unknown'}];
 const rows=items.map(i=>({key:i.key,label:i.label,value:i.value,source_kind:'A',author_role:'A'}));
 const addAnswer=(id:string,status:string,question:string)=>{
  db.run('INSERT INTO answers(id,case_id,version,latest_version,question,status,reason,text,created_at) VALUES(?,?,1,1,?,?,?,?,?)',id,CASE,question,status,status==='failed'?'timeout':null,status==='unknown'?'모름':null,now());
 };
 try{
  await new Promise<void>(r=>app.server.listen(0,'127.0.0.1',r));const addr=app.server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1';
  const call=(p:string,role='B',method='GET',body?:unknown)=>contractFetch(base+p,{method,headers:{'X-Role':role,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  assert.equal((await call('/inquiries','B')).status,403);assert.equal((await call('/notifications','B')).status,403);
  db.tx(()=>commitVersion(db,'review','approval',items,rows,markdown(items)));
  db.run("UPDATE rag_indexes SET status='ready' WHERE version=1");
  addAnswer('a1','unknown','유지보수 계약 체결 여부');addAnswer('a2','unknown','새 질문');addAnswer('a3','failed','실패 질문');addAnswer('a4','ok','근거 있는 질문');
  assert.equal((await call('/inquiries','B','POST',{answerId:'a3'})).status,400);
  assert.equal((await call('/inquiries','B','POST',{answerId:'a4'})).status,400);
  assert.equal((await call('/inquiries','B','POST',{answerId:'missing'})).status,404);
  ai.fail=true;
  const failed=await call('/inquiries','B','POST',{answerId:'a1'});assert.equal(failed.status,200);const failure=await failed.json();assert.equal(failure.status,'failed');assert.equal(failure.reason,'timeout');assert.equal(failure.trace.requestTraceId,failed.headers.get('x-trace-id'));assert.equal(db.all('SELECT * FROM inquiries').length,0);
  ai.fail=false;const before=ai.calls;
  const pair=await Promise.all([call('/inquiries','B','POST',{answerId:'a1'}),call('/inquiries','B','POST',{answerId:'a1'})]);
  const [one,two]=await Promise.all(pair.map(r=>r.json()));
  assert.equal(one.id,two.id);assert.equal(ai.calls-before,1);assert.equal(one.status,'open');
  const another=await (await call('/inquiries','B','POST',{answerId:'a2'})).json();
  assert.equal((await call('/inquiries?status=open','C')).status,200);assert.equal((await call('/inquiries?status=no','C')).status,400);
  const answerPath='/inquiries/'+one.id+'/answer';
  assert.equal((await call(answerPath,'B','POST',{answer:'체결됨'})).status,403);
  assert.equal((await call(answerPath,'C','POST',{answer:'',itemKey:'extra_maintenance_contract'})).status,400);
  assert.equal((await call(answerPath,'C','POST',{answer:'체결됨',itemKey:'extra_maintenance_contract'})).status,400);
  assert.equal((await call(answerPath,'C','POST',{answer:'체결됨',itemKey:'missing',reason:'확인'})).status,404);
  const reply={answer:'체결됨',itemKey:'extra_maintenance_contract',reason:'계약 확인'};
  const results=await Promise.all([call(answerPath,'C','POST',reply),call(answerPath,'C','POST',reply)]);
  const done=await Promise.all(results.map(r=>r.json()));
  assert.equal(done[0].version.version,2);assert.equal(done[1].version.version,2);assert.equal(done[0].inquiry.status,'answered');
  assert.equal(rowsFor(db,1,'extra_maintenance_contract')[0].value,'모름');
  const changed=rowsFor(db,2,'extra_maintenance_contract')[0];assert.equal(changed.value,'체결됨');assert.equal(changed.source_kind,'C');assert.equal(changed.previous_value,'모름');assert.equal(changed.reason,'계약 확인');
  const notifications=await (await call('/notifications')).json();assert.equal(notifications.length,1);assert.equal(notifications[0].version,2);
  const newReply=await (await call('/inquiries/'+another.id+'/answer','C','POST',{answer:'새로운 사실'})).json();assert.equal(newReply.version.version,3);
  assert(rowsFor(db,3).some(r=>r.key.startsWith('extra_')&&r.label==='새 질문'&&r.source_kind==='C'));
  assert.equal((await call('/notifications/'+notifications[0].id+'/read','B','POST')).status,200);
  assert.equal((await call('/notifications/'+notifications[0].id+'/read','B','POST')).status,200);
  assert.equal((await call('/notifications/missing/read','B','POST')).status,404);
  const after=await (await call('/notifications')).json();assert.equal(after.length,2);assert.equal(after.find((n:any)=>n.version===3).read,false);assert.equal(after.find((n:any)=>n.version===2).read,true);
  assert.equal(db.all("SELECT * FROM audit_logs WHERE action='answer_inquiry'").length,2);
  const replay=await (await call('/inquiries','B','POST',{answerId:'a1'})).json();assert.equal(replay.id,one.id);assert.equal(replay.status,'answered');
 }finally{await Promise.allSettled(app.versions.indexJobs.values());await Promise.allSettled(app.packages.jobs.values());await new Promise<void>(r=>app.server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
