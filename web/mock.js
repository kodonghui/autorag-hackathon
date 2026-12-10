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
// W03 adds the draft factory below.
function finishCollection(){state.case.status='draft';state.draft=example('api08');}
