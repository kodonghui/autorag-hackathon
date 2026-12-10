import test from 'node:test';import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';
import {AIRuntime} from '../src/ai.ts';import {Store} from '../src/db.ts';import {settings,QWEN_MODEL} from '../src/settings.ts';
test('CN-05 LangSmith disabled by default, trace header and per-attempt usage recorded',async()=>{
 const dir=mkdtempSync(join(tmpdir(),'handoff-telemetry-'));const observed:string[]=[];
 let attempts=0;
 const proxy=createServer(async(req,res)=>{
  observed.push(String(req.headers['x-request-trace-id']??''));
  const chunks:Buffer[]=[];for await(const c of req)chunks.push(c);
  const input=Buffer.concat(chunks).toString('utf8');
  assert(!input.includes('private@example.com'));
  const payload=JSON.parse(input);assert.equal(payload.model,QWEN_MODEL);
  assert.equal(payload.response_format.type,'json_object');
  assert(payload.messages.some((m:any)=>/JSON/i.test(m.content)),'JSON-mode provider requires JSON instruction');
  if(++attempts===1){res.statusCode=429;res.end();return;}
  res.setHeader('content-type','application/json');
  res.end(JSON.stringify({choices:[{finish_reason:'stop',message:{content:'{"value":"확인"}'}}],usage:{prompt_tokens:55,completion_tokens:2,prompt_tokens_details:{cached_tokens:4}}}));
 });
 await new Promise<void>(r=>proxy.listen(0,'127.0.0.1',r));const addr=proxy.address();assert(addr&&typeof addr!=='string');
 const cfg=settings({HANDOFF_DATA_DIR:dir,QWEN_API_KEY:'unit-test-no-provider',LANGSMITH_API_KEY:'unit-test-disabled-trace',QWEN_BASE_URL:'http://127.0.0.1:'+addr.port+'/v1'});
 const db=new Store(dir),runtime=new AIRuntime(cfg,db);
 try{
  assert.equal(runtime.client,undefined);assert.equal(cfg.langsmithEnabled,false);
  const meta={traceId:'trace-fixture-01',graph:'extract' as const,node:'extract_knowledge',version:0};
  const result=await runtime.model(meta,{task:'telemetry',inputId:'fixture',input:'private@example.com',instruction:'확인',json:true,validate:v=>String((v as any).value)});
  assert.equal(result.value,'확인');assert.deepEqual(observed,[meta.traceId,meta.traceId]);
  const rows=db.all('SELECT * FROM ai_calls WHERE request_trace_id=? ORDER BY rowid',meta.traceId);
  assert.equal(rows.length,2);assert.equal(rows[0].retry,0);assert.equal(rows[0].result,'error');assert.equal(rows[0].stop_reason,'http_429');
  assert.equal(rows[1].retry,1);assert.equal(rows[1].result,'ok');assert.equal(rows[1].input_tokens,55);assert.equal(rows[1].output_tokens,2);assert.equal(rows[1].cached_tokens,4);
  assert(rows.every(r=>r.langsmith_run_id===null));
  const opts=runtime.librarian.options('/test',true,'/test/run',meta.traceId);
  assert.equal(opts.model?.headers?.['X-Request-Trace-Id'],meta.traceId);
  const judge=opts.jev?.sllm;assert(judge&&'model' in judge);assert.equal(judge.model?.headers?.['X-Request-Trace-Id'],meta.traceId);
  assert.equal(opts.queryDecomposition?.model?.headers?.['X-Request-Trace-Id'],meta.traceId);
  await runtime.flush();
 }finally{db.db.close();await new Promise<void>(r=>proxy.close(()=>r()));rmSync(dir,{recursive:true,force:true});}
});
