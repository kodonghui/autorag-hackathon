import { settings } from '../src/settings.ts';
import { AIRuntime } from '../src/ai.ts';
import { Store, uid } from '../src/db.ts';

import { modelReason } from '../src/errors.ts';
const cfg=settings();
const db=new Store(cfg.data); const runtime=new AIRuntime(cfg,db),lib=runtime.librarian; const traceId=uid();
try {
 const r=await runtime.model({traceId,graph:'extract',node:'smoke_qwen'}, {task:'live-smoke',inputId:'case-1',input:'2+2는?',instruction:'숫자 하나만 출력',bypassCache:true,validate:v=>{if(String(v).trim()!=='4')throw Error('invalid');return String(v)}});
 console.log(JSON.stringify({provider:'qwen',ok:true,ms:r.ms,usage:r.usage,called:r.called}));
}catch(err){console.log(JSON.stringify({provider:'qwen',ok:false,reason:modelReason(err)}));process.exitCode=1}
try{
 const {scope,readable}=await lib.bootcamp();
 console.log(JSON.stringify({index:'pj018',readable}));
 const r=await runtime.search({traceId,graph:'alpha',node:'search_materials',scope:'work',version:0},scope,'PJ-018 발주 번호는 무엇입니까?');
 console.log(JSON.stringify({provider:'autorag_agent',ok:true,ms:r.ms,toolCalls:r.toolCalls,hits:r.hits.length,diagnostics:r.diagnosticCodes,containsPo:r.answer.includes('PJ-018-PO')}));
}catch(err){console.log(JSON.stringify({provider:'autorag_agent',ok:false,reason:modelReason(err),message:err instanceof Error&&err.name==='ModelError'?err.message:'index or agent failure'}));process.exitCode=1}

await runtime.flush(); console.log(JSON.stringify({traceId,aiCalls:db.all('SELECT provider,result,ms_total,langsmith_run_id FROM ai_calls WHERE request_trace_id=?',traceId)}));db.db.close();
