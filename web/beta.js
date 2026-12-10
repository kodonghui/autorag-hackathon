import {api} from './api.js';
import {esc,badge,button,empty,section,head,stat,source,ver,fmtDate} from './app.js';
import {reasonText,routeButton,itemTable,documentHTML,buildBadge,downloadVersion} from './components.js';
export function versionStats(info){
  return '<div class="stats version-stats">'+stat('최신 승인본',ver(info.latestVersion),'상급자 승인 버전')+stat('검색 가능 버전',ver(info.searchableVersion),info.searchableVersion==null?'색인 준비 필요':info.latestVersion===info.searchableVersion?'최신 지식 검색 가능':'직전 준비된 색인 사용')+'</div>';
}
export function updateBanner(info,notices,latest){
  const unread=(notices||[]).filter(n=>!n.read);
  const unreadHTML=unread.length?'<div class="callout update-banner"><div><b>지식이 갱신되었습니다 · '+esc(ver(Math.max(...unread.map(n=>n.version))))+'</b><p>상급자의 새로운 답변이 승인본에 반영되었습니다.</p></div>'+button('갱신 확인','read-notices','primary')+'</div>':'';
  const failed=latest?.indexStatus==='failed';
  const stale=info.latestVersion!==info.searchableVersion?'<div class="callout warn update-banner"><div><b>'+esc(info.searchableVersion==null?(failed?'최초 색인 실패':'검색 색인 준비 중'):ver(info.searchableVersion)+' 검색 중 · 최신 '+ver(info.latestVersion)+(failed?' 색인 실패':''))+'</b><p>'+esc(info.searchableVersion==null?(failed?'상급자가 색인을 다시 만들면 질문할 수 있습니다.':'최초 색인이 준비되면 질문할 수 있습니다.'):(failed?'새 승인본 색인 생성에 실패하여 직전 준비된 버전의 지식을 사용합니다.':'새 승인본 색인이 준비될 때까지 직전 버전의 지식을 사용합니다.'))+'</p></div>'+button('새로고침','refresh')+'</div>':'';
  return unreadHTML+stale;
}
export function readNotices(c){
  const ids=(c.data?.notices||[]).filter(n=>!n.read).map(n=>n.id);
  c.mutate(async r=>{for(const id of ids)await c.api.readNotification(r,id);return {ok:true};},{success:'새로운 지식 갱신을 확인했습니다.',after:()=>{c.ui.selectedVersion=null;}});
}
function lockedPage(title,desc,path=''){
  return head(title,desc,'','후임자')+empty('아직 승인된 인수인계서가 없습니다.','상급자가 승인하면 문서와 베타봇을 이용할 수 있습니다.',button('승인 상태 다시 확인','refresh','primary'));
}
export const handoverScreen={
  async load(role,info,signal){
    if(info.latestVersion==null)return {version:null,versions:[],notices:[]};
    const [version,versions,notices]=await Promise.all([api.latest(role,signal),api.versions(role,signal),api.notifications(role,signal)]);
    return {version,versions,notices};
  },
  render({info,data,ui,busy}){
    if(!info||!data)return head('승인본','승인된 인수인계서를 확인합니다.')+empty('승인본을 조회하지 못했습니다.','연결을 확인해 주세요.',button('다시 조회','refresh','primary'));
    if(info.latestVersion==null)return lockedPage('승인본','승인된 문서만 후임자에게 공개됩니다.');
    const v=data.versions.find(x=>x.version===ui.selectedVersion)||data.version;
    if(!v)return empty('승인본을 불러오지 못했습니다.','잠시 후 다시 시도해 주세요.',button('다시 조회','refresh','primary'));
    const choose='<label class="field version-select"><span>승인본 버전</span><select name="version">'+data.versions.slice().sort((a,b)=>b.version-a.version).map(x=>'<option value="'+x.version+'" '+(x.version===v.version?'selected':'')+'>'+esc(ver(x.version)+(x.version===data.version.version?' · 최신':''))+'</option>').join('')+'</select></label>';
    const packageText=v.packageStatus==='ready'?'승인본과 업무 지침을 ZIP으로 내려받을 수 있습니다.':v.packageStatus==='failed'?'패키지 생성 실패 · '+(v.packageError||'상급자의 재시도가 필요합니다.'):'패키지를 만들고 있습니다. 준비되면 내려받을 수 있습니다.';
    const packageFiles='<ul class="package-list">'+['agent.md','role.md','reference.md','skill.md','인수인계서.md','install.sh','install.ps1'].map(x=>'<li><span>▤</span> '+esc(x)+'</li>').join('')+'</ul>';
    return head('승인본','상급자가 승인한 인수인계 지식을 한 곳에서 확인하세요.',choose+routeButton('베타봇에 질문하기','/chat'),'STEP 05 · 후임자')+
      versionStats(info)+updateBanner(info,data.notices,data.version)+
      '<div class="grid-two"><div>'+section('인수인계서',itemTable(v.items)+'<details class="doc-details"><summary>인수인계서 본문</summary>'+documentHTML(v.markdown)+'</details>',badge(ver(v.version),'green'))+'</div><div>'+
      section('승인본 정보','<div class="field-group"><div class="row"><span class="small">선택 버전</span><strong>'+esc(ver(v.version))+'</strong></div><div class="row"><span class="small">승인 시각</span><strong>'+esc(fmtDate(v.approvedAt))+'</strong></div><div class="row"><span class="small">검색 색인</span>'+buildBadge(v.indexStatus)+'</div><div class="row"><span class="small">생성 사유</span><strong>'+esc(v.cause==='inquiry'?'문의 답변 반영':'최초 승인')+'</strong></div>'+button('인수인계서 MD 내려받기','download-md:'+v.version,'secondary',busy)+'</div>')+
      section('워크플로우 패키지','<p class="muted">'+esc(packageText)+'</p>'+packageFiles+button('ZIP 내려받기','download-package:'+v.version,'primary',busy||v.packageStatus!=='ready'),buildBadge(v.packageStatus))+'</div></div>';
  },
  action(action,c){
    if(action==='read-notices')readNotices(c);
    if(action.startsWith('download-md:'))downloadVersion(c,'md',Number(action.slice(12)));
    if(action.startsWith('download-package:'))downloadVersion(c,'package',Number(action.slice(17)));
  },
  change(e,c){if(e.target.name==='version'){c.ui.selectedVersion=Number(e.target.value);c.paint();}}
};
const statusLabel={ok:['근거 확인','green'],unknown:['모름','amber'],out_of_scope:['업무 범위 외','neutral'],failed:['호출 실패','red']};
function seconds(ms){return typeof ms==='number'?(ms/1000).toLocaleString('ko-KR',{maximumFractionDigits:2})+'초':'미측정';}
export function traceHTML(trace){
  if(!trace)return '';
  const a=trace.autorag,q=trace.qwen;
  return '<div class="trace"><div class="row"><h4>호출 기록</h4>'+ (trace.fallback?badge('대체 검색 · '+trace.fallback,'amber'):'')+'</div><div class="trace-grid"><div><div class="row"><b>AutoRAG Agent</b>'+badge(a?.called?(a.ok?'호출 성공':'호출 실패'):'미호출',a?.called?(a.ok?'green':'red'):'neutral')+'</div>'+(a?.called?'<div class="trace-main">'+esc(seconds(a.ms))+'</div><p>검색 도구 '+esc(a.toolCalls??'—')+'회 · 검색 결과 '+esc(a.hits??'—')+'건</p><p>검색어: '+esc(a.query||'—')+'</p>':'<p>실제 Agent 호출 없음</p>')+'</div><div><div class="row"><b>Qwen</b>'+badge(q?.called?'호출':'미호출',q?.called?'green':'neutral')+'</div>'+(q?.called?'<div class="trace-main">'+esc(seconds(q.ms))+'</div><p class="mono">'+esc(q.model||'모델 미제공')+'</p>':'<p>실제 Qwen 호출 없음</p>')+'</div></div>'+
    (trace.requestTraceId?'<div class="trace-id"><span>요청 ID</span><code>'+esc(trace.requestTraceId)+'</code></div>':'')+
    (trace.langsmithRunId?'<div class="trace-id"><span>LangSmith 실행 ID</span><code>'+esc(trace.langsmithRunId)+'</code></div>':'')+'</div>';
}
function evidenceHTML(ev=[]){
  if(!ev.length)return '';
  return '<div class="evidence"><h4>답변 근거 · '+ev.length+'건</h4>'+ev.map(e=>'<article><div class="row"><span class="evidence-source">'+esc(e.sourceKind==='C'?'C 답변':e.sourceKind==='A'?'A 작성':[e.file,e.locator].filter(Boolean).join(' · ')||'자료 출처')+'</span>'+badge(e.id||'근거','blue')+'</div><p>'+esc(e.snippet)+'</p>'+(e.date?'<span class="small">결정일 '+esc(e.date)+'</span>':'')+'</article>').join('')+'</div>';
}
function chatEntry(entry,info,busy){
  const a=entry.answer;if(!a)return '';
  const b=statusLabel[a.status]||['확인 필요','neutral'];
  const answerText=a.status==='failed'?(reasonText[a.reason]||'답변 생성 실패')+' · 다시 질문할 수 있습니다.':a.text??'답변 내용 없음';
  const controls=a.status==='unknown'?(entry.inquiry?'<div class="callout">문의 등록 완료 · '+esc(entry.inquiry.id)+'</div>':entry.declined?'<div class="small">문의하지 않음</div>':'<div class="callout warn"><b>승인본에서 근거를 찾지 못했습니다.</b><p>상급자에게 문의해 지식을 보완할 수 있습니다.</p><div class="actions">'+button(entry.inquiryError?'문의 다시 하기':'문의하기','inquire:'+entry.localId,'primary',busy)+button('안 함','decline:'+entry.localId,'secondary',busy)+'</div></div>'):a.status==='failed'?'<div class="actions">'+button('다시 질문하기','retry-ask:'+entry.localId,'secondary',busy||info.searchableVersion==null)+'</div>':'';
  return '<article class="chat-pair"><div class="user-message"><span class="small">후임자 · B</span><p>'+esc(entry.question)+'</p></div><div class="assistant-message"><div class="msg-avatar">β</div><div class="message-content"><div class="row"><div><b>베타봇</b> '+badge(...b)+'</div><div class="actions">'+badge('답변 '+ver(a.version),'blue')+badge('당시 최신 '+ver(a.latestVersion))+'</div></div><p class="answer-text">'+esc(answerText)+'</p>'+(a.version!==a.latestVersion?'<div class="callout warn">최신 '+esc(ver(a.latestVersion))+' 색인이 준비되지 않아 '+esc(ver(a.version))+'의 근거로 답했습니다.</div>':'')+evidenceHTML(a.evidence)+traceHTML(a.trace)+controls+(entry.inquiryError?'<div class="callout warn">문의 초안 생성 실패 · '+esc(reasonText[entry.inquiryError.reason]||'호출 오류')+'</div>'+traceHTML(entry.inquiryError.trace):'')+'</div></div></article>';
}
function inquiryHistory(inquiries){
  return inquiries.length?'<div class="stack">'+inquiries.map(i=>'<div class="history-card"><div class="row"><span class="small mono">'+esc(i.id)+'</span>'+badge(i.status==='answered'?'답변 완료':'답변 대기',i.status==='answered'?'green':'amber')+'</div><b>'+esc(i.question)+'</b>'+(i.answer?' <p>'+esc(i.answer)+'</p><span class="small">'+esc(ver(i.version))+' 반영</span>':'<p>'+esc(i.draft)+'</p>')+'</div>').join('')+'</div>':empty('등록한 문의가 없습니다.','근거가 없는 질문은 상급자에게 문의할 수 있습니다.');
}
function ask(question,c){
  if(!question.trim()){c.setMessage({tone:'warning',text:'질문을 입력해 주세요.'});return;}
  c.mutate(r=>c.api.ask(r,question),{
    start:()=>{c.ui.chatPending=question;c.ui.chatDraft='';c.ui.chatAutoScroll=true;c.paint();},
    after:a=>{c.ui.chatPending=null;(c.ui.chatEntries??=[]).push({localId:'msg-'+Date.now()+'-'+c.ui.chatEntries.length,question,answer:a});c.ui.chatAutoScroll=true;},
    onError:()=>{c.ui.chatPending=null;c.ui.chatDraft=question;c.paint();}
  });
}
export const chatScreen={
  async load(role,info,signal){
    if(info.latestVersion==null)return {notices:[],inquiries:[],version:null};
    const [version,notices,open,answered]=await Promise.all([api.latest(role,signal),api.notifications(role,signal),api.inquiries(role,'open',signal),api.inquiries(role,'answered',signal)]);
    return {version,notices,inquiries:[...open,...answered]};
  },
  render({info,data,ui,busy}){
    if(!info||!data)return head('베타봇','승인된 자료의 근거로 업무 질문에 답합니다.')+empty('베타봇 정보를 조회하지 못했습니다.','연결 상태를 확인해 주세요.',button('다시 조회','refresh','primary'));
    if(info.latestVersion==null)return lockedPage('베타봇','승인된 인수인계 지식에만 질문할 수 있습니다.');
    const entries=ui.chatEntries||[],locked=info.searchableVersion==null;
    const messages=entries.map(e=>chatEntry(e,info,busy)).join('');
    const pending=ui.chatPending?'<article class="chat-pair"><div class="user-message"><span class="small">후임자 · B</span><p>'+esc(ui.chatPending)+'</p></div><div class="assistant-message"><div class="msg-avatar">β</div><div class="message-content"><span class="spinner"></span> 승인본에서 근거를 찾고 있습니다…</div></div></article>':'';
    const waiting=locked?'<div class="callout warn">'+esc(data.version?.indexStatus==='failed'?'최초 승인본 색인에 실패했습니다. 상급자에게 색인 재시도를 요청하세요.':'최초 승인본 색인이 준비 중입니다.')+'</div>':'';
    const form='<form data-form="ask" class="chat-compose"><label class="sr-only" for="chat-question">베타봇 질문</label><textarea name="question" id="chat-question" placeholder="예: 발주 번호는 무엇인가요?" required '+(locked||busy?'disabled':'')+'>'+esc(ui.chatDraft||'')+'</textarea><button class="button primary" '+(locked||busy?'disabled':'')+'>'+(busy?'처리 중…':'질문 보내기')+'</button></form>';
    return head('베타봇','승인된 지식에서 근거를 찾아 후임자의 업무 질문에 답합니다.',routeButton('승인본 보기','/handover','secondary'),'STEP 06 · 후임자')+
      versionStats(info)+updateBanner(info,data.notices,data.version)+waiting+
      '<div class="grid-two chat-grid"><div>'+section('베타봇 대화','<div class="chat-history">'+(messages||pending?messages+pending:empty('어떤 업무가 궁금한가요?','발주 번호, 장비 수량, 정기 점검 일정 등 승인된 지식에 질문하세요.'))+'</div>'+form,badge('검색 '+ver(info.searchableVersion),'blue'))+'</div><div>'+section('내 문의',inquiryHistory(data.inquiries),badge(data.inquiries.length+'건'))+'</div></div>';
  },
  afterRender({ui},oldScroll){
    const el=document.querySelector('.chat-history');
    if(el){el.scrollTop=ui.chatAutoScroll?el.scrollHeight:(oldScroll??0);ui.chatAutoScroll=false;}
  },
  action(action,c){
    if(action==='read-notices')readNotices(c);
    const id=action.split(':')[1],entry=(c.ui.chatEntries||[]).find(e=>e.localId===id);
    if(!entry)return;
    if(action.startsWith('retry-ask:'))ask(entry.question,c);
    if(action.startsWith('decline:')){entry.declined=true;c.paint();}
    if(action.startsWith('inquire:')&&entry.answer.status==='unknown'){
      c.mutate(r=>c.api.inquire(r,entry.answer.id),{after:result=>{if(result.status==='failed'){entry.inquiryError=result;c.setMessage({tone:'error',text:'문의 초안을 생성하지 못했습니다. 다시 시도해 주세요.'});}else{entry.inquiry=result;entry.inquiryError=null;c.setMessage({tone:'success',text:'상급자에게 문의를 등록했습니다.'});}c.ui.chatAutoScroll=true;}});
    }
  },
  submit(name,form,c){if(name==='ask')ask(String(form.get('question')||'').trim(),c);},
  change(e,c){if(e.target.name==='question')c.ui.chatDraft=e.target.value;}
};
