import {contractFetch} from './contract.ts';
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { makeServer } from '../src/http.ts';
import { settings } from '../src/settings.ts';
test('API-01/02: blank store, role and case boundary',async()=>{
 const dir=mkdtempSync(join(tmpdir(),'handoff-test-'));
 const {server,db}=makeServer({...settings(),data:dir},[{method:'GET',path:'/api/cases/:caseId/files',roles:'AC',handle:()=>[]}]);
 try {
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));
  const address=server.address(); assert(address&&typeof address!=='string');
  const url='http://127.0.0.1:'+address.port+'/api';
  const call=(path:string,role?:string)=>contractFetch(url+path,{headers:role?{'X-Role':role}:{}});
  const absent=await call('/cases/case-1');assert.equal(absent.status,400);assert.equal((await absent.json()).error.code,'BAD_REQUEST');
  const invalid=await call('/cases/case-1','Z');assert.equal(invalid.status,400);assert.equal((await invalid.json()).error.code,'BAD_REQUEST');
  const forbidden=await call('/cases/case-1/files','B');assert.equal(forbidden.status,403);assert.equal((await forbidden.json()).error.code,'FORBIDDEN_ROLE');
  assert.equal((await call('/cases/case-2','A')).status,404);
  for(const role of ['A','B','C']){const r=await call('/cases/case-1',role);assert.equal(r.status,200);const v=await r.json();assert.equal(v.status,'collecting');assert.equal(v.latestVersion,null);assert.equal(v.searchableVersion,null);}
  assert.deepEqual(await (await call('/health','A')).json(),{ok:true,qwen:'failed',autorag:'failed'});
  assert.equal(db.all("SELECT name FROM sqlite_master WHERE type='table'").length,14);
 }finally{await new Promise<void>(r=>server.close(()=>r()));rmSync(dir,{recursive:true,force:true});}
});
