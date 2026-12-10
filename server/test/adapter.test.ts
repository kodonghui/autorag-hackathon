import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,rmSync,readFileSync} from 'node:fs';
import {join} from 'node:path';import {tmpdir} from 'node:os';
import {redact} from '../src/privacy.ts';
import {settings} from '../src/settings.ts';
import {Librarian,groundedSnippet} from '../src/autorag.ts';
// @ts-expect-error the Pi extension is intentionally plain JavaScript
import register from '../src/agent-guard.js';
test('SPEC-02 masks all four classes and preserves ordinary business IDs',()=>{
 const v=redact('email person99@example.com 전화 010-1234-5678 주민 900101-1234567 계좌: 123-456-789012 PJ-018-PO 2026-04-05');
 for(const marker of ['[이메일]','[전화]','[주민번호]','[계좌]','PJ-018-PO','2026-04-05'])assert(v.includes(marker));
});
test('SPEC-14 extension enforces cumulative search tool budget across tool names',()=>{
 const cwd=mkdtempSync(join(tmpdir(),'agent-guard-'));
 try{
  mkdirSync(join(cwd,'corpus'));writeFileSync(join(cwd,'corpus','x.md'),'masked');
  writeFileSync(join(cwd,'.tool-budget'),'3');writeFileSync(join(cwd,'.tool-count'),'0');
  const callbacks:Record<string,any>={}; register({on:(name:string,fn:unknown)=>{callbacks[name]=fn}});
  const call=(toolName:string,input:Record<string,unknown>)=>callbacks.tool_call({toolName,input},{cwd});
  assert.equal(call('read',{path:'corpus/x.md'}),undefined);
  assert.equal(call('search_all_documents',{}),undefined);
  assert.equal(call('semantic_search_local_docs',{}),undefined);
  assert.equal(call('read',{path:'corpus/x.md'}).block,true);
  assert.equal(readFileSync(join(cwd,'.tool-count'),'utf8'),'3');
  assert.equal(call('bash',{command:'echo unused'}).block,true);
 }finally{rmSync(cwd,{recursive:true,force:true});}
});
test('SPEC-14 actual Agent configuration uses Qwen proxy and method switch',()=>{
 const cfg=settings({QWEN_BASE_URL:'http://localhost:1234/v1',RAG_RETRIEVAL_METHOD:'bm25_only'});
 const lib=new Librarian(cfg);
 const o=lib.options('/test',true);
 assert.equal(o.model?.baseUrl,cfg.qwenBaseUrl);assert.equal(o.minSync?.sparse?.id,'none');assert.equal(cfg.maxToolCalls,3);
 const sparse=new Librarian(settings({})).options('/test',false);assert.notEqual(sparse.minSync?.sparse?.id,'none');
});
test('SPEC-26 Agent rendered evidence wrapper preserves actual approved source lines only',()=>{
 const doc={id:'approved-1',file:'approved.md',itemKey:'quantity',text:'업무: PJ-018\n승인본: v1\n항목: 장비 수량\n확정 값: 6\n출처: A 작성'};
 const rendered='[e1] cited document, lines 1-5\nL1 업무: PJ-018\nL2 승인본: v1\nL3 항목: 장비 수량\nL4 확정 값: 6\nL5 출처: A 작성\n(Agent wrapper metadata)';
 const actual=groundedSnippet(doc,rendered);
 assert(actual?.includes('확정 값: 6'));assert(!actual?.includes('Agent wrapper metadata'));
 assert.equal(groundedSnippet(doc,'[e1] 업무: PJ-018\n승인본: v1\n항목: 장비 수량\n확정 값: 7'),null);
});
