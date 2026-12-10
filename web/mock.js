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
  // Filled in by the screen tasks.
  fail(404,'NOT_FOUND','아직 자료가 없습니다.');
}
