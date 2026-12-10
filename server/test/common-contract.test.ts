import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {makeApplication} from '../src/app.ts';import {settings} from '../src/settings.ts';
import {contract,contractFetch} from './contract.ts';
test('all 27 operations enforce documented common role and foreign-case errors',async()=>{
 const dir=mkdtempSync(join(tmpdir(),'handoff-common-contract-'));const app=makeApplication({...settings({}),data:dir});
 let checked400=0,checked403=0,checked404=0;
 try{
  await new Promise<void>(r=>app.server.listen(0,'127.0.0.1',r));const addr=app.server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port;
  for(const [template,ops] of Object.entries(contract.paths) as [string,Record<string,any>][]){
   for(const [method,op] of Object.entries(ops)){
    const path=template.replace('{caseId}','case-1').replace('{version}','1').replace(/\{[^}]+\}/g,'fixture');
    const query=['api06','api20','api23'].includes(op.operationId)?'?version=1':'';
    const request=(p:string,role?:string)=>contractFetch(base+p+query,{method:method.toUpperCase(),headers:role?{'X-Role':role}:{}});
    for(const role of [undefined,'Z']){
     const r=await request(path,role);assert.equal(r.status,400,op.operationId);assert.equal((await r.json()).error.code,'BAD_REQUEST');checked400++;
    }
    // API-06 has a dynamic version-dependent B role rule and is covered by
    // the dedicated knowledge tests. "모두" has no disallowed known role.
    const roles=op.description.match(/^허용 역할: ([ABC·]+|모두)/)?.[1];
    if(roles&&roles!=='모두'&&op.operationId!=='api06'){
     const forbidden=['A','B','C'].find(r=>!roles.includes(r));
     if(forbidden){const r=await request(path,forbidden);assert.equal(r.status,403,op.operationId);assert.equal((await r.json()).error.code,'FORBIDDEN_ROLE');checked403++;}
    }
    if(template.includes('{caseId}')){
     const r=await request(path.replace('case-1','case-foreign'),'A');assert.equal(r.status,404,op.operationId);assert.equal((await r.json()).error.code,'NOT_FOUND');checked404++;
    }
   }
  }
  assert.equal(checked400,54);assert.equal(checked404,26);assert(checked403>=20);
  console.log(JSON.stringify({checked400,checked403,checked404}));
 }finally{await new Promise<void>(r=>app.server.close(()=>r()));rmSync(dir,{recursive:true,force:true});}
});
