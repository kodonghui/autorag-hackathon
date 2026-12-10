import {Annotation,StateGraph,START,END} from '@langchain/langgraph';
import {type AIRuntime,type TraceContext} from './ai.ts';
import {type FileService} from './files.ts';
import {CASE,Store,now,uid,type Row} from './db.ts';
import {LABELS,REQUIRED,candidates,knowledgeDTO,rowsFor,sourceDTO,norm,unknownValue,recalc} from './knowledge.ts';
import {blank,saveDraft,draftDTO,editItem,applyQuestionReply,editable,upsertQuestion,type DraftItem,markdown} from './drafts.ts';
import {type Route,fail,locked,json} from './http.ts';
import {modelReason} from './errors.ts';
import {sha256} from './qwen.ts';
import {redact} from './privacy.ts';
import {type SearchHit} from './autorag.ts';

type SearchResult={key:string;hits:SearchHit[];answer:string;error?:'timeout'|'error'};
type AlphaState={mode:'generate'|'reply';traceId:string;rows?:Row[];items?:DraftItem[];searches?:SearchResult[];conflicts?:string[];reason?:'timeout'|'error';questionId?:string;body?:Record<string,unknown>;result?:unknown};
const AlphaAnnotation=Annotation.Root({data:Annotation<AlphaState>({reducer:(_old,next)=>next})});
const promptFor=(key:string)=>'PJ-018 '+LABELS[key]+': 자료에 직접 확정된 사실의 정확한 근거를 찾으세요. '+(key==='extra_next_inspection'?'이미 완료된 점검이 아니라 다음 정기 점검 날짜와 담당자 모두 명시되었는지 확인하세요.':key==='extra_maintenance_contract'?'견적·제안·검토가 아니라 실제 체결이 명시되었는지 확인하세요.':'');
const evidenceId=(h:SearchHit)=>h.id+':'+sha256(h.snippet).slice(0,12);
export class AlphaService {
 readonly db:Store;
 readonly ai:AIRuntime;
 readonly files:FileService;
 readonly graph:ReturnType<typeof buildAlphaGraph>;
 running:Promise<unknown>|null=null;
 constructor(db:Store,ai:AIRuntime,files:FileService){this.db=db;this.ai=ai;this.files=files;this.graph=buildAlphaGraph(this);}
 meta(s:AlphaState,node:string):TraceContext{return {traceId:s.traceId,graph:'alpha',node,version:0,scope:'work'};}
 async runNode(s:AlphaState,node:string,fn:()=>Promise<AlphaState>|AlphaState):Promise<AlphaState>{
  try{return await this.ai.node(this.meta(s,node),fn);}
  catch(e){return {...s,reason:modelReason(e)};}
 }
 read(s:AlphaState){return {...s,rows:rowsFor(this.db,0)};}
 compare(s:AlphaState){
  const items:DraftItem[]=[],conflicts:string[]=[];
  for(const key of Object.keys(LABELS)){
   const all=(s.rows??[]).filter(r=>r.key===key);
   const selected=candidates(all);
   const latest=selected.latest;
   if(selected.conflict)conflicts.push(key);
   if(!latest){items.push({...blank(key),candidates:selected.candidates.map(knowledgeDTO)});continue;}
   const original=selected.candidates[0];
   const item:DraftItem={key,label:LABELS[key],value:latest.value,source:sourceDTO(latest),state:unknownValue(latest.value)?(latest.author_role==='A'&&latest.value?'unknown':'empty'):'filled',candidates:selected.candidates.map(knowledgeDTO)};
   if(latest.author_role==='A')item.fileValue=original?.value??null;
   items.push(item);
  }
  return {...s,items,conflicts};
 }
 async write(s:AlphaState){
  if(s.reason)return s;
  const supplied=(s.items??[]).filter(i=>i.state==='filled').map(i=>({key:i.key,value:i.value,source:i.source}));
  // Qwen structures the handover; source/value checks are deterministic. The final
  // markdown uses these validated values only, so prose cannot introduce a fact.
  await this.ai.model(this.meta(s,'write_draft'),{
    task:'draft',inputId:s.traceId,json:true,input:JSON.stringify(supplied),maxTokens:4096,
    instruction:'주어진 근거 있는 업무 항목만 사용해서 인수인계 초안을 작성하세요. 반드시 JSON {"items":[{"key":"<제공 키>","value":"<제공 값 그대로>"}],"markdown":"초안"} 형식. 미제공 값을 추측하지 말고 들어 있는 값만 사용하세요.',
    validate:v=>{
     if(!v||typeof v!=='object'||!Array.isArray((v as any).items)||typeof (v as any).markdown!=='string')throw Error('invalid draft schema');
     for(const i of (v as any).items)if(!supplied.some(x=>x.key===i?.key&&x.value===i?.value))throw Error('unsupported draft item');
     return true;
    },
  });
  return s;
 }
 async search(s:AlphaState){
  if(s.reason)return s;
  const targets=(s.items??[]).filter(i=>i.state==='empty'||i.key==='po_number'&&i.source?.kind!=='A').map(i=>i.key);
  if(!targets.length)return {...s,searches:[]};
  const scope=await this.files.workScope();
  const results:SearchResult[]=[];
  const start=Date.now();
  // CN-03 H1: at most three independent per-question Agent searches. Each has
  // its own tool-counter and memory directory while reading the same work index.
  for(let i=0;i<targets.length;i+=3){
   const batch=await Promise.all(targets.slice(i,i+3).map(async key=>{
    try{
     const r=await this.ai.search(this.meta(s,'search_materials'),scope,promptFor(key));
     return {key,hits:r.hits,answer:r.answer};
    }catch(e){return {key,hits:[],answer:'',error:modelReason(e)};}
   }));
   results.push(...batch);
  }
  console.log(JSON.stringify({traceId:s.traceId,node:'alpha.search_materials',questions:targets.length,ms:Date.now()-start,parallelism:3}));
  return {...s,searches:results,reason:results.find(r=>r.error)?.error};
 }
 async makeQuestions(s:AlphaState){
  // Preserve the best available draft when retrieval failed; failed is not
  // silently converted to "no evidence" or a manufactured question.
  if(s.reason||!s.searches?.length)return s;
  const searches=s.searches.map(r=>({key:r.key,label:LABELS[r.key],conflict:s.conflicts?.includes(r.key),answer:r.answer,
    evidence:r.hits.slice(0,5).map(h=>({id:evidenceId(h),text:h.snippet.slice(0,1400),file:h.file,locator:h.locator}))}));
  const r=await this.ai.model(this.meta(s,'make_question'),{
   task:'alpha-questions',inputId:s.traceId,json:true,input:JSON.stringify(searches),maxTokens:4096,
   instruction:'각 key에 대해 정확한 자료 근거에 있는 확정 값을 찾아 JSON {"results":[{"key":"...","value":null,"evidenceId":null,"question":"A에게 확인할 질문"}]} 로 답하세요. 모든 key를 하나씩 반환. 근거 있는 값은 인용 그대로 복사하고 해당 evidenceId 지정. 날짜 충돌(conflict=true)은 value=null. 다음 정기 점검은 미래 날짜와 담당자 둘 다 명시되지 않으면 null. 유지보수 계약 여부는 견적/제안/계획만 있으면 null. open_issues는 명시된 잔여 이슈만, 없다고 추정하지 않음. 근거가 없거나 불확실하면 value=null과 해당 정보를 묻는 짧은 질문을 작성하세요.',
   validate:v=>{
    const rr=(v as any)?.results;
    if(!Array.isArray(rr)||rr.length!==searches.length||new Set(rr.map(x=>x.key)).size!==rr.length)throw Error('invalid question schema');
    for(const x of rr)if(!searches.some(a=>a.key===x?.key)||!(x.value===null||typeof x.value==='string')||!(x.evidenceId===null||typeof x.evidenceId==='string')||typeof x.question!=='string'||!x.question.trim())throw Error('invalid question row');
    return rr as Array<{key:string;value:string|null;evidenceId:string|null;question:string}>;
   },
  });
  const items=[...(s.items??[])];
  this.db.tx(()=>{
   for(const x of r.value){
    const i=items.findIndex(y=>y.key===x.key);if(i<0)continue;
    const old=items[i],sr=s.searches!.find(y=>y.key===x.key)!;
    const hit=sr.hits.find(h=>evidenceId(h)===x.evidenceId);
    const verified=x.value!==null&&!unknownValue(x.value)&&hit&&norm(hit.snippet).includes(norm(x.value))&&!s.conflicts?.includes(x.key);
    if(verified){
     const value=redact(x.value!);
     const id=hit!.id+':alpha:'+sha256(JSON.stringify([x.key,value,hit!.snippet])).slice(0,18);
     this.db.run("INSERT OR IGNORE INTO knowledge_items(id,case_id,version,key,label,value,source_kind,source_file,source_locator,author_role,is_latest,created_at) VALUES(?,?,0,?,?,?,'file',?,?,'system',1,?)",id,CASE,x.key,old.label,value,hit!.file,hit!.locator??null,now());
     // The date-ranked extraction candidate remains authoritative for already
     // filled items. A PO retrieval records source-backed resolution too.
     if(old.state==='empty')items[i]={...old,value,source:{kind:'file',file:hit!.file,locator:hit!.locator},state:'filled'};
     upsertQuestion(this.db,x.key,redact(x.question),'resolved',[{id:evidenceId(hit!),sourceKind:'file',file:hit!.file,locator:hit!.locator,snippet:hit!.snippet}],value);
    }else if(old.state==='empty'){
     upsertQuestion(this.db,x.key,redact(x.question),'open');
    }
   }
  });
  return {...s,items};
 }
 async generate(traceId:string){
  if(this.running)return this.running;
  const current=this.db.get('SELECT * FROM drafts WHERE case_id=?',CASE);
  if(current&&current.status!=='draft')locked();
  const initial=current?JSON.parse(current.items_json):Object.keys(LABELS).map(blank);
  saveDraft(this.db,initial,'running');
  const run=(async()=>{
   try{
    const final=await this.graph.invoke({data:{mode:'generate',traceId}});
    const result=final.data;
    const items=result.items??initial;
    saveDraft(this.db,items,result.reason?'failed':'ok',result.reason??null);
    return draftDTO(this.db);
   }catch(e){
    saveDraft(this.db,initial,'failed',modelReason(e));return draftDTO(this.db);
   }
  })();
  this.running=run;
  try{return await run;}finally{this.running=null;}
 }
 rebuild(traceId:string){
  const d=editable(this.db);
  if(this.running)fail(409,'INVALID_STATE');
  if(!this.ai.config.qwenKey)fail(503,'AI_UNAVAILABLE','Qwen 설정이 없습니다.');
  if(this.files.rows().some(f=>f.status!=='done'))fail(409,'INVALID_STATE');
  void this.generate(traceId);return draftDTO(this.db);
 }
 routes():Route[]{
  const base='/api/cases/:caseId';
  return [
    {method:'POST',path:base+'/draft',roles:'A',handle:c=>this.rebuild(c.traceId)},
    {method:'GET',path:base+'/draft',roles:'AC',handle:()=>draftDTO(this.db)},
    {method:'PATCH',path:base+'/draft/items/:key',roles:'A',handle:async c=>editItem(this.db,c.params.key,await json(c.req))},
    {method:'POST',path:base+'/questions/:questionId/answer',roles:'A',handle:async c=>{
      // Validate before graph execution so role/state/request errors retain their
      // HTTP status, while apply_reply is the actual deterministic write node.
      const body=await json(c.req);
      const result=await this.graph.invoke({data:{mode:'reply',traceId:c.traceId,questionId:c.params.questionId,body}});
      return result.data.result;
    }},
  ];
 }
}
export function buildAlphaGraph(service:AlphaService){
 return new StateGraph(AlphaAnnotation)
  .addNode('read_knowledge',async s=>({data:await service.runNode(s.data,'read_knowledge',()=>service.read(s.data))}))
  .addNode('compare_candidates',async s=>({data:await service.runNode(s.data,'compare_candidates',()=>service.compare(s.data))}))
  .addNode('write_draft',async s=>({data:await service.runNode(s.data,'write_draft',()=>service.write(s.data))}))
  .addNode('search_materials',async s=>({data:await service.runNode(s.data,'search_materials',()=>service.search(s.data))}))
  .addNode('make_question',async s=>({data:await service.runNode(s.data,'make_question',()=>service.makeQuestions(s.data))}))
  .addNode('apply_reply',async s=>({data:{...s.data,result:await service.ai.node(service.meta(s.data,'apply_reply'),()=>applyQuestionReply(service.db,s.data.questionId!,s.data.body??{}))}}))
  .addConditionalEdges(START,s=>s.data.mode==='reply'?'apply_reply':'read_knowledge',['apply_reply','read_knowledge'])
  .addEdge('read_knowledge','compare_candidates')
  .addEdge('compare_candidates','write_draft')
  .addConditionalEdges('write_draft',s=>s.data.reason?END:'search_materials',[END,'search_materials'])
  .addConditionalEdges('search_materials',s=>s.data.reason?END:'make_question',[END,'make_question'])
  .addEdge('make_question',END)
  .addEdge('apply_reply',END)
  .compile({name:'alpha'});
}
