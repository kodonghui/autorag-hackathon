import {contractFetch} from './contract.ts';
import test from 'node:test';import assert from 'node:assert/strict';
import {candidates,knowledgeRoutes,rowsFor} from '../src/knowledge.ts';import {Store,CASE,now} from '../src/db.ts';import {settings} from '../src/settings.ts';import {makeServer} from '../src/http.ts';
import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
const row=(id:string,value:string,date:string|null,previous_value:string|null=null,reason:string|null=null)=>({id,value,decided_date:date,author_role:'system',previous_value,reason,confirmed_by_a:0});
test('SPEC-03 explicit quantity change; same-day and undated conflicts never select',()=>{
 const old=row('old','5','2026-04-02'),next=row('new','6','2026-04-05','5','증설');
 assert.equal(candidates([old,next]).latest?.id,'new');assert.equal(candidates([old,next]).latest?.previous_value,'5');
 assert.equal(candidates([old,row('z','6','2026-04-02')]).conflict,true);
 assert.equal(candidates([old,row('z','6',null)]).latest,null);
 assert.equal(candidates([old,row('z','5',null)]).conflict,false);
});
test('API-06 work version mapping and approved-only B boundary',async()=>{
 const data=mkdtempSync(join(tmpdir(),'handoff-knowledge-'));const {server,db}=makeServer({...settings(),data},knowledgeRoutes);
 try{
  db.run("INSERT INTO knowledge_items(id,case_id,version,key,label,value,source_kind,author_role,created_at,is_latest) VALUES(?,?,0,'quantity','장비 수량','6','A','A',?,1)",'k1',CASE,now());
  await new Promise<void>(r=>server.listen(0,'127.0.0.1',r));const addr=server.address();assert(addr&&typeof addr!=='string');
  const base='http://127.0.0.1:'+addr.port+'/api/cases/case-1/knowledge';
  const get=(q:string,role='A')=>contractFetch(base+q,{headers:{'X-Role':role}});
  const a=await get('?version=work');assert.equal(a.status,200);assert.equal((await a.json())[0].value,'6');
  assert.equal((await get('?version=work','B')).status,403);
  assert.equal((await get('?version=1','B')).status,403);
  assert.equal((await get('?version=1','C')).status,404);
  assert.equal((await get('?version=0')).status,400);
 }finally{await new Promise<void>(r=>server.close(()=>r()));rmSync(data,{recursive:true,force:true})}
});
