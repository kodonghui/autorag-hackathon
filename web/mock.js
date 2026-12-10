// TASK-W01: named OpenAPI examples + a stateful session for the PJ-018 loop.
import fixture from './fixtures.js';
import { ApiError } from './api.js';
export const example = (id, code='200', name='normal') => structuredClone(fixture[id]?.[code]?.[name]);
const initial = () => ({
  case: {...example('api02'), status:'collecting', collectionClosed:false, latestVersion:null, searchableVersion:null},
  files:[], draft:null, knowledge:[], versions:[], inquiries:[], notices:[], answers:[], audit:[], serial:0
});
let state = initial();
export function resetMock() { state=initial(); }
const fail=(status,code,message,items=[])=>{throw new ApiError(message,status,code,items);};
const roleCheck=(role,allowed)=>{if(!['A','B','C'].includes(role))fail(400,'BAD_REQUEST','역할을 확인해 주세요.'); if(!allowed.includes(role))fail(403,'FORBIDDEN_ROLE','현재 역할은 이 작업을 할 수 없습니다.');};
const approved=(role)=>{if(!state.case.latestVersion)fail(role==='B'?403:404,role==='B'?'NOT_APPROVED':'NOT_FOUND','아직 승인된 인수인계서가 없습니다.');};
const pause=(ms)=>new Promise(r=>setTimeout(r,ms));
const copy=(x)=>structuredClone(x);
export async function mockRequest(role,path,{method='GET',json={},form,signal}={}) {
  await pause(60);
  if(signal?.aborted)throw new DOMException('Aborted','AbortError');
  roleCheck(role,'ABC');
  const url=new URL(path,'http://localhost');
  if(url.pathname==='/api/health')return example('api01');
  if(!url.pathname.startsWith('/api/cases/case-1'))fail(404,'NOT_FOUND','건을 찾을 수 없습니다.');
  const suffix=url.pathname.slice('/api/cases/case-1'.length);
  if(!suffix && method==='GET')return copy(state.case);
  return copy(await handle(role,suffix,method,json ?? {},form,url.searchParams));
}
async function handle(role,path,method,json,form,q){
  if(path==='/files'){
    roleCheck(role,method==='POST'?'A':'AC');
    if(method==='GET')return state.files;
    if(state.case.collectionClosed)fail(409,'COLLECTION_CLOSED','수집이 끝나 자료를 추가할 수 없습니다.');
    const files=form?.getAll('files[]')||[];
    if(!files.length)fail(400,'BAD_REQUEST','자료를 선택해 주세요.');
    const accepted=[],rejected=[];
    for(const file of files){
      const type=file.name.split('.').at(-1).toLowerCase();
      if(!['xlsx','docx','pdf','eml','hwpx','pptx'].includes(type)){rejected.push({name:file.name,reason:'unsupported_type'});continue;}
      const row={id:'file-'+(++state.serial),name:file.name,type,stage:'uploaded',status:'queued'};
      state.files.push(row);accepted.push(row);
    }
    return {accepted,rejected};
  }
  if(path==='/collect/close'&&method==='POST'){
    roleCheck(role,'A');
    if(state.case.collectionClosed)fail(409,'COLLECTION_CLOSED','이미 자료 수집을 끝냈습니다.');
    if(!state.files.length)fail(400,'BAD_REQUEST','수집할 자료가 없습니다.');
    state.case.collectionClosed=true;state.case.status='processing';
    const res={status:'processing',files:copy(state.files)};
    processFiles(state.files);
    return res;
  }
  const fileRetry=path.match(/^\/files\/([^/]+)\/retry$/);
  if(fileRetry&&method==='POST'){
    roleCheck(role,'A');const f=state.files.find(x=>x.id===decodeURIComponent(fileRetry[1]));
    if(!f)fail(404,'NOT_FOUND','파일을 찾지 못했습니다.');
    if(f.status!=='failed')fail(409,'INVALID_STATE','실패한 파일만 다시 처리할 수 있습니다.');
    delete f.error;f.status='processing';state.case.status='processing';processFiles([f],true);return f;
  }
  if(path==='/draft'&&method==='GET'){
    roleCheck(role,'AC');
    if(!state.draft)fail(404,'NOT_FOUND','초안이 아직 생성되지 않았습니다.');
    return state.draft;
  }
  if(path==='/knowledge'&&method==='GET'){
    if(q.get('version')==='work'){roleCheck(role,'AC');return state.knowledge;}
    approved(role);
    const v=state.versions.find(x=>x.version===Number(q.get('version')));
    if(!v)fail(404,'NOT_FOUND','버전을 찾지 못했습니다.');
    return v.items.map((item,i)=>({key:item.key,label:item.label,value:item.value,date:null,source:item.source||{kind:'A'},previousValue:null,reason:null,id:'kv'+v.version+'-'+i,isLatest:true,confirmedByA:item.source?.kind==='A'}));
  }
  if(path==='/draft'&&method==='POST'){
    roleCheck(role,'A');editable();
    if(!state.draft||state.files.some(f=>f.status!=='done'))fail(409,'INVALID_STATE','자료 처리를 먼저 완료해 주세요.');
    state.draft.botStatus='running';delete state.draft.botReason;const run=state;
    setTimeout(()=>{if(state===run){state.draft.botStatus='ok';updateDraft();}},1200);
    return updateDraft();
  }
  const edit=path.match(/^\/draft\/items\/([^/]+)$/);
  if(edit&&method==='PATCH'){
    roleCheck(role,'A');editable();
    const item=state.draft.items.find(x=>x.key===decodeURIComponent(edit[1]));
    if(!item)fail(404,'NOT_FOUND','항목을 찾지 못했습니다.');
    if(json.candidateId){
      const candidate=item.candidates?.find(x=>x.id===json.candidateId);
      if(!candidate)fail(404,'NOT_FOUND','후보를 찾지 못했습니다.');
      candidate.confirmedByA=true;item.value=candidate.value;item.source=candidate.source;item.state=item.value?'filled':'empty';
      const k=state.knowledge.find(x=>x.id===candidate.id);if(k)k.confirmedByA=true;
    }else if(typeof json.value==='string'){
      if(item.source?.kind==='file'&&item.value!=null)item.fileValue=item.value;
      item.value=json.value.trim()||null;item.source=item.value?{kind:'A'}:null;item.state=item.value?'filled':'empty';
    }else fail(400,'BAD_REQUEST','수정 값을 확인해 주세요.');
    audit('A','edit_item',item.key);
    return updateDraft();
  }
  const question=path.match(/^\/questions\/([^/]+)\/answer$/);
  if(question&&method==='POST'){
    roleCheck(role,'A');editable();
    const q=state.draft.questions.find(x=>x.id===decodeURIComponent(question[1]));
    if(!q)fail(404,'NOT_FOUND','질문을 찾지 못했습니다.');
    if(!(json.unknown===true)||json.answer!==undefined){if(typeof json.answer!=='string'||!json.answer.trim()||json.unknown===true)fail(400,'BAD_REQUEST','답변을 확인해 주세요.');}
    let item=state.draft.items.find(x=>x.key===q.itemKey);
    if(!item){item={key:q.itemKey,label:q.text,value:null,source:null,state:'empty'};state.draft.items.push(item);}
    item.value=json.unknown?'모름':json.answer.trim();item.source={kind:'A'};item.state=json.unknown?'unknown':'filled';q.state=json.unknown?'unknown':'answered';
    return updateDraft();
  }
  if(path==='/submit'&&method==='POST'){
    roleCheck(role,'A');editable();updateDraft();
    if(state.draft.missingItems.length)fail(422,'MISSING_ITEMS','필수 항목을 채워 주세요.',state.draft.missingItems);
    if(state.draft.botStatus!=='ok')fail(409,'INVALID_STATE','초안 생성을 먼저 완료해 주세요.');
    state.draft.status='pending';state.draft.reviewId='review-'+(++state.serial);state.case.status='pending';audit('A','submit',state.draft.reviewId);return updateDraft();
  }
  fail(404,'NOT_FOUND','아직 자료가 없습니다.');
}
async function processFiles(files,retry=false){
  const run=state;
  for(const stage of ['masked','indexed','extracted']){
    await pause(500);
    if(state!==run)return;
    for(const file of files){
      if(file.status==='failed')continue;
      if(!retry&&stage==='indexed'&&file.name.includes('실패')){file.status='failed';file.error='자료 색인 실패';continue;}
      file.stage=stage;file.status=stage==='extracted'?'done':'processing';
    }
  }
  await pause(500);
  if(state===run&&!state.files.some(f=>f.status!=='done'))finishCollection();
}
const fixed=[
 ['customer','고객사·사업명','PJ-018 인프라 구축','PJ-018_구축계획_최종.pdf'],
 ['po_number','발주 번호','PJ-018-PO','PJ-018_발주서_최종.xlsx'],
 ['spec','장비 사양','Lunet U920 · CPU 48코어 / RAM 512GB / SSD 3.2TB','PJ-018_총판견적_최종.xlsx'],
 ['quantity','장비 수량','6','PJ-018_변경협의_v2.eml'],
 ['delivery_date','납품일','2026-04-17','PJ-018_WBS_최종.xlsx'],
 ['delivery_site','납품 장소','프로젝트 지정 납품 장소','PJ-018_납품요청_최종.hwpx'],
 ['unit_cost','매입 단가','35,149,030원','PJ-018_총판견적_최종.xlsx'],
 ['open_issues','진행 중 이슈·다음 할 일',null,null]
];
function finishCollection(){
  if(state.draft)return;
  state.case.status='draft';const draft=example('api08','200','unfilled');
  const candidates=[
    {...example('api06')[0],source:{kind:'file',file:'PJ-018_변경협의_v2.eml'},confirmedByA:false,reason:'고객의 추가 업무 노드 요청으로 장비 한 식 증설'},
    {...example('api06')[0],id:'k0',value:'5',date:'2026-04-02',source:{kind:'file',file:'PJ-018_발주서_최종.xlsx'},previousValue:null,reason:null,isLatest:false,confirmedByA:false}
  ];
  state.knowledge=fixed.filter(x=>x[2]!=null&&x[0]!=='quantity').map(([key,label,value,file],i)=>({key,label,value,date:null,source:{kind:'file',file},previousValue:null,reason:null,id:'k-'+i,isLatest:true,confirmedByA:false})).concat(candidates);
  draft.items=fixed.map(([key,label,value,file])=>({key,label,value,source:file?{kind:'file',file}:null,state:value?'filled':'empty',...(key==='quantity'?{candidates:copy(candidates)}:{})}));
  draft.questions.unshift({id:'q-po',itemKey:'po_number',text:'발주 번호 확인',state:'resolved'});
  draft.questions.push({id:'q-issues',itemKey:'open_issues',text:'진행 중 이슈나 다음 할 일이 있나요?',state:'open'});
  state.draft=draft;updateDraft();
}
function editable(){
  if(!state.draft)fail(404,'NOT_FOUND','초안을 찾지 못했습니다.');
  if(state.draft.status!=='draft'||state.draft.botStatus==='running')fail(409,'LOCKED','현재 초안을 고칠 수 없습니다.');
}
function updateDraft(){
  const d=state.draft;
  d.missingItems=fixed.filter(([k])=>!d.items.some(i=>i.key===k&&i.state==='filled'&&i.value?.trim())).map(x=>x[0]);
  d.canSubmit=d.status==='draft'&&!d.missingItems.length&&d.botStatus==='ok';
  d.markdown='# PJ-018 인수인계서\n\n'+d.items.map(i=>'## '+i.label+'\n'+(i.value??'미확인')+'\n').join('\n');
  return d;
}
function audit(role,action,targetId){state.audit.push({at:new Date().toISOString(),role,action,targetId});}
