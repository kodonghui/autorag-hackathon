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

type SearchResult={key:string;hits:SearchHit[];answer:string;error?:'timeout'|'error';handoffToA?:boolean};
type AlphaState={mode:'generate'|'reply';traceId:string;rows?:Row[];items?:DraftItem[];searches?:SearchResult[];conflicts?:string[];reason?:'timeout'|'error';questionId?:string;body?:Record<string,unknown>;result?:unknown};
const AlphaAnnotation=Annotation.Root({data:Annotation<AlphaState>({reducer:(_old,next)=>next})});
const promptFor=(key:string)=>'PJ-018 '+(key==='extra_next_inspection'?'다음 정기 점검 예정일 및 담당자 (완료된 점검 제외)':key==='extra_maintenance_contract'?'유지보수 계약 체결 여부 (견적·제안 제외)':LABELS[key]);
const evidenceId=(h:SearchHit)=>h.id+':'+sha256(h.snippet).slice(0,12);
export class AlphaService {
 readonly db:Store;
 readonly ai:AIRuntime;
 readonly files:FileService;
 readonly graph:ReturnType<typeof buildAlphaGraph>;
 readonly successfulSearches=new Map<string,SearchResult>();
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
  const prior=this.db.all('SELECT item_key,state FROM questions WHERE case_id=?',CASE);
  const targets=(s.items??[]).filter(i=>{
   const q=prior.find(x=>x.item_key===i.key);
   // Work corpus is frozen. Successful previous searches and unanswered
   // questions remain valid; a retry targets failed/unprocessed keys only.
   if(q&&(q.state==='resolved'||q.state==='open'||q.state==='answered'||q.state==='unknown'))return false;
   return i.state==='empty'||i.key==='po_number'&&i.source?.kind!=='A';
  }).map(i=>i.key);
  if(!targets.length)return {...s,searches:[]};
  const scope=await this.files.workScope();
  const results:SearchResult[]=[];
  const start=Date.now();
  // CN-03 H1: at most three independent per-question Agent searches. Each has
  // its own tool-counter and memory directory while reading the same work index.
  for(let i=0;i<targets.length;i+=3){
   const batch=await Promise.all(targets.slice(i,i+3).map(async key=>{
    try{
     const cached=this.successfulSearches.get(key);if(cached)return cached;
     const r=await this.ai.search(this.meta(s,'search_materials'),scope,promptFor(key));
     const result={key,hits:r.hits,answer:r.answer};
     this.successfulSearches.set(key,result);return result;
    }catch(e){
     const error=modelReason(e);
     // Coordinator decision: the alpha blank's elapsed search budget is
     // not proof of absence, but it may become an explicit A confirmation
     // question. Keep timeout in the AI trace; beta continues to fail.
     const handoffToA=error==='timeout'&&s.items?.find(x=>x.key===key)?.state==='empty';
     return {key,hits:[],answer:handoffToA?'검색 시간 한도 도달: A에게 확인 필요':'',error,handoffToA};
    }
   }));
   results.push(...batch);
  }
  console.log(JSON.stringify({traceId:s.traceId,node:'alpha.search_materials',questions:targets.length,ms:Date.now()-start,parallelism:3,handoffToA:results.filter(r=>r.handoffToA).map(r=>r.key)}));
  return {...s,searches:results,reason:results.find(r=>r.error&&!r.handoffToA)?.error};
 }
 async makeQuestions(s:AlphaState){
  // Preserve the best available draft when retrieval failed; failed is not
  // silently converted to "no evidence" or a manufactured question.
  const successful=s.searches?.filter(r=>!r.error||r.handoffToA)??[];
  if(!successful.length)return s;
  const items=[...(s.items??[])];
  let reason=s.reason;
  // One structured completion per key, in bounded batches. A malformed
  // response for one key must not discard other verified questions.
  for(let i=0;i<successful.length;i+=3)await Promise.all(successful.slice(i,i+3).map(async sr=>{
   const index=items.findIndex(x=>x.key===sr.key);if(index<0)return;
   const old=items[index],conflict=!!s.conflicts?.includes(sr.key);
   try{
    const response=await this.ai.model(this.meta(s,'make_question'),{
     task:'alpha-questions',inputId:s.traceId+':'+sr.key,json:true,maxTokens:512,
      input:JSON.stringify({key:sr.key,label:old.label,conflict,answer:sr.answer,needsHuman:!!sr.handoffToA,
      evidence:sr.hits.slice(0,5).map(h=>({id:evidenceId(h),text:h.snippet.slice(0,1400)}))}),
     instruction:'한 항목을 판단해 JSON {"value":null,"evidenceId":null,"question":"A에게 묻는 한 문장"} 형식만 반환. 자료에 명시된 확정 값만 원문 그대로 인용하고 정확한 evidenceId를 선택. 날짜 충돌 또는 needsHuman=true이면 value=null, evidenceId=null으로 두고 A에게 확인할 질문을 작성. 다음 점검은 다음 일정 날짜와 담당자 모두 명시되지 않으면 null. 유지보수 계약은 단순 견적·제안이면 null. 남은 이슈는 명시된 사실만. 불확실하면 value=null, evidenceId=null, 확인 질문을 작성. 확인 질문에는 추정 날짜·이름·후보 값·괄호 속 설명을 넣지 말고 사실 자체만 물어보세요. value가 있는 경우 question은 null 가능.',
     validate:v=>{
      const x=v as any;
      if(!x||!(x.value===null||typeof x.value==='string')||!(x.evidenceId===null||typeof x.evidenceId==='string')||!(x.question===null||typeof x.question==='string'))throw Error('invalid question row');
      if(x.value===null&&(!x.question||!x.question.trim()))throw Error('missing question text');
      return {value:x.value as string|null,evidenceId:x.evidenceId as string|null,question:x.question as string|null};
     },
    });
    const x=response.value;
    let value=x.value,hit=sr.hits.find(h=>evidenceId(h)===x.evidenceId);
    // A PO already extracted from a real file can be verified directly
    // against the Agent's actual hit, even if the model omits its answer.
    if(sr.key==='po_number'&&old.value){
     const exact=sr.hits.find(h=>norm(h.snippet).includes(norm(old.value!)));
     if(exact){value=old.value;hit=exact;}
    }
    let verified=!!(value&&!unknownValue(value)&&hit&&norm(hit.snippet).includes(norm(value))&&!conflict);
    if(sr.key==='extra_next_inspection')verified=verified&&/\d{4}-\d{2}-\d{2}/.test(value??'')&&/담당/.test(value??'')&&/다음|예정/.test(hit?.snippet??'');
    if(sr.key==='extra_maintenance_contract')verified=verified&&/체결(됨|완료|하였|했|되었)|계약\s*완료/.test(value??'');
    if(sr.key==='open_issues')verified=verified&&/이슈|미결|보완|남은|후속/.test(hit?.snippet??'');
    const generic=sr.key==='extra_next_inspection'?'다음 정기 점검 예정일과 담당자는 누구인가요?':sr.key==='extra_maintenance_contract'?'유지보수 계약이 체결되었나요?':sr.key==='open_issues'?'남은 이슈나 다음 할 일은 무엇인가요?':sr.key==='po_number'?'발주 번호는 무엇인가요?':old.label+'을 확인해 주세요.';
    const proposed=redact(x.question?.trim()??'');
    // A question must never imply an unverified date/person/value as fact.
    const question=(!proposed||/[\d()\[\]]/.test(proposed)||proposed.length>120)?generic:proposed;
    this.db.tx(()=>{
     if(verified){
      const clean=redact(value!),h=hit!;
      const id=h.id+':alpha:'+sha256(JSON.stringify([sr.key,clean,h.snippet])).slice(0,18);
      this.db.run("INSERT OR IGNORE INTO knowledge_items(id,case_id,version,key,label,value,source_kind,source_file,source_locator,author_role,is_latest,created_at) VALUES(?,?,0,?,?,?,'file',?,?,'system',1,?)",id,CASE,sr.key,old.label,clean,h.file,h.locator??null,now());
      if(old.state==='empty')items[index]={...old,value:clean,source:{kind:'file',file:h.file,locator:h.locator},state:'filled'};
      upsertQuestion(this.db,sr.key,question,'resolved',[{id:evidenceId(h),sourceKind:'file',file:h.file,locator:h.locator,snippet:h.snippet}],clean);
     }else if(old.state==='empty'){
      upsertQuestion(this.db,sr.key,question,'open');
     }
    });
   }catch(e){reason=reason??modelReason(e);}
  }));
  return {...s,items,reason};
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
  .addConditionalEdges(START,s=>s.data.mode==='reply'?'a_reply':'generate',{a_reply:'apply_reply',generate:'read_knowledge'})
  .addEdge('read_knowledge','compare_candidates')
  .addEdge('compare_candidates','write_draft')
  .addConditionalEdges('write_draft',s=>s.data.reason?'failed':'draft_ready',{failed:END,draft_ready:'search_materials'})
  .addConditionalEdges('search_materials',s=>s.data.searches?.some(r=>!r.error||r.handoffToA)?'evidence_or_A_confirmation':'none_or_failed',{none_or_failed:END,evidence_or_A_confirmation:'make_question'})
  .addEdge('make_question',END)
  .addEdge('apply_reply',END)
  .compile({name:'alpha'});
}
