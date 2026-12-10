import { Client } from 'langsmith';
import { type Settings, QWEN_MODEL } from './settings.ts';
import { QwenClient, PROMPT_VERSION, type QwenRequest, type ModelReply } from './qwen.ts';
import { Librarian, type Scope, type AgentReply } from './autorag.ts';
import { Store, CASE, now, uid } from './db.ts';
import { modelReason } from './errors.ts';
import { redact } from './privacy.ts';
export type TraceContext={traceId:string;graph:'alpha'|'beta'|'extract'|'inquiry_draft';node:string;version?:number;scope?:'work'|'approved';answerId?:string};
export class AIRuntime {
  readonly qwen:QwenClient;
  readonly librarian:Librarian;
  readonly config:Settings;
  readonly db:Store;
  readonly client?:Client;
  readonly pending=new Set<Promise<unknown>>();
  status={qwen:'failed',autorag:'failed'};
  constructor(config:Settings,db:Store){
    this.config=config;this.db=db;
    this.qwen=new QwenClient(config); this.librarian=new Librarian(config);
    if(config.langsmithKey)this.client=new Client({apiKey:config.langsmithKey,autoBatchTracing:false,timeout_ms:5000});
  }
  private telemetry(meta:TraceContext, provider:'qwen'|'autorag_agent'|null,start:number,result:string,details:Record<string,unknown>={},usage?:ModelReply<unknown>['usage']){
    const id=uid(), end=Date.now(), ms=end-start;
    const payload={requestTraceId:meta.traceId,caseId:CASE,graph:meta.graph,node:meta.node,version:meta.version,scope:meta.scope,result,ms,...details,...usage};
    // Only identifiers, counters and normalized enums; no raw prompt/output.
    if(provider)this.db.run('INSERT INTO ai_calls(id,case_id,request_trace_id,graph,node,provider,model,prompt_version,tool_name,input_tokens,output_tokens,cached_tokens,ms_total,result,stop_reason,answer_id,langsmith_run_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
      id,CASE,meta.traceId,meta.graph,meta.node,provider,QWEN_MODEL,PROMPT_VERSION,provider==='autorag_agent'?meta.node:null,usage?.inputTokens??null,usage?.outputTokens??null,usage?.cachedTokens??null,ms,result,String(details.stopReason??result),null,null,now());
    if(this.client){
      const promise=this.client.createRun({id,name:meta.graph+'.'+meta.node+(provider?'.'+provider:''),run_type:provider==='qwen'?'llm':provider?'tool':'chain',project_name:'autorag-hackathon',start_time:start,end_time:end,inputs:{caseId:CASE,requestTraceId:meta.traceId},outputs:payload,extra:{metadata:{...payload,model:provider?QWEN_MODEL:undefined}}})
        .then(()=>{if(provider)this.db.run('UPDATE ai_calls SET langsmith_run_id=? WHERE id=?',id,id);})
        .catch(()=>{console.error(JSON.stringify({traceId:meta.traceId,code:'LANGSMITH_TRACE_FAILED'}));});
      this.pending.add(promise);void promise.finally(()=>this.pending.delete(promise));
    }
  }
  async model<T>(meta:TraceContext,req:QwenRequest<T>):Promise<ModelReply<T>>{
    const start=Date.now();
    try {const r=await this.qwen.run({...req,bypassCache:true}); this.status.qwen='ok';this.telemetry(meta,'qwen',start,'ok',{called:r.called},r.usage);return r;}
    catch(e){this.status.qwen='failed';this.telemetry(meta,'qwen',start,modelReason(e));throw e;}
  }
  async search(meta:TraceContext,scope:Scope,q:string):Promise<AgentReply>{
    const start=Date.now();
    try{const r=await this.librarian.search(scope,redact(q));this.status.autorag='ok';this.telemetry(meta,'autorag_agent',start,r.stopReason==='limit'?'limit':'ok',{toolCalls:r.toolCalls,evidenceIds:r.hits.map(h=>h.id),stopReason:r.stopReason??'ok'});return r;}
    catch(e){this.status.autorag='failed';this.telemetry(meta,'autorag_agent',start,modelReason(e));throw e;}
  }
  async node<T>(meta:TraceContext,fn:()=>Promise<T>|T):Promise<T>{
    const start=Date.now();
    try{const r=await fn();this.telemetry(meta,null,start,'ok');return r;}catch(e){this.telemetry(meta,null,start,modelReason(e));throw e;}
  }
  async flush(){await Promise.allSettled(this.pending);await this.client?.awaitPendingTraceBatches();}
}
