import {contractFetch} from './contract.ts';
import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,existsSync,readFileSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {makeServer} from '../src/http.ts';import {settings} from '../src/settings.ts';import {FileService} from '../src/files.ts';import {Librarian,type Scope,type CorpusDocument} from '../src/autorag.ts';
test('API-03/04/05/26 async collection, rejection and retry preserve same file row',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-files-'));const cfg={...settings({}),data,qwenKey:'unit-test-no-provider'};
 let svc!:FileService;let failBuild=true;let finishCount=0;
 class StubLib extends Librarian {
  override async scope(_label:string,docs:CorpusDocument[]):Promise<Scope>{
   assert(docs.every(d=>!d.text.includes('person@example.com')&&d.text.includes('[이메일]')));
   if(failBuild)throw Error('simulated index failure');
   return {root:join(data,'stub-index'),documents:docs,files:{}};
  }
 }
 const {server}=makeServer(cfg,db=>{svc=new FileService(db,cfg,new StubLib(cfg),async()=>{},async()=>{finishCount++;});return svc.routes();});
 try{
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));const address=server.address();assert(address&&typeof address!=='string');
  const base='http://127.0.0.1:'+address.port+'/api/cases/case-1';
  const call=(path:string,method='GET',role='A',body?:BodyInit)=>contractFetch(base+path,{method,headers:{'X-Role':role},body});
  const f=new FormData();f.append('files[]',new Blob(['Subject: Test\nFrom: person@example.com\n\nmasked business data']),'test.eml');f.append('files[]',new Blob(['x']),'picture.png');
  assert.equal((await call('/files','POST','B',f)).status,403);
  const upload=await call('/files','POST','A',f);assert.equal(upload.status,200);
  const u=await upload.json();assert.equal(u.accepted.length,1);assert.equal(u.rejected[0].reason,'unsupported_type');
  const id=u.accepted[0].id;
  assert.equal((await call('/files','GET','B')).status,403);
  const close=await call('/collect/close','POST');assert.equal(close.status,200);assert.equal((await close.json()).status,'processing');
  await svc.running;
  assert.equal(svc.list()[0].status,'failed');assert(existsSync(svc.raw(id)));assert(readFileSync(svc.masked(id),'utf8').includes('[이메일]'));
  assert.equal((await call('/collect/close','POST')).status,409);assert.equal((await call('/files','POST','A',f)).status,409);
  failBuild=false;
  const retry=await call('/files/'+id+'/retry','POST');assert.equal(retry.status,200);assert.equal((await retry.json()).id,id);
  await svc.running;
  assert.equal(svc.list()[0].status,'done');assert.equal(svc.list()[0].stage,'extracted');assert(!existsSync(svc.raw(id)));assert.equal(finishCount,1);
  assert.equal((await call('/files/'+id+'/retry','POST')).status,409);
  assert.equal((await call('/files/missing/retry','POST')).status,404);
 }finally{await svc?.running;await new Promise<void>(r=>server.close(()=>r()));rmSync(data,{recursive:true,force:true});}
});
