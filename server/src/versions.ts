import {Store,CASE,now,uid,type Row} from './db.ts';
import {type Route,bad,fail,json,missing,locked} from './http.ts';
import {audit,draftDTO,draftRow,editable,markdown,missingItems,type DraftItem} from './drafts.ts';
import {approveGate,rowsFor,unknownValue,norm} from './knowledge.ts';
import {type AIRuntime} from './ai.ts';
import {type CorpusDocument, type Scope} from './autorag.ts';
import {redact} from './privacy.ts';

export function versionRow(db:Store,version:number){
 const r=db.get('SELECT * FROM versions WHERE case_id=? AND version=?',CASE,version);if(!r)return missing();return r;
}
export function versionDTO(db:Store,version:number){
 const v=versionRow(db,version);
 const idx=db.get('SELECT * FROM rag_indexes WHERE case_id=? AND scope=\'approved\' AND version=?',CASE,version);
 const pkg=db.get('SELECT * FROM packages WHERE case_id=? AND version=?',CASE,version);
 // Old snapshots remain immutable on disk; the published DTO always projects
 // only the approved item, including versions created before this projection.
 const publicItems=(JSON.parse(v.items_json) as DraftItem[]).map(({candidates,fileValue,...selected})=>selected);
 return {version:v.version,approvedAt:v.approved_at,cause:v.cause,markdown:v.markdown,items:publicItems,
  indexStatus:idx?.status??'failed',packageStatus:pkg?.status??'failed',
  ...(idx?.error?{indexError:idx.error}:{}),...(idx?.build_ms!=null?{indexBuildMs:idx.build_ms}:{}),
  ...(pkg?.error?{packageError:pkg.error}:{}),
  packageUrl:pkg?.status==='ready'?'/api/cases/'+CASE+'/package?version='+version:null};
}
export function previousRows(db:Store,version:number,items:DraftItem[]):Row[]{
 const all=rowsFor(db,version);
 return items.filter(i=>i.source!==null).map(i=>{
  const match=all.filter(r=>r.key===i.key&&r.source_kind===i.source?.kind&&String(r.value??'')===String(i.value??''));
  const selected=match.find(r=>r.is_latest)||match[0];
  return {key:i.key,label:i.label,value:i.value,decided_date:selected?.decided_date??null,
   source_kind:i.source?.kind,source_file:i.source?.file??selected?.source_file??null,
   source_locator:i.source?.locator??selected?.source_locator??null,previous_value:selected?.previous_value??null,reason:selected?.reason??null,
   author_role:selected?.author_role??(i.source?.kind==='file'?'system':i.source?.kind),confirmed_by_a:selected?.confirmed_by_a??0};
 });
}
export function commitVersion(db:Store,sourceId:string,cause:'approval'|'inquiry',items:DraftItem[],snapshot:Row[],body:string){
 const next=(db.case().latestVersion??0)+1;
 const id=CASE+':v'+next,at=now();
 db.run("INSERT INTO rag_indexes(id,case_id,scope,version,status,agent_index_ref,created_at) VALUES(?,?,'approved',?,'building','pending',?)",id,CASE,next,at);
 const publicItems=items.map(({candidates,fileValue,...selected})=>selected);
 db.run('INSERT INTO versions(case_id,version,cause,source_id,approved_at,items_json,markdown,index_id) VALUES(?,?,?,?,?,?,?,?)',CASE,next,cause,sourceId,at,JSON.stringify(publicItems),body,id);
 for(const r of snapshot){
  db.run("INSERT INTO knowledge_items(id,case_id,version,key,label,value,decided_date,source_kind,source_file,source_locator,previous_value,reason,author_role,is_latest,confirmed_by_a,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)",
    id+':'+uid(),CASE,next,r.key,r.label,r.value,r.decided_date??null,r.source_kind,r.source_file??null,r.source_locator??null,r.previous_value??null,r.reason??null,r.author_role,r.confirmed_by_a??0,at);
 }
 db.run("INSERT INTO packages(id,case_id,version,status,created_at,updated_at) VALUES(?,?,?,'building',?,?)",id,CASE,next,at,at);
 db.run("UPDATE cases SET status='approved',latest_version=? WHERE id=?",next,CASE);
 return next;
}
/** CN-03 H7: only selected, non-unknown approved values become searchable.
 * No work text, unselected candidates or unknown markers are indexed. */
export function approvedDocuments(db:Store,version:number):CorpusDocument[]{
 const v=versionRow(db,version),items:DraftItem[]=JSON.parse(v.items_json);
 const docs:CorpusDocument[]=[];
 for(const r of rowsFor(db,version)){
  const item=items.find(i=>i.key===r.key);
  if(!item||item.state!=='filled'||unknownValue(item.value)||unknownValue(r.value)||norm(String(item.value))!==norm(String(r.value)))continue;
  const text=[`업무: PJ-018`,`승인본: v${version}`,`항목: ${r.label}`,`확정 값: ${r.value}`,
   r.decided_date?'결정일: '+r.decided_date:'',r.previous_value?'이전 값(현재 값 아님): '+r.previous_value:'',r.reason?'변경 이유: '+r.reason:'',
   '출처: '+(r.source_kind==='file'?r.source_file:r.source_kind+' 작성'),r.source_locator?'위치: '+r.source_locator:''].filter(Boolean).join('\n');
  docs.push({id:r.id,file:redact(r.source_file??(r.source_kind+' 작성 · '+r.label)),text:redact(text),itemKey:r.key,locator:r.source_locator??undefined});
 }
 return docs;
}
export class VersionService {
 readonly db:Store;readonly ai:AIRuntime;
 readonly indexJobs=new Map<number,Promise<void>>();
 packageLaunch:(version:number)=>void=()=>{};
 constructor(db:Store,ai:AIRuntime){this.db=db;this.ai=ai;}
 submit(){
  const draft=editable(this.db),items:DraftItem[]=JSON.parse(draft.items_json);
  const missingKeys=missingItems(items);
  if(missingKeys.length)fail(422,'MISSING_ITEMS','필수 항목을 확인해 주세요.',missingKeys);
  if(draft.bot_status!=='ok')fail(409,'INVALID_STATE','초안 생성을 먼저 완료하세요.');
  return this.db.tx(()=>{
   const review=uid();
   this.db.run('INSERT INTO reviews(id,case_id,items_json,markdown,requested_at) VALUES(?,?,?,?,?)',review,CASE,draft.items_json,draft.markdown,now());
   this.db.run("UPDATE drafts SET status='pending',review_id=?,reject_reason=NULL,updated_at=? WHERE case_id=?",review,now(),CASE);
   this.db.run("UPDATE cases SET status='pending' WHERE id=?",CASE);
   audit(this.db,'A','submit',review);
   return draftDTO(this.db);
  });
 }
 approve(body:Record<string,unknown>){
  if(typeof body.reviewId!=='string'||!body.reviewId)return bad();
  const reviewId=body.reviewId;
  const existing=this.db.get('SELECT version FROM versions WHERE case_id=? AND source_id=? AND cause=\'approval\'',CASE,reviewId);
  if(existing)return versionDTO(this.db,existing.version);
  const draft=this.db.get('SELECT * FROM drafts WHERE case_id=?',CASE);
  const review=this.db.get('SELECT * FROM reviews WHERE case_id=? AND id=?',CASE,reviewId);
  if(!draft||draft.status!=='pending'||draft.review_id!==reviewId||review?.result!=='pending')fail(409,'INVALID_STATE','가장 최근 대기 중인 검토 요청이 아닙니다.');
  const version=this.db.tx(()=>{
   const items:DraftItem[]=JSON.parse(review!.items_json);
   const next=commitVersion(this.db,reviewId,'approval',items,previousRows(this.db,0,items),review!.markdown);
   this.db.run("UPDATE reviews SET result='approved',decided_at=? WHERE id=?",now(),reviewId);
   this.db.run("UPDATE drafts SET status='approved',based_on_version=?,updated_at=? WHERE case_id=?",next,now(),CASE);
   audit(this.db,'C','approve',reviewId);return next;
  });
  const response=versionDTO(this.db,version);
  this.launch(version);return response;
 }
 reject(body:Record<string,unknown>){
  if(typeof body.reviewId!=='string'||!body.reviewId||typeof body.reason!=='string'||!body.reason.trim())return bad();
  const id=body.reviewId,reason=redact(body.reason).trim();
  const d=this.db.get('SELECT * FROM drafts WHERE case_id=?',CASE),r=this.db.get('SELECT * FROM reviews WHERE case_id=? AND id=?',CASE,id);
  if(d?.status!=='pending'||d.review_id!==id||r?.result!=='pending')fail(409,'INVALID_STATE','가장 최근 대기 중인 검토 요청이 아닙니다.');
  return this.db.tx(()=>{
   this.db.run("UPDATE reviews SET result='rejected',reason=?,decided_at=? WHERE id=?",reason,now(),id);
   this.db.run("UPDATE drafts SET status='draft',review_id=NULL,reject_reason=?,updated_at=? WHERE case_id=?",reason,now(),CASE);
   this.db.run("UPDATE cases SET status='draft' WHERE id=?",CASE);
   audit(this.db,'C','reject',id);return draftDTO(this.db);
  });
 }
 launch(version:number){this.launchIndex(version);this.packageLaunch(version);}
 launchIndex(version:number){
  if(this.indexJobs.has(version))return;
  const id=CASE+':v'+version,start=Date.now();
  const job=(async()=>{
   try{
    const docs=approvedDocuments(this.db,version);
    const scope=await this.ai.librarian.scope('case-1-approved-v'+version,docs);
    this.db.run("UPDATE rag_indexes SET status='ready',agent_index_ref=?,doc_count=?,build_ms=?,ready_at=?,error=NULL WHERE id=?",scope.root,docs.length,Date.now()-start,now(),id);
   }catch{
    this.db.run("UPDATE rag_indexes SET status='failed',error='승인본 색인 생성 실패',build_ms=? WHERE id=?",Date.now()-start,id);
   }
  })().finally(()=>{this.indexJobs.delete(version);});
  this.indexJobs.set(version,job);
 }
 retryIndex(version:number){
  versionRow(this.db,version);const id=CASE+':v'+version,r=this.db.get('SELECT * FROM rag_indexes WHERE id=?',id);
  if(r?.status!=='failed'||this.indexJobs.has(version))fail(409,'INVALID_STATE');
  this.db.run("UPDATE rag_indexes SET status='building',attempt=attempt+1,error=NULL,ready_at=NULL,build_ms=NULL WHERE id=?",id);
  const response=versionDTO(this.db,version);this.launchIndex(version);return response;
 }
 async scope(version:number):Promise<Scope>{
  const row=this.db.get("SELECT * FROM rag_indexes WHERE case_id=? AND scope='approved' AND version=?",CASE,version);
  if(row?.status!=='ready')throw Error('index not ready');
  return this.ai.librarian.resume(row.agent_index_ref,approvedDocuments(this.db,version));
 }
 routes():Route[]{
  const base='/api/cases/:caseId';
  return[
   {method:'POST',path:base+'/submit',roles:'A',handle:()=>this.submit()},
   {method:'POST',path:base+'/approve',roles:'C',handle:async c=>this.approve(await json(c.req))},
   {method:'POST',path:base+'/reject',roles:'C',handle:async c=>this.reject(await json(c.req))},
   {method:'GET',path:base+'/versions/latest',roles:'ABC',handle:c=>{
    approveGate(this.db,c.role);const n=this.db.case().latestVersion;if(n===null)return missing();return versionDTO(this.db,n);
   }},
   {method:'GET',path:base+'/versions',roles:'ABC',handle:c=>{
    approveGate(this.db,c.role);return this.db.all('SELECT version FROM versions WHERE case_id=? ORDER BY version DESC',CASE).map(r=>versionDTO(this.db,r.version));
   }},
   {method:'POST',path:base+'/versions/:version/index/retry',roles:'C',handle:c=>{
    const v=Number(c.params.version);if(!Number.isSafeInteger(v)||v<1)return bad();return this.retryIndex(v);
   }},
  ];
 }
}
