import {CASE,Store,now,type Row} from './db.ts';
import {type AIRuntime} from './ai.ts';
import {type Route,fail,bad,missing} from './http.ts';
import {sha256} from './qwen.ts';
import {redact} from './privacy.ts';
export const LABELS:Record<string,string>={
 customer:'고객사',po_number:'발주 번호',spec:'장비·규격',quantity:'장비 수량',delivery_date:'납품일',delivery_site:'납품 장소',unit_cost:'매입 단가',open_issues:'남은 이슈',
 extra_next_inspection:'다음 정기 점검 날짜와 담당',extra_maintenance_contract:'유지보수 계약 체결 여부'
};
export const REQUIRED=Object.keys(LABELS).slice(0,8);
export const sourceDTO=(r:Row)=>({kind:r.source_kind,...(r.source_file?{file:r.source_file}:{}),...(r.source_locator?{locator:r.source_locator}:{})});
export const knowledgeDTO=(r:Row)=>({key:r.key,label:r.label,value:r.value,date:r.decided_date,source:sourceDTO(r),previousValue:r.previous_value,reason:r.reason,id:r.id,isLatest:!!r.is_latest,confirmedByA:!!r.confirmed_by_a});
export const norm=(v:string)=>v.normalize('NFKC').replace(/[\s,₩]/g,'').toLowerCase();
export const unknownValue=(v:unknown)=>typeof v!=='string'||!v.trim()||['모름','미확인','알수없음','unknown','확인필요'].includes(norm(v));
export function candidates(rows:Row[]){
 const system=rows.filter(r=>r.author_role==='system'&&r.value!==null);
 const confirmed=system.filter(r=>r.confirmed_by_a);
 const own=rows.find(r=>r.author_role==='A'&&r.is_latest);
 if(own)return {latest:own,conflict:false,candidates:system};
 if(confirmed.length)return {latest:confirmed[0],conflict:false,candidates:system};
 if(!system.length)return {latest:null,conflict:false,candidates:system};
 const values=new Set(system.map(r=>norm(r.value)));
 const sorted=[...system].sort((a,b)=>String(b.decided_date??'').localeCompare(String(a.decided_date??''))||Number(!!b.previous_value)-Number(!!a.previous_value)||String(a.id).localeCompare(String(b.id)));
 if(values.size>1&&system.some(r=>!r.decided_date))return {latest:null,conflict:true,candidates:sorted};
 const newest=sorted[0];
 if(sorted.some(r=>r.decided_date===newest.decided_date&&norm(r.value)!==norm(newest.value)))return {latest:null,conflict:true,candidates:sorted};
 // Prefer the dated change record when other documents repeat the same value without
 // recording a new decision. Its prior value/reason remain linked to that source.
 const changed=sorted.find(r=>norm(r.value)===norm(newest.value)&&r.previous_value&&r.reason);
 return {latest:changed??newest,conflict:false,candidates:sorted};
}
export function rowsFor(db:Store,version=0,key?:string){
 return key?db.all('SELECT * FROM knowledge_items WHERE case_id=? AND version=? AND key=? ORDER BY decided_date DESC,created_at DESC,id',CASE,version,key):
 db.all('SELECT * FROM knowledge_items WHERE case_id=? AND version=? ORDER BY key,decided_date DESC,created_at DESC,id',CASE,version);
}
export function recalc(db:Store){
 for(const key of Object.keys(LABELS)){
  const result=candidates(rowsFor(db,0,key));
  db.run("UPDATE knowledge_items SET is_latest=0 WHERE case_id=? AND version=0 AND key=? AND author_role='system'",CASE,key);
  if(result.latest?.author_role==='system')db.run('UPDATE knowledge_items SET is_latest=1 WHERE id=?',result.latest.id);
 }
}
type Extraction={key:string;value:string;date:string|null;previousValue:string|null;reason:string|null;quote:string;locator:string;};
function validateExtraction(value:unknown):Extraction[]{
 if(!value||typeof value!=='object'||!Array.isArray((value as any).items))throw Error('invalid extraction schema');
 const result:Extraction[]=[];
 for(const r of (value as any).items){
  if(!r||typeof r.key!=='string'||!REQUIRED.includes(r.key)||typeof r.value!=='string'||!r.value.trim()||typeof r.quote!=='string'||!r.quote.trim()||typeof r.locator!=='string')throw Error('invalid extraction row');
  for(const n of ['date','previousValue','reason'])if(r[n]!==null&&typeof r[n]!=='string')throw Error('invalid extraction field');
  if(r.date!==null&&!/^\d{4}-\d{2}-\d{2}$/.test(r.date))throw Error('invalid effective date');
  result.push({key:r.key,value:redact(r.value).trim(),date:r.date,previousValue:r.previousValue===null?null:redact(r.previousValue),reason:r.reason===null?null:redact(r.reason),quote:redact(r.quote),locator:redact(r.locator)});
 }
 return result;
}
export async function extractKnowledge(db:Store,ai:AIRuntime,file:Row,text:string,traceId:string){
 const input=redact(text);const reply=await ai.model({traceId,graph:'extract',node:'extract_knowledge',scope:'work',version:0},{
  task:'extract-pj018',inputId:file.id,input:'파일: '+file.name+'\n'+input,json:true,maxTokens:4096,
  instruction:`파일에서 다음 고정 키에 대해 근거가 명확한 업무 사실만 JSON {"items":[{"key":"quantity","value":"6","date":null,"previousValue":null,"reason":null,"quote":"원문 그대로 인용","locator":"원문 표시 위치"}]} 형식으로 추출. 키/라벨: ${JSON.stringify(Object.fromEntries(REQUIRED.map(k=>[k,LABELS[k]])))}.
- 한 파일에서 같은 키의 현재 값과 이전 값이 명시되면 이전 값·변경 이유를 기록. 확정 또는 승인된 사실만, 제안만 된 값은 제외.
- date는 해당 값이 결정/확정된 날짜(YYYY-MM-DD), 명시되지 않으면 null. 납품일/문서작성일/메일 수신일을 결정일로 추정하지 말 것. 명시된 발주·회의·변경 확정일은 사용 가능.
- spec은 원문에 있는 장비 규격 값, unit_cost는 매입 단가만(발주서/총판 견적), 매출 단가와 공급가 금지. open_issues는 남은 이슈가 명시된 경우만. 유지보수 견적이나 계획을 계약 체결로 해석하지 않음.
- quote는 원문에 연속적으로 존재하는 값과 관련 문구를 그대로 복사. locator는 [쪽/문단/행] 표시를 사용. 값·날짜·이전값·이유를 원문 밖에서 생성하지 말 것. 근거 없으면 해당 행 생략, 빈 결과 items:[] 허용.`,
  validate:validateExtraction
 });
 const documentNorm=norm(input);
 const valid=reply.value.filter(r=>{
  if(!documentNorm.includes(norm(r.quote))||!documentNorm.includes(norm(r.value)))return false;
  if(r.key==='unit_cost'&&!/(총판|발주|매입)/.test(file.name)&&!/(매입\s*단가)/.test(r.quote))return false;
  if(unknownValue(r.value))return false;
  return true;
 });
 if(reply.value.length&&valid.length===0)throw Error('no evidence verified');
 db.tx(()=>{
  for(const r of valid){
   const id=file.id+':'+sha256(JSON.stringify([r.key,r.value,r.quote,r.date])).slice(0,20);
   const date=r.date&&documentNorm.includes(norm(r.date))?r.date:null;
   const previous=r.previousValue&&documentNorm.includes(norm(r.previousValue))?r.previousValue:null;
   const reason=r.reason&&documentNorm.includes(norm(r.reason))?r.reason:null;
   const locator= input.includes(r.locator)?r.locator:(input.split('\n').find(l=>norm(l).includes(norm(r.quote)))?.match(/^\[([^\]]+)\]/)?.[1]??'문서 본문');
   db.run(`INSERT OR IGNORE INTO knowledge_items(id,case_id,version,key,label,value,decided_date,source_kind,source_file,source_locator,previous_value,reason,author_role,created_at) VALUES(?,?,0,?,?,?,?,'file',?,?,?,?,'system',?)`,id,CASE,r.key,LABELS[r.key],r.value,date,file.name,locator,previous,reason,now());
  }
  recalc(db);
 });
}
export function approveGate(db:Store,role:string){
 if(role==='B'&&db.case().latestVersion===null)fail(403,'NOT_APPROVED','승인된 인수인계서가 없습니다.');
}
export function parseVersion(raw:string|null,allowWork=false):number{
 if(raw==='work'&&allowWork)return 0;
 if(raw===null||!/^\d+$/.test(raw)||Number(raw)<1||!Number.isSafeInteger(Number(raw)))return bad();
 return Number(raw);
}
export function knowledgeRoutes(db:Store):Route[]{
 return [{method:'GET',path:'/api/cases/:caseId/knowledge',roles:'ABC',handle:c=>{
  approveGate(db,c.role);const version=parseVersion(c.url.searchParams.get('version'),true);
  if(version===0&&c.role==='B')fail(403,'FORBIDDEN_ROLE');
  if(version>0&&!db.get('SELECT version FROM versions WHERE case_id=? AND version=?',CASE,version))missing();
  return rowsFor(db,version).map(knowledgeDTO);
 }}];
}
