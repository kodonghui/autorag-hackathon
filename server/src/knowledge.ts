import {CASE,Store,now,type Row} from './db.ts';
import {type AIRuntime} from './ai.ts';
import {type Route,fail,bad,missing} from './http.ts';
import {sha256} from './qwen.ts';
import {redact} from './privacy.ts';
export const LABELS:Record<string,string>={
 customer:'고객사',po_number:'발주 번호',spec:'장비 사양',quantity:'장비 수량',delivery_date:'납품일',delivery_site:'납품 장소',unit_cost:'매입 단가',open_issues:'남은 이슈',
 extra_next_inspection:'다음 정기 점검 날짜와 담당',extra_maintenance_contract:'유지보수 계약 체결 여부'
};
export const REQUIRED=Object.keys(LABELS).slice(0,8);
export const sourceDTO=(r:Row)=>({kind:r.source_kind,...(r.source_file?{file:r.source_file}:{}),...(r.source_locator?{locator:r.source_locator}:{})});
export const knowledgeDTO=(r:Row)=>({key:r.key,label:r.label,value:r.value,date:r.decided_date,source:sourceDTO(r),previousValue:r.previous_value,reason:r.reason,id:r.id,isLatest:!!r.is_latest,confirmedByA:!!r.confirmed_by_a});
export const norm=(v:string)=>v.normalize('NFKC').replace(/[\s,₩]/g,'').toLowerCase();
export const unknownValue=(v:unknown)=>typeof v!=='string'||!v.trim()||/^(모름|미확인|알수없음|unknown|확인필요)(?:[.!?]|\([^)]*\))?$/.test(norm(v));
export function candidates(rows:Row[]){
 const system=rows.filter(r=>r.author_role==='system'&&r.value!==null);
 const confirmed=system.filter(r=>r.confirmed_by_a);
 const own=rows.find(r=>r.author_role==='A'&&r.is_latest);
 if(own)return {latest:own,conflict:false,candidates:system};
 if(confirmed.length)return {latest:confirmed[0],conflict:false,candidates:system};
 if(!system.length)return {latest:null,conflict:false,candidates:system};
 const values=new Set(system.map(r=>norm(r.value)));
 const preferred=(r:Row)=>Number(/최종|v2/i.test(r.source_file??''));
 const sorted=[...system].sort((a,b)=>String(b.decided_date??'').localeCompare(String(a.decided_date??''))||Number(!!b.previous_value)-Number(!!a.previous_value)||preferred(b)-preferred(a)||String(a.id).localeCompare(String(b.id)));
 const newest=sorted[0];
 // Repeated undated references to the *same* latest value are not a
 // conflicting decision. An undated different value still requires A.
 if(values.size>1&&system.some(r=>!r.decided_date&&norm(r.value)!==norm(newest.value)))return {latest:null,conflict:true,candidates:sorted};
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
const keyWords:Record<string,RegExp>={
 customer:/고객|고객사/,po_number:/발주\s*번호/,spec:/규격|사양|품목|CPU|RAM/,quantity:/수량|증설|변경\s*(전|후)/,
 delivery_date:/납품\s*(일|일자)|납기/,delivery_site:/납품\s*(장소|처)|설치\s*장소/,unit_cost:/매입|단가|장비\s*단가/,open_issues:/이슈|미결|보완/,
};
function exactValue(text:string,key:string,value:string){
 const clean=norm(value),hay=norm(text);
 if(key==='quantity'||key==='unit_cost'){
  const number=clean.replace(/(원|대|식|개)$/,'');
  if(/^\d+$/.test(number))return new RegExp('(?<!\\d)'+number+'(?!\\d)').test(hay);
 }
 return hay.includes(clean);
}
function locateEvidence(input:string,r:Extraction):string|null{
 const lines=input.split(/\r?\n/);
 const label=(line:string)=>line.match(/^\[([^\]]+)\]/)?.[1]??null;
 const quote=norm(r.quote);
 // Prefer the exact quoted text; additionally support the source locator
 // when spreadsheet rendering includes cell references absent in the quote.
 if(quote&&norm(input).includes(quote)&&exactValue(input,r.key,r.value)){
  const row=lines.find(l=>norm(l).includes(quote));
  return (row&&label(row))||(input.includes(r.locator)?r.locator:null)||'문서 본문';
 }
 for(let i=0;i<lines.length;i++){
  const line=lines[i],near=lines.slice(Math.max(0,i-2),i+3).join('\n');
  if(!exactValue(line,r.key,r.value)||!keyWords[r.key]?.test(near))continue;
  const loc=label(line);
  if(loc&&r.locator&&(norm(loc).includes(norm(r.locator))||norm(r.locator).includes(norm(loc))))return loc;
  // Literal value and key-context in the same source region establish a
  // verifiable candidate; locator is the actual parsed row, never invented.
  if(keyWords[r.key]?.test(line)||keyWords[r.key]?.test(r.quote))return loc??'문서 본문';
 }
 return null;
}
function validateExtraction(value:unknown):Extraction[]{
 if(!value||typeof value!=='object'||!Array.isArray((value as any).items))throw Error('invalid extraction schema');
 const result:Extraction[]=[];
 for(const r of (value as any).items){
  if(!r||typeof r.key!=='string'||!REQUIRED.includes(r.key)||typeof r.value!=='string'||!r.value.trim()||typeof r.quote!=='string'||!r.quote.trim()||typeof r.locator!=='string')throw Error('invalid extraction row');
  for(const n of ['date','previousValue','reason'])if(r[n]!==null&&typeof r[n]!=='string')throw Error('invalid extraction field');
  if(r.date!==null&&!/^\d{4}-\d{2}-\d{2}$/.test(r.date))throw Error('invalid effective date');
  let value=redact(r.value).trim();
  if(r.key==='quantity'&&/^\d+\s*(대|식|개)?$/.test(value))value=value.match(/^\d+/)![0];
  if(r.key==='unit_cost'&&/^[\d,\s]+원?$/.test(value))value=value.replace(/[^\d]/g,'');
  result.push({key:r.key,value,date:r.date,previousValue:r.previousValue===null?null:redact(r.previousValue),reason:r.reason===null?null:redact(r.reason),quote:redact(r.quote),locator:redact(r.locator)});
 }
 return result;
}
export async function extractKnowledge(db:Store,ai:AIRuntime,file:Row,text:string,traceId:string){
 const input=redact(text);const reply=await ai.model({traceId,graph:'extract',node:'extract_knowledge',scope:'work',version:0},{
  task:'extract-pj018',inputId:file.id,input:'파일: '+file.name+'\n'+input,json:true,maxTokens:4096,
  instruction:`파일에서 다음 고정 키에 대해 근거가 명확한 업무 사실만 JSON {"items":[{"key":"quantity","value":"6","date":null,"previousValue":null,"reason":null,"quote":"원문 그대로 인용","locator":"원문 표시 위치"}]} 형식으로 추출. 키/라벨: ${JSON.stringify(Object.fromEntries(REQUIRED.map(k=>[k,LABELS[k]])))}.
- 한 파일에서 같은 키의 현재 값과 이전 값이 명시되면 이전 값·변경 이유를 기록. 확정 또는 승인된 사실만, 제안만 된 값은 제외.
- date는 해당 값이 결정/확정된 날짜(YYYY-MM-DD), 명시되지 않으면 null. 견적·발주·검수처럼 확정 사실을 기록한 업무 문서에 명시된 문서일은 그 기록의 결정 날짜로 사용 가능. 업로드일/납품 예정일/메일 수신일을 결정일로 추정하지 말 것. 명시된 발주·회의·변경 확정일을 우선.
- 매출견적 제안본 또는 변경 요청/제안 메일은 확정 여부가 명시되지 않으면 제안으로 처리하고 추출에서 제외. 기존 총판 견적과 변경 후 확정 견적은 서로 다른 날짜의 후보로 추출.
- spec은 원문에 있는 장비 규격 값, unit_cost는 매입 단가만(발주서/총판 견적), 매출 단가와 공급가 금지. open_issues는 남은 이슈가 명시된 경우만. 유지보수 견적이나 계획을 계약 체결로 해석하지 않음.
- quote는 원문에 연속적으로 존재하는 값과 관련 문구를 그대로 복사. locator는 [쪽/문단/행] 표시를 사용. 값·날짜·이전값·이유를 원문 밖에서 생성하지 말 것. 근거 없으면 해당 행 생략, 빈 결과 items:[] 허용.`,
  validate:validateExtraction
 });
 const documentNorm=norm(input);
 let unsupported=0;
 const valid=reply.value.flatMap(r=>{
  const locator=locateEvidence(input,r);
  if(!locator)return [];
  if(r.key==='unit_cost'&&!/(총판|발주|매입)/.test(file.name)&&!/(매입\s*단가)/.test(r.quote)){unsupported++;return [];}
  // Technical specification is distinct from a product/model name.
  if(r.key==='spec'&&!/(CPU|RAM|SSD|HDD|코어|메모리|스토리지|규격|사양)/i.test(r.value)){unsupported++;return [];}
  if(unknownValue(r.value))return [];
  return [{...r,locator}];
 });
 if(reply.value.length>unsupported&&valid.length===0)throw Error('no evidence verified');
 db.tx(()=>{
  // Retry replaces this source's extraction atomically, not duplicate rows.
  db.run("DELETE FROM knowledge_items WHERE case_id=? AND version=0 AND author_role='system' AND id LIKE ?",CASE,file.id+':%');
  for(const r of valid){
   const id=file.id+':'+sha256(JSON.stringify([r.key,r.value,r.quote,r.date])).slice(0,20);
   const explicitRecordDate=/문서일\s*[:：]\s*(\d{4}-\d{2}-\d{2})/.exec(input)?.[1]??null;
   const datedRecord=/(총판견적|발주서|검수확인|구축계획|납품요청|납품확인|매출견적|정기점검|유지보수견적_최종)/.test(file.name);
   const date=r.date&&documentNorm.includes(norm(r.date))?r.date:(datedRecord?explicitRecordDate:null);
   const previous=r.previousValue&&documentNorm.includes(norm(r.previousValue))?r.previousValue:null;
   const reason=r.reason&&documentNorm.includes(norm(r.reason))?r.reason:null;
   const locator=r.locator;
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
