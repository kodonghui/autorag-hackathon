// TASK-W01 · API-02~25. Same-origin requests only; model credentials stay on the server.

/** @typedef {'A' | 'C' | 'B'} Role */
/** @typedef {{kind:'file'|'A'|'C',file?:string,locator?:string}} Source */
/** @typedef {{id:string,key:string,label:string,value:string|null,date:string|null,source:Source,previousValue:string|null,reason:string|null,isLatest:boolean,confirmedByA:boolean}} KnowledgeItem */
/** @typedef {{key:string,label:string,value:string|null,source:Source|null,state:'filled'|'empty'|'unknown',fileValue?:string|null,candidates?:KnowledgeItem[]}} DraftItem */
/** @typedef {{id:string,itemKey:string,text:string,state:'resolved'|'open'|'answered'|'unknown'}} Question */
/** @typedef {{status:'draft'|'pending'|'approved',reviewId:string|null,items:DraftItem[],markdown:string,questions:Question[],rejectReason?:string,basedOnVersion:number|null,canSubmit:boolean,missingItems:string[],botStatus:'ok'|'failed'|'running',botReason?:'timeout'|'error'}} Draft */
/** @typedef {{id:string,title:string,status:'collecting'|'processing'|'draft'|'pending'|'approved',collectionClosed:boolean,latestVersion:number|null,searchableVersion:number|null,members:Record<Role,string>}} Case */
/** @typedef {{id:string,name:string,type:string,stage:'uploaded'|'masked'|'indexed'|'extracted',status:'queued'|'processing'|'done'|'failed',error?:string}} CaseFile */
/** @typedef {{version:number,approvedAt:string,cause:'approval'|'inquiry',indexStatus:'building'|'ready'|'failed',indexError?:string,indexBuildMs?:number,packageStatus:'building'|'ready'|'failed',packageError?:string}} VersionSummary */
/** @typedef {VersionSummary & {markdown:string,items:DraftItem[],packageUrl:string|null}} Version */
/** @typedef {{id:string,date?:string,sourceKind:'file'|'A'|'C',itemKey?:string,file?:string,locator?:string,snippet:string}} Evidence */
/** @typedef {{autorag:{called:boolean,ok:boolean,query:string,ms:number,hits:number,toolCalls:number,evidenceIds:string[]},qwen:{called:boolean,model:string,ms:number},fallback?:string,requestTraceId:string,langsmithRunId?:string}} Trace */
/** @typedef {{id:string,status:'ok'|'unknown'|'out_of_scope'|'failed',text:string|null,evidence:Evidence[],version:number,latestVersion:number,reason?:'timeout'|'error'|'index_building'|'index_failed',trace:Trace}} Answer */
/** @typedef {{id:string,question:string,draft:string,answerId:string,status:'open'|'answered',answer?:string,answeredAt?:string,version?:number}} Inquiry */
/** @typedef {{status:'failed',reason:'timeout'|'error',trace:Trace}} InquiryFailure */
/** @typedef {{id:string,type:'knowledge_updated',version:number,read:boolean}} Notification */
/** @typedef {{at:string,role:Role,action:string,targetId:string}} AuditEntry */

const base = '/api/cases/case-1';
// One switch: ?mock=1 enables mock, ?mock=0 disables it. Real by default.
const mode = new URLSearchParams(globalThis.location?.search || '').get('mock');
if (mode !== null && globalThis.sessionStorage) sessionStorage.setItem('autorag.mock', mode === '1' ? '1' : '0');
export const mockMode = mode !== null ? mode === '1' : globalThis.sessionStorage?.getItem('autorag.mock') === '1';
const segment = (value) => encodeURIComponent(String(value));

export class ApiError extends Error {
  constructor(message, status = 0, code = 'NETWORK_ERROR', items = []) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.items = items;
  }
}

async function request(role, path, { method = 'GET', json, form, signal, download = false } = {}) {
  if (mockMode) {
    const { mockRequest } = await import('./mock.js');
    return mockRequest(role, path, { method, json, form, signal, download });
  }
  const headers = new Headers({ 'X-Role': role });
  if (json !== undefined) headers.set('Content-Type', 'application/json');
  let response;
  try {
    response = await fetch(path, {
      method, headers, signal,
      body: json !== undefined ? JSON.stringify(json) : form,
      cache: 'no-store',
      credentials: 'same-origin',
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('서버에 연결하지 못했습니다. 연결 상태를 확인한 뒤 다시 시도해 주세요.');
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const error = body?.error;
    throw new ApiError(
      typeof error?.message === 'string' ? error.message : `요청을 처리하지 못했습니다. (${response.status})`,
      response.status,
      error?.code ?? 'HTTP_ERROR',
      Array.isArray(body?.items) ? body.items : (Array.isArray(error?.items) ? error.items : []),
    );
  }
  if (download) return response.blob();
  try {
    return await response.json();
  } catch {
    throw new ApiError('서버 응답을 읽지 못했습니다.', response.status, 'BAD_RESPONSE');
  }
}

const get = (role, suffix = '', signal) => request(role, `${base}${suffix}`, { signal });
const post = (role, suffix, json) => request(role, `${base}${suffix}`, { method: 'POST', json });

export const api = {
  health: (role, signal) => request(role, '/api/health', { signal }),
  /** @returns {Promise<Case>} */
  case: (role, signal) => get(role, '', signal),
  /** @returns {Promise<{accepted:CaseFile[],rejected:{name:string,reason:string}[]}>} */
  upload: (role, files) => {
    const form = new FormData();
    for (const file of files) form.append('files[]', file, file.name);
    return request(role, `${base}/files`, { method: 'POST', form });
  },
  /** @returns {Promise<CaseFile[]>} */
  files: (role, signal) => get(role, '/files', signal),
  /** @returns {Promise<{status:'processing',files:CaseFile[]}>} */
  closeCollection: (role) => post(role, '/collect/close'),
  /** @returns {Promise<KnowledgeItem[]>} */
  knowledge: (role, version, signal) => get(role, `/knowledge?version=${segment(version)}`, signal),
  /** @returns {Promise<Draft>} */
  rebuildDraft: (role) => post(role, '/draft'),
  /** @returns {Promise<Draft>} */
  draft: (role, signal) => get(role, '/draft', signal),
  /** @returns {Promise<Draft>} */
  editItem: (role, key, value) => request(role, `${base}/draft/items/${segment(key)}`, { method: 'PATCH', json: { value } }),
  /** @returns {Promise<Draft>} */
  confirmCandidate: (role, key, candidateId) => request(role, `${base}/draft/items/${segment(key)}`, { method: 'PATCH', json: { candidateId } }),
  /** @returns {Promise<Draft>} */
  answerQuestion: (role, id, reply) => post(role, `/questions/${segment(id)}/answer`, reply),
  /** @returns {Promise<Draft>} */
  submit: (role) => post(role, '/submit'),
  /** @returns {Promise<Version>} */
  approve: (role, reviewId) => post(role, '/approve', { reviewId }),
  /** @returns {Promise<Draft>} */
  reject: (role, reviewId, reason) => post(role, '/reject', { reviewId, reason }),
  /** @returns {Promise<Version>} */
  latest: (role, signal) => get(role, '/versions/latest', signal),
  /** @returns {Promise<Version[]>} */
  versions: (role, signal) => get(role, '/versions', signal),
  /** @returns {Promise<Answer>} */
  ask: (role, question) => post(role, '/ask', { question }),
  /** @returns {Promise<Inquiry|InquiryFailure>} */
  inquire: (role, answerId) => post(role, '/inquiries', { answerId }),
  /** @returns {Promise<Inquiry[]>} */
  inquiries: (role, status, signal) => get(role, `/inquiries?status=${segment(status)}`, signal),
  /** @returns {Promise<{inquiry:Inquiry,version:Version}>} */
  answerInquiry: (role, id, answer, itemKey, reason) => post(role, `/inquiries/${segment(id)}/answer`, itemKey ? { answer, itemKey, reason } : { answer }),
  /** @returns {Promise<Blob>} */
  downloadPackage: (role, version) => request(role, `${base}/package?version=${segment(version)}`, { download: true }),
  /** @returns {Promise<Notification[]>} */
  notifications: (role, signal) => get(role, '/notifications', signal),
  readNotification: (role, id) => post(role, `/notifications/${segment(id)}/read`),
  /** @returns {Promise<Blob>} */
  downloadHandover: (role, version) => request(role, `${base}/handover.md?version=${segment(version)}`, { download: true }),
  /** @returns {Promise<AuditEntry[]>} */
  audit: (role, signal) => get(role, '/audit', signal),
  /** @returns {Promise<Version>} */
  retryPackage: (role, version) => post(role, `/versions/${segment(version)}/package/retry`),
  retryIndex: (role, version) => post(role, `/versions/${segment(version)}/index/retry`),
  retryFile: (role, id) => post(role, `/files/${segment(id)}/retry`),
};
