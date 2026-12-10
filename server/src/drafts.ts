import {CASE,Store,now,uid,type Row} from './db.ts';
import {LABELS,REQUIRED,unknownValue,knowledgeDTO,rowsFor,sourceDTO} from './knowledge.ts';
import {bad,fail,locked,missing} from './http.ts';
import {redact} from './privacy.ts';
export type DraftItem={key:string;label:string;value:string|null;source:ReturnType<typeof sourceDTO>|null;state:'filled'|'empty'|'unknown';fileValue?:string|null;candidates?:ReturnType<typeof knowledgeDTO>[]};
export type BotStatus='ok'|'failed'|'running';
export const blank=(key:string):DraftItem=>({key,label:LABELS[key]??key,value:null,source:null,state:'empty'});
export const missingItems=(items:DraftItem[])=>REQUIRED.filter(k=>!items.some(i=>i.key===k&&i.state==='filled'&&!unknownValue(i.value)));
export function markdown(items:DraftItem[]){
 const lines=['# PJ-018 인수인계서',''];
 for(const i of items)lines.push('## '+i.label,'',i.value===null?'확인 필요':redact(i.value),'',i.source?'출처: '+(i.source.kind==='file'?(i.source.file??'자료')+(i.source.locator?' · '+i.source.locator:''):i.source.kind+' 작성'):'','');
 return lines.join('\n');
}
export function draftRow(db:Store):Row{
 const r=db.get('SELECT * FROM drafts WHERE case_id=?',CASE);
 if(!r)return missing();
 return r;
}
export function draftItems(db:Store):DraftItem[]{
 return JSON.parse(draftRow(db).items_json);
}
export function draftDTO(db:Store){
 const d=draftRow(db),items:DraftItem[]=JSON.parse(d.items_json),missing=missingItems(items);
 const questions=db.all('SELECT * FROM questions WHERE case_id=? ORDER BY created_at,id',CASE).map(q=>({id:q.id,itemKey:q.item_key,text:q.text,state:q.state}));
 return {status:d.status,reviewId:d.review_id,items,markdown:d.markdown,questions,basedOnVersion:d.based_on_version,
  ...(d.reject_reason?{rejectReason:d.reject_reason}:{}),botStatus:d.bot_status,...(d.bot_reason?{botReason:d.bot_reason}:{}),
  canSubmit:d.status==='draft'&&d.bot_status==='ok'&&missing.length===0,missingItems:missing};
}
export function saveDraft(db:Store,items:DraftItem[],botStatus:BotStatus='ok',reason:'timeout'|'error'|null=null){
 db.run(
  "INSERT INTO drafts(case_id,status,items_json,markdown,bot_status,bot_reason,updated_at) VALUES(?,'draft',?,?,?,?,?) ON CONFLICT(case_id) DO UPDATE SET items_json=excluded.items_json,markdown=excluded.markdown,bot_status=excluded.bot_status,bot_reason=excluded.bot_reason,updated_at=excluded.updated_at",
  CASE,JSON.stringify(items),markdown(items),botStatus,reason,now());
}
export function editable(db:Store,allowRunning=false){
 const d=draftRow(db);
 if(d.status!=='draft'||(!allowRunning&&d.bot_status==='running')||db.case().status!=='draft')locked();
 return d;
}
export function audit(db:Store,role:'A'|'C'|'B',action:string,targetId:string){db.run('INSERT INTO audit_logs(id,case_id,at,role,action,target_id) VALUES(?,?,?,?,?,?)',uid(),CASE,now(),role,action,targetId);}
export function upsertQuestion(db:Store,key:string,text:string,state:'resolved'|'open'|'answered'|'unknown',evidence?:unknown[],answer?:string|null){
 const old=db.get('SELECT * FROM questions WHERE case_id=? AND item_key=? ORDER BY created_at LIMIT 1',CASE,key);
 if(old){db.run('UPDATE questions SET text=?,state=?,evidence_json=?,answer=?,answered_at=? WHERE id=?',redact(text),state,evidence?JSON.stringify(evidence):null,answer??null,['answered','unknown'].includes(state)?now():null,old.id);return old.id;}
 const id=uid();
 db.run('INSERT INTO questions(id,case_id,item_key,text,state,evidence_json,answer,created_at,answered_at) VALUES(?,?,?,?,?,?,?,?,?)',id,CASE,key,redact(text),state,evidence?JSON.stringify(evidence):null,answer??null,now(),['answered','unknown'].includes(state)?now():null);
 return id;
}
export function setValue(db:Store,key:string,value:string|null,unknown=false,candidateId?:string){
 const items=draftItems(db);
 const i=items.findIndex(x=>x.key===key);if(i<0)return missing();
 const old=items[i],previous=old.value;
 const system=rowsFor(db,0,key).filter(r=>r.author_role==='system');
 if(candidateId){
  const r=system.find(x=>x.id===candidateId);
  if(!r)return missing();
  db.run("UPDATE knowledge_items SET confirmed_by_a=0,is_latest=0 WHERE case_id=? AND version=0 AND key=?",CASE,key);
  db.run('UPDATE knowledge_items SET confirmed_by_a=1,is_latest=1 WHERE id=?',r.id);
  items[i]={key,label:old.label,value:r.value,source:sourceDTO(r),state:unknownValue(r.value)?'empty':'filled',candidates:system.map(x=>knowledgeDTO({...x,confirmed_by_a:x.id===r.id,is_latest:x.id===r.id}))};
 }else{
  const clean=value===null?null:redact(value).trim();
  db.run("UPDATE knowledge_items SET is_latest=0,confirmed_by_a=0 WHERE case_id=? AND version=0 AND key=?",CASE,key);
  db.run("INSERT INTO knowledge_items(id,case_id,version,key,label,value,source_kind,previous_value,author_role,is_latest,confirmed_by_a,created_at) VALUES(?,?,0,?,?,?,'A',?,'A',1,1,?)",uid(),CASE,key,old.label,clean,previous,now());
  const fileValue=system.find(r=>r.is_latest)?.value??system[0]?.value??null;
  items[i]={key,label:old.label,value:clean,source:{kind:'A'},state:unknown||(!!clean&&unknownValue(clean))?'unknown':unknownValue(clean)?'empty':'filled',fileValue,candidates:system.map(knowledgeDTO)};
 }
 const q=db.get('SELECT * FROM questions WHERE case_id=? AND item_key=?',CASE,key);
 if(q){
  db.run('UPDATE questions SET state=?,answer=?,answered_at=? WHERE id=?',items[i].state==='filled'?'answered':items[i].state==='unknown'?'unknown':'open',items[i].value,items[i].state==='empty'?null:now(),q.id);
 }
 const d=draftRow(db);saveDraft(db,items,d.bot_status,d.bot_reason);
 audit(db,'A','edit_item',key);
 return draftDTO(db);
}
export function editItem(db:Store,key:string,body:Record<string,unknown>){
 editable(db);
 const hasValue=typeof body.value==='string',hasCandidate=typeof body.candidateId==='string'&&!!body.candidateId;
 if(hasValue===hasCandidate)return bad();
 return db.tx(()=>setValue(db,key,hasValue?String(body.value):null,false,hasCandidate?String(body.candidateId):undefined));
}
export function applyQuestionReply(db:Store,questionId:string,body:Record<string,unknown>){
 editable(db);
 const q=db.get('SELECT * FROM questions WHERE case_id=? AND id=?',CASE,questionId);
 if(!q)return missing();
 const unknown=body.unknown===true,answer=typeof body.answer==='string'?redact(body.answer).trim():'';
 if((unknown&&!!answer)||(!unknown&&!answer))return bad();
 const value=unknown?'모름':answer,state=unknown?'unknown':'answered';
 if(q.state===state&&q.answer===value)return draftDTO(db);
 return db.tx(()=>setValue(db,q.item_key,value,unknown));
}
