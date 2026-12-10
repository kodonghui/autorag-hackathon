import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {makeApplication} from '../src/app.ts';import {settings} from '../src/settings.ts';
import {CASE,now} from '../src/db.ts';import {blank,saveDraft,markdown,type DraftItem} from '../src/drafts.ts';
import {commitVersion} from '../src/versions.ts';import {contractFetch} from './contract.ts';import {makeServer} from '../src/http.ts';
test('before-start missing key returns documented 503, while non-AI HTTP remains available',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-errors-'));const app=makeApplication({...settings({}),data});const {server,db}=app;
 try{
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));const addr=server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1';
  const call=(p:string,role='A',method='GET',body?:unknown)=>contractFetch(base+p,{method,headers:{'X-Role':role,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  assert.equal((await call('/collect/close','A','POST')).status,400);
  assert.equal((await call('/files','A','POST',{})).status,400);
  const form=new FormData();form.append('files[]',new Blob(['Subject: fixture\n\ntext']),'fixture.eml');
  const uploaded=await contractFetch(base+'/files',{method:'POST',headers:{'X-Role':'A'},body:form});assert.equal(uploaded.status,200);
  const file=(await uploaded.json()).accepted[0];
  const close=await call('/collect/close','A','POST');assert.equal(close.status,503);assert.equal((await close.json()).error.code,'AI_UNAVAILABLE');
  assert.equal(db.case().collectionClosed,false);
  db.run("UPDATE cases SET collection_closed=1,status='processing' WHERE id=?",CASE);
  db.run("UPDATE files SET status='failed',error='fixture' WHERE id=?",file.id);
  assert.equal((await call('/files/'+file.id+'/retry','A','POST')).status,503);
  db.run("UPDATE cases SET status='draft' WHERE id=?",CASE);
  db.run("UPDATE files SET status='done',stage='extracted' WHERE id=?",file.id);
  const items:DraftItem[]=[{...blank('quantity'),value:'6',state:'filled',source:{kind:'A'}}];
  saveDraft(db,items,'failed','error');
  assert.equal((await call('/draft','A','POST')).status,503);
  db.tx(()=>commitVersion(db,'fixture','approval',items,[{key:'quantity',label:'장비 수량',value:'6',source_kind:'A',author_role:'A'}],markdown(items)));
  db.run("UPDATE rag_indexes SET status='ready' WHERE version=1");
  const ask=await call('/ask','B','POST',{question:'수량'});assert.equal(ask.status,503);assert.equal(db.all('SELECT * FROM answers').length,0);
  db.run("INSERT INTO answers(id,case_id,version,latest_version,question,status,text,created_at) VALUES(?,?,1,1,'업무 질문','unknown','모름',?)",'a1',CASE,now());
  const inquiry=await call('/inquiries','B','POST',{answerId:'a1'});assert.equal(inquiry.status,503);assert.equal(db.all('SELECT * FROM inquiries').length,0);
  assert.equal((await call('/versions/latest','B')).status,200);
 }finally{await new Promise<void>(r=>server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
test('unexpected handler failure uses default error schema and trace ID',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-default-error-'));const {server}=makeServer({...settings({}),data},[{method:'GET',path:'/api/cases/:caseId/files',roles:'AC',handle:()=>{throw Error('fixture')}}]);
 try{
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));const addr=server.address();assert(addr&&typeof addr!=='string');
  const r=await contractFetch('http://127.0.0.1:'+addr.port+'/api/cases/case-1/files',{headers:{'X-Role':'A'}});
  assert.equal(r.status,500);assert.equal((await r.json()).error.code,'INTERNAL_ERROR');assert(r.headers.get('x-trace-id'));
 }finally{await new Promise<void>(r=>server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
