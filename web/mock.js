// TASK-W01: named OpenAPI examples + a stateful session for the PJ-018 loop.
import fixture from './fixtures.js';
import { ApiError } from './api.js';
import { zipBlob } from './mock-zip.js';
export const example = (id, code='200', name='normal') => structuredClone(fixture[id]?.[code]?.[name]);
const initial = () => ({
  case: {...example('api02'), status:'collecting', collectionClosed:false, latestVersion:null, searchableVersion:null},
  files:[], draft:null, knowledge:[], versions:[], inquiries:[], notices:[], answers:[], audit:[], approvedReviews:{}, serial:0
});
let state = initial();
export function resetMock() { state=initial(); }
// Scenario injection is available only from the mock module for regression tests.
export function failMockBuild(version,kind){
  const v=state.versions.find(x=>x.version===version);
  if(!v||!['index','package'].includes(kind))throw Error('Unknown mock build');
  v[kind+'Status']='failed';v[kind+'Error']=kind==='index'?'색인 생성 실패':'패키지 생성 실패';
  if(kind==='package')v.packageUrl=null;
  else state.case.searchableVersion=Math.max(0,...state.versions.filter(x=>x.indexStatus==='ready').map(x=>x.version))||null;
}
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
    delete f.error;f.stage='masked';f.status='processing';state.case.status='processing';processFiles([f],true);return f;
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
  if(path==='/approve'&&method==='POST'){
    roleCheck(role,'C');
    if(!json.reviewId)fail(400,'BAD_REQUEST','검토 ID가 필요합니다.');
    if(state.approvedReviews[json.reviewId])return state.versions.find(v=>v.version===state.approvedReviews[json.reviewId]);
    pendingReview(json.reviewId);
    const version=createVersion(state.draft.items,'approval');
    state.approvedReviews[json.reviewId]=version.version;state.draft.status='approved';updateDraft();audit('C','approve',json.reviewId);return version;
  }
  if(path==='/reject'&&method==='POST'){
    roleCheck(role,'C');
    if(!json.reason?.trim()||!json.reviewId)fail(400,'BAD_REQUEST','반려 사유와 검토 ID가 필요합니다.');
    pendingReview(json.reviewId);
    state.draft.status='draft';state.draft.rejectReason=json.reason.trim();state.draft.reviewId=null;state.case.status='draft';
    audit('C','reject',json.reviewId);return updateDraft();
  }
  if(path==='/versions/latest'&&method==='GET'){
    approved(role);return state.versions.at(-1);
  }
  if(path==='/versions'&&method==='GET'){
    if(role==='B')approved(role);
    return [...state.versions].reverse();
  }
  if((path==='/package'||path==='/handover.md')&&method==='GET'){
    roleCheck(role,'BC');if(!state.case.latestVersion)fail(403,'NOT_APPROVED','아직 승인된 인수인계서가 없습니다.');
    const v=state.versions.find(x=>x.version===Number(q.get('version')));
    if(!v)fail(404,'NOT_FOUND','버전을 찾지 못했습니다.');
    if(path==='/handover.md')return new Blob([v.markdown],{type:'text/markdown;charset=utf-8'});
    if(v.packageStatus!=='ready')fail(409,'PACKAGE_NOT_READY','패키지가 아직 준비되지 않았습니다.');
    const doc=v.markdown;
    return zipBlob([
      ['agent.md','# 인수인계 에이전트\n승인본 '+v.version+'의 업무 지식을 참조합니다.\n'],
      ['role.md','# 역할\n후임자 업무 인수인계를 지원합니다.\n'],
      ['reference.md','# 참조\n인수인계서.md\n'],
      ['skill.md','# 절차\n승인된 자료의 근거로만 답합니다.\n'],
      ['인수인계서.md',doc],
      ['install.sh','#!/bin/sh\nset -eu\nmkdir -p .claude\ncp agent.md CLAUDE.md\ncp role.md reference.md skill.md 인수인계서.md .claude/\n'],
      ['install.ps1','New-Item -ItemType Directory -Force .claude | Out-Null\nCopy-Item agent.md CLAUDE.md\nCopy-Item role.md,reference.md,skill.md,인수인계서.md .claude\n']
    ]);
  }
  const retryBuild=path.match(/^\/versions\/(\d+)\/(index|package)\/retry$/);
  if(retryBuild&&method==='POST'){
    roleCheck(role,'C');
    const v=state.versions.find(x=>x.version===Number(retryBuild[1])),kind=retryBuild[2];
    if(!v)fail(404,'NOT_FOUND','버전을 찾지 못했습니다.');
    if(v[kind+'Status']!=='failed')fail(409,'INVALID_STATE','실패한 작업만 다시 처리할 수 있습니다.');
    v[kind+'Status']='building';delete v[kind+'Error'];scheduleBuild(v,kind);
    return v;
  }
  if(path==='/audit'&&method==='GET'){
    roleCheck(role,'C');return [...state.audit].reverse();
  }
  if(path==='/inquiries'&&method==='GET'){
    roleCheck(role,'BC');if(role==='B')approved(role);
    return state.inquiries.filter(i=>!q.get('status')||q.get('status')===i.status);
  }
  if(path==='/ask'&&method==='POST'){
    roleCheck(role,'B');approved(role);
    if(typeof json.question!=='string'||!json.question.trim())fail(400,'BAD_REQUEST','질문을 입력해 주세요.');
    const question=json.question.trim(),version=state.case.searchableVersion,latestVersion=state.case.latestVersion;
    await pause(550);
    const snap=state.versions.find(v=>v.version===version);
    let a;
    if(!snap){a=example('api16','200','index_building');if(state.versions.at(-1).indexStatus==='failed')a.reason='index_failed';}
    else if(/날씨|주식|스포츠|음악/.test(question))a=example('api16','200','out_of_scope');
    else if(/검색 실패|시간 초과/.test(question))a=example('api16','200','failed');
    else{
      const key=/유지보수|계약 체결/.test(question)?'extra_maintenance_contract':/정기 점검|점검 날짜/.test(question)?'extra_next_inspection':/발주/.test(question)?'po_number':/수량|몇 대|몇 식/.test(question)?'quantity':/매입 단가/.test(question)?'unit_cost':/납품일/.test(question)?'delivery_date':null;
      const item=snap.items.find(i=>i.key===key&&i.state==='filled'&&i.value!=null&&i.value!=='모름')||snap.items.find(i=>i.label===question&&i.state==='filled');
      if(item){
        a=example('api16');a.text=item.value;
        const e={id:'e-'+(++state.serial),sourceKind:item.source?.kind||'C',itemKey:item.key,snippet:item.value};
        if(item.source?.file)e.file=item.source.file;if(item.source?.locator)e.locator=item.source.locator;
        a.evidence=[e];a.trace.autorag.evidenceIds=[e.id];
      }else a=example('api16','200','unknown');
    }
    a.id='answer-'+(++state.serial);a.version=version??latestVersion;a.latestVersion=latestVersion;
    if(a.trace.autorag.called)a.trace.autorag.query=question;
    a.trace.requestTraceId='mock-'+a.id;
    state.answers.push({answer:a,question});
    return a;
  }
  if(path==='/inquiries'&&method==='POST'){
    roleCheck(role,'B');approved(role);
    const old=state.inquiries.find(i=>i.answerId===json.answerId);if(old)return old;
    const row=state.answers.find(x=>x.answer.id===json.answerId);
    if(!row)fail(404,'NOT_FOUND','답변을 찾지 못했습니다.');
    if(row.answer.status!=='unknown')fail(400,'BAD_REQUEST','모름 답변만 문의할 수 있습니다.');
    if(row.question.includes('문의 실패'))return example('api17','200','failed');
    const i={...example('api17'),id:'inquiry-'+(++state.serial),question:row.question,draft:row.question+' 내용을 확인해 주세요.',answerId:row.answer.id};
    state.inquiries.push(i);return i;
  }
  if(path==='/notifications'&&method==='GET'){
    roleCheck(role,'B');approved(role);return state.notices;
  }
  const readNotice=path.match(/^\/notifications\/([^/]+)\/read$/);
  if(readNotice&&method==='POST'){
    roleCheck(role,'B');approved(role);
    const n=state.notices.find(x=>x.id===decodeURIComponent(readNotice[1]));if(!n)fail(404,'NOT_FOUND','알림을 찾지 못했습니다.');n.read=true;return {ok:true};
  }
  const inquiryAnswer=path.match(/^\/inquiries\/([^/]+)\/answer$/);
  if(inquiryAnswer&&method==='POST'){
    roleCheck(role,'C');
    const i=state.inquiries.find(x=>x.id===decodeURIComponent(inquiryAnswer[1]));
    if(!i)fail(404,'NOT_FOUND','문의를 찾지 못했습니다.');
    if(i.status==='answered')return {inquiry:i,version:state.versions.find(v=>v.version===i.version)};
    if(!json.answer?.trim())fail(400,'BAD_REQUEST','답변을 입력해 주세요.');
    if(json.itemKey&&!json.reason?.trim())fail(400,'BAD_REQUEST','기존 항목의 변경 이유를 입력해 주세요.');
    const items=copy(state.versions.at(-1).items);
    let item=items.find(x=>x.key===json.itemKey);
    if(json.itemKey&&!item)fail(404,'NOT_FOUND','항목을 찾지 못했습니다.');
    if(!item){item={key:'extra_inquiry_'+i.id,label:i.question,value:null,source:null,state:'empty'};items.push(item);}
    item.value=json.answer.trim();item.source={kind:'C'};item.state='filled';
    const version=createVersion(items,'inquiry');
    Object.assign(i,{status:'answered',answer:item.value,answeredAt:new Date().toISOString(),version:version.version});
    state.notices.push({id:'notice-'+version.version,type:'knowledge_updated',version:version.version,read:false});
    audit('C','answer_inquiry',i.id);return {inquiry:i,version};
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
function pendingReview(id){
  if(state.draft?.status!=='pending'||state.draft.reviewId!==id)fail(409,'INVALID_STATE','최신 검토 요청을 다시 확인해 주세요.');
}
function createVersion(items,cause){
  const version=(state.case.latestVersion||0)+1;
  const v={...example('api12'),version,approvedAt:new Date().toISOString(),cause,items:copy(items),markdown:'# PJ-018 인수인계서\n\n'+items.map(i=>'## '+i.label+'\n'+(i.value??'미확인')+'\n').join('\n'),indexStatus:'building',packageStatus:'building',packageUrl:null};
  state.versions.push(v);
  state.case.status='approved';state.case.latestVersion=version;
  scheduleBuild(v,'index');scheduleBuild(v,'package');return v;
}
function scheduleBuild(v,kind){
  const run=state,ms=kind==='index'?(v.version===1?3000:9000):4500;
  setTimeout(()=>{if(run!==state||v[kind+'Status']!=='building')return;v[kind+'Status']='ready';delete v[kind+'Error'];if(kind==='index'){state.case.searchableVersion=Math.max(state.case.searchableVersion||0,v.version);}else v.packageUrl='/api/cases/case-1/package?version='+v.version;},ms);
}
