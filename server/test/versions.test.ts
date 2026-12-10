import {contractFetch} from './contract.ts';
import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {makeApplication} from '../src/app.ts';import {settings} from '../src/settings.ts';
import {CASE,now} from '../src/db.ts';import {LABELS,REQUIRED} from '../src/knowledge.ts';
import {blank,saveDraft,type DraftItem} from '../src/drafts.ts';import {approvedDocuments} from '../src/versions.ts';
test('API-11–15/27: snapshot lock, reject, idempotent approval, ready retry and B visibility',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-versions-'));const app=makeApplication({...settings({}),data});
 const {db,server}=app;
 let failBuild=true,release!:()=>void;
 let gate=new Promise<void>(r=>release=r);
 app.ai.librarian.scope=async(_label,docs)=>{
  await gate;
  if(failBuild)throw Error('simulated build failure');
  return {root:join(data,'approved'),documents:docs,files:{}};
 };
 try{
  db.run("UPDATE cases SET status='draft',collection_closed=1 WHERE id=?",CASE);
  const items:DraftItem[]=REQUIRED.map(k=>({...blank(k),value:k==='quantity'?'6':'value',source:{kind:'A'},state:'filled'}));
  items.push({...blank('extra_next_inspection'),value:'2027-01-15 담당 C',source:{kind:'A'},state:'filled'});
  items.push({...blank('extra_maintenance_contract'),value:'모름',source:{kind:'A'},state:'unknown'});
  saveDraft(db,items.map(i=>i.key==='open_issues'?blank(i.key):i));
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));const addr=server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1';
  const call=(p:string,role='A',method='GET',body?:unknown)=>contractFetch(base+p,{method,headers:{'X-Role':role,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  for(const p of ['/versions/latest','/versions','/knowledge?version=1'])assert.equal((await call(p,'B')).status,403);
  const missing=await call('/submit','A','POST');assert.equal(missing.status,422);assert.deepEqual((await missing.json()).items,['open_issues']);
  saveDraft(db,items);
  const s1=await call('/submit','A','POST');assert.equal(s1.status,200);const r1=(await s1.json()).reviewId;
  assert.equal((await call('/draft/items/quantity','A','PATCH',{value:'7'})).status,409);
  assert.equal((await call('/submit','A','POST')).status,409);
  assert.equal((await call('/reject','C','POST',{reviewId:r1,reason:' '})).status,400);
  const rejected=await call('/reject','C','POST',{reviewId:r1,reason:'검토 필요'});assert.equal(rejected.status,200);assert.equal((await rejected.json()).rejectReason,'검토 필요');
  const s2=await call('/submit','A','POST');const r2=(await s2.json()).reviewId;assert.notEqual(r1,r2);
  assert.equal((await call('/approve','C','POST',{reviewId:r1})).status,409);
  assert.equal((await call('/approve','A','POST',{reviewId:r2})).status,403);
  const approved=await call('/approve','C','POST',{reviewId:r2});assert.equal(approved.status,200);const first=await approved.json();
  assert.equal(first.version,1);assert.equal(first.indexStatus,'building');assert.equal(first.packageStatus,'building');
  assert.equal(db.case().latestVersion,1);assert.equal(db.case().searchableVersion,null);
  const repeated=await call('/approve','C','POST',{reviewId:r2});assert.equal((await repeated.json()).version,1);
  assert.equal(db.all('SELECT * FROM versions').length,1);
  assert.equal((await call('/versions/latest','B')).status,200);
  const versions=await (await call('/versions','B')).json();assert.equal(versions[0].items.length,10);
  // Regression for pre-projection snapshots: the saved row remains intact,
  // but both public read APIs discard draft-only candidate data.
  const legacy=JSON.parse(db.get('SELECT items_json FROM versions WHERE case_id=? AND version=1',CASE)!.items_json);
  legacy[0].fileValue='draft only';legacy[0].candidates=[{id:'draft-only'}];
  db.run('UPDATE versions SET items_json=? WHERE case_id=? AND version=1',JSON.stringify(legacy),CASE);
  for(const p of ['/versions/latest','/versions']){
   const response=await (await call(p,'B')).json();const result=Array.isArray(response)?response[0]:response;
   assert(result.items.every((i:any)=>!('candidates' in i)&&!('fileValue' in i)));
  }
  assert(db.get('SELECT items_json FROM versions WHERE case_id=? AND version=1',CASE)!.items_json.includes('draft-only'));
  const docs=approvedDocuments(db,1);assert(docs.some(d=>d.itemKey==='extra_next_inspection'));assert(!docs.some(d=>d.itemKey==='extra_maintenance_contract'));
  release();await app.versions.indexJobs.get(1);
  assert.equal((await (await call('/versions/latest','B')).json()).indexStatus,'failed');
  assert.equal((await call('/versions/1/index/retry','B','POST')).status,403);
  failBuild=false;gate=new Promise<void>(r=>release=r);
  const retry=await call('/versions/1/index/retry','C','POST');assert.equal(retry.status,200);assert.equal((await retry.json()).indexStatus,'building');
  assert.equal((await call('/versions/1/index/retry','C','POST')).status,409);
  release();await app.versions.indexJobs.get(1);
  assert.equal(db.case().searchableVersion,1);
  assert.equal((await (await call('/versions/latest','B')).json()).indexStatus,'ready');
  assert.equal(db.all("SELECT * FROM audit_logs WHERE action='approve'").length,1);
 }finally{release();await Promise.allSettled(app.versions.indexJobs.values());await Promise.allSettled(app.packages.jobs.values());await new Promise<void>(r=>server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
