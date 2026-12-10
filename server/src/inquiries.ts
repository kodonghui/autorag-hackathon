import {Store,CASE,uid,now,type Row} from './db.ts';
import {BetaService,newTrace,latestLangsmith,type BetaState,type AnswerTrace} from './beta.ts';
import {VersionService,commitVersion,previousRows,versionDTO,versionRow} from './versions.ts';
import {approveGate,unknownValue} from './knowledge.ts';
import {audit,markdown,type DraftItem} from './drafts.ts';
import {bad,fail,missing,json,type Route} from './http.ts';
import {redact} from './privacy.ts';
import {modelReason} from './errors.ts';
export const inquiryDTO=(r:Row)=>({id:r.id,question:r.question,draft:r.draft,answerId:r.answer_id,status:r.status,
 ...(r.status==='answered'?{answer:r.answer,answeredAt:r.answered_at,version:r.version}:{})});
type InquiryFailure={status:'failed';reason:'timeout'|'error';trace:AnswerTrace};
export class InquiryService{
 readonly db:Store;readonly beta:BetaService;readonly versions:VersionService;
 readonly pending=new Map<string,Promise<ReturnType<typeof inquiryDTO>|InquiryFailure>>();
 constructor(db:Store,beta:BetaService,versions:VersionService){this.db=db;this.beta=beta;this.versions=versions;}
 async create(answerId:unknown,traceId:string){
  approveGate(this.db,'B');
  if(typeof answerId!=='string'||!answerId)return bad();
  const answer=this.db.get('SELECT * FROM answers WHERE case_id=? AND id=?',CASE,answerId);
  if(!answer)return missing();
  if(answer.status!=='unknown')return bad();
  const existing=this.db.get('SELECT * FROM inquiries WHERE case_id=? AND answer_id=?',CASE,answerId);
  if(existing)return inquiryDTO(existing);
  const underway=this.pending.get(answerId);if(underway)return underway;
  if(!this.beta.ai.config.qwenKey)fail(503,'AI_UNAVAILABLE','Qwen 설정이 없습니다.');
  const run=(async()=>{
   let state:BetaState={mode:'inquiry',traceId,id:answerId,question:redact(answer.question),version:answer.version,latestVersion:answer.latest_version,trace:newTrace(traceId),path:[]};
   try{state=(await this.beta.graph.invoke({data:state})).data;}
   catch(e){state={...state,status:'failed',reason:modelReason(e)};}
   const runId=latestLangsmith(this.db,traceId);if(runId)state.trace.langsmithRunId=runId;
   this.db.run('UPDATE ai_calls SET answer_id=? WHERE request_trace_id=?',answerId,traceId);
   if(state.status==='failed'||!state.inquiryDraft){
    return {status:'failed',reason:state.reason==='timeout'?'timeout':'error',trace:state.trace} satisfies InquiryFailure;
   }
   return this.db.tx(()=>{
    const again=this.db.get('SELECT * FROM inquiries WHERE case_id=? AND answer_id=?',CASE,answerId);
    if(again)return inquiryDTO(again);
    const id=uid();
    this.db.run('INSERT INTO inquiries(id,case_id,answer_id,question,draft,created_at) VALUES(?,?,?,?,?,?)',id,CASE,answerId,redact(answer.question),redact(state.inquiryDraft!),now());
    return inquiryDTO(this.db.get('SELECT * FROM inquiries WHERE id=?',id)!);
   });
  })();
  this.pending.set(answerId,run);
  try{return await run;}finally{this.pending.delete(answerId);}
 }
 list(role:string,status:string|null){
  approveGate(this.db,role);
  if(status!==null&&!['open','answered'].includes(status))return bad();
  const rows=status?this.db.all('SELECT * FROM inquiries WHERE case_id=? AND status=? ORDER BY created_at DESC',CASE,status):
   this.db.all('SELECT * FROM inquiries WHERE case_id=? ORDER BY created_at DESC',CASE);
  return rows.map(inquiryDTO);
 }
 answer(id:string,body:Record<string,unknown>){
  let newVersion:number|null=null;
  const response=this.db.tx(()=>{
   const inquiry=this.db.get('SELECT * FROM inquiries WHERE case_id=? AND id=?',CASE,id);
   if(!inquiry)return missing();
   if(inquiry.status==='answered')return {inquiry:inquiryDTO(inquiry),version:versionDTO(this.db,inquiry.version)};
   if(typeof body.answer!=='string'||!body.answer.trim())return bad();
   const answer=redact(body.answer).trim();
   if(unknownValue(answer))return bad();
   const hasKey=typeof body.itemKey==='string'&&!!body.itemKey;
   if(body.itemKey!==undefined&&!hasKey)return bad();
   const reason=typeof body.reason==='string'?redact(body.reason).trim():'';
   if(hasKey&&!reason)return bad();
   const previous=Number(this.db.case().latestVersion);
   if(!previous)fail(403,'NOT_APPROVED');
   const old=versionRow(this.db,previous),items:DraftItem[]=JSON.parse(old.items_json);
   const rows=previousRows(this.db,previous,items);
   let key:string;
   const date=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
   if(hasKey){
    key=String(body.itemKey);
    const i=items.findIndex(x=>x.key===key);if(i<0)return missing();
    const previousValue=items[i].value;
    items[i]={key,label:items[i].label,value:answer,source:{kind:'C'},state:'filled'};
    const row={key,label:items[i].label,value:answer,decided_date:date,source_kind:'C',previous_value:previousValue,reason,author_role:'C',confirmed_by_a:0};
    const index=rows.findIndex(r=>r.key===key);if(index>=0)rows[index]=row;else rows.push(row);
   }else{
    key='extra_'+id.replace(/-/g,'');
    const label=redact(inquiry.question);
    items.push({key,label,value:answer,source:{kind:'C'},state:'filled'});
    rows.push({key,label,value:answer,decided_date:date,source_kind:'C',previous_value:null,reason:reason||null,author_role:'C',confirmed_by_a:0});
   }
   const version=commitVersion(this.db,id,'inquiry',items,rows,markdown(items));
   this.db.run("UPDATE inquiries SET status='answered',answer=?,item_key=?,answered_at=?,version=? WHERE id=?",answer,hasKey?key:null,now(),version,id);
   this.db.run("INSERT INTO notifications(id,case_id,version,created_at) VALUES(?,?,?,?)",uid(),CASE,version,now());
   audit(this.db,'C','answer_inquiry',id);
   newVersion=version;
   return {inquiry:inquiryDTO(this.db.get('SELECT * FROM inquiries WHERE id=?',id)!),version:versionDTO(this.db,version)};
  });
  if(newVersion!==null)this.versions.launch(newVersion);
  return response;
 }
 notifications(){
  approveGate(this.db,'B');
  return this.db.all("SELECT * FROM notifications WHERE case_id=? AND role='B' ORDER BY version DESC",CASE).map(r=>({id:r.id,type:r.type,version:r.version,read:!!r.read}));
 }
 readNotification(id:string){
  approveGate(this.db,'B');const row=this.db.get("SELECT * FROM notifications WHERE id=? AND case_id=? AND role='B'",id,CASE);
  if(!row)return missing();
  this.db.run('UPDATE notifications SET read=1 WHERE id=?',id);return {ok:true};
 }
 routes():Route[]{
  const base='/api/cases/:caseId';
  return [
   {method:'POST',path:base+'/inquiries',roles:'B',handle:async c=>{approveGate(this.db,'B');return this.create((await json(c.req)).answerId,c.traceId)}},
   {method:'GET',path:base+'/inquiries',roles:'BC',handle:c=>this.list(c.role,c.url.searchParams.get('status'))},
   {method:'POST',path:base+'/inquiries/:inquiryId/answer',roles:'C',handle:async c=>this.answer(c.params.inquiryId,await json(c.req))},
   {method:'GET',path:base+'/notifications',roles:'B',handle:()=>this.notifications()},
   {method:'POST',path:base+'/notifications/:id/read',roles:'B',handle:c=>this.readNotification(c.params.id)},
  ];
 }
}
