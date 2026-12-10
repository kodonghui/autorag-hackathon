// TASK-W01: shared shell, role-aware routing and generation guards.
import {api,mockMode} from './api.js';
import {screens} from './screens.js';
const main=document.querySelector('#main');
const header=document.querySelector('#header-status');
const live=document.querySelector('#live-region');
const dialog=document.querySelector('#edit-dialog');
const routes={
  '/': ['A','자료 수집','01'],
  '/draft':['A','인수인계 작성','02'],
  '/review':['C','검토','03'],
  '/inquiries':['C','문의함','04'],
  '/handover':['B','승인본','05'],
  '/chat':['B','베타봇','06'],
  '/versions':['C','버전 관리','07']
};
const home={A:'/',C:'/review',B:'/handover'};
const roleNames={A:'전임자',C:'상급자',B:'후임자'};
let path=location.pathname.replace(/\/$/,'')||'/';
let role=sessionStorage.getItem('autorag.role')||routes[path]?.[0]||'A';
if(!home[role])role='A';
let epoch=0, controller, info=null, data=null, busy=false, message=null, timer, loading=false, serial=0;
const ui={};
export const esc=(x)=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const badge=(x,t='neutral')=>'<span class="badge '+esc(t)+'">'+esc(x)+'</span>';
export const button=(text,action,kind='secondary',disabled=false)=>'<button type="button" class="button '+kind+'" data-act="'+esc(action)+'" '+(disabled?'disabled':'')+'>'+esc(text)+'</button>';
export const empty=(title,desc='',action='')=>'<div class="empty"><div class="empty-icon">◇</div><h3>'+esc(title)+'</h3><p>'+esc(desc)+'</p>'+action+'</div>';
export const section=(title,body,extra='')=>'<section class="panel"><div class="panel-head"><h2>'+esc(title)+'</h2>'+extra+'</div><div class="panel-body">'+body+'</div></section>';
export const source=(s)=>s?.kind==='file'?[s.file,s.locator].filter(Boolean).join(' · '):s?.kind==='A'?'A 작성':s?.kind==='C'?'C 답변':'출처 없음';
export const ver=(v)=>v==null?'—':'v'+v;
export const fmtDate=(x)=>x?new Date(x).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',dateStyle:'medium',timeStyle:'short'}):'—';
export const statusText={collecting:'자료 수집 중',processing:'자료 처리 중',draft:'초안 작성 중',pending:'승인 대기',approved:'승인 완료'};
export const statusTone={collecting:'neutral',processing:'blue',draft:'blue',pending:'amber',approved:'green'};
export const head=(title,desc,actions='',eyebrow='PJ-018')=>'<div class="page-head"><div><span class="eyebrow">'+esc(eyebrow)+'</span><h1>'+esc(title)+'</h1><p>'+esc(desc)+'</p></div><div class="actions">'+actions+'</div></div>';
export const stat=(label,value,caption='')=>'<div class="stat"><label>'+esc(label)+'</label><strong>'+esc(value)+'</strong><span class="small">'+esc(caption)+'</span></div>';
function renderShell(){
  document.querySelectorAll('[data-role]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.role===role)));
  header.innerHTML=(mockMode?badge('모의 응답','amber'):'')+'<span class="case-id">PJ-018</span>'+badge(statusText[info?.status]||(message?'조회 실패':'조회 중'),statusTone[info?.status]||(message?'red':'neutral'));
}
function frame(body){
  const nav=Object.entries(routes).filter(([,v])=>v[0]===role).map(([p,v])=>'<a href="'+p+'" data-route="'+p+'" '+(path===p?'aria-current="page"':'')+'><span>'+v[2]+'</span>'+v[1]+'</a>').join('');
  main.innerHTML='<div class="workspace"><aside class="sidebar"><div class="side-caption">업무 인수인계</div><div class="side-case"><b>PJ-018</b><small>'+esc(roleNames[role])+' 워크스페이스</small></div><nav aria-label="역할별 메뉴">'+nav+'</nav><div class="side-footer"><span class="dot"></span> '+esc(roleNames[role])+' · '+role+'</div></aside><div class="content"><div class="breadcrumb">프로젝트 <span>›</span> PJ-018 <span>›</span> '+esc(routes[path]?.[1]||'화면')+'</div><div id="notice">'+noticeHTML()+'</div><div id="screen">'+body+'</div></div></div>';
}
function noticeHTML(){return message?'<div role="alert" class="notice '+esc(message.tone||'error')+'">'+esc(message.text)+' '+(message.items?.length?'('+esc(message.items.join(', '))+')':'')+' <button data-act="dismiss" aria-label="안내 닫기">×</button></div>':'';}
function setMessage(m){message=m; const n=document.querySelector('#notice');if(n)n.innerHTML=noticeHTML(); const dn=dialog.querySelector('.dialog-notice');if(dn)dn.innerHTML=m?'<div class="notice '+esc(m.tone||'error')+'" role="alert">'+esc(m.text)+'</div>':''; if(m)live.textContent=m.text;}
const ctx=()=>({role,path,info,data,ui,busy,api,go: navigate,refresh,mutate,setMessage,openDialog,paint:render,closeDialog:()=>dialog.close()});
function render(){
  renderShell();
  if(!routes[path]||routes[path][0]!==role){frame(empty('접근 권한이 없습니다.','현재 역할의 메뉴에서 업무를 진행해 주세요.',button('내 화면으로 이동','home','primary')));return;}
  const screen=screens[path];
  if(!screen){frame(empty('준비 중인 화면'));return;}
  if(loading && data===null){frame('<div role="status" class="loading"><span class="spinner"></span> 불러오는 중…</div>');return;}
  if(data===null&&message){
    frame(head(routes[path][1],'업무 정보를 다시 확인합니다.')+empty(message.tone==='permission'?'접근 권한이 없습니다.':'정보를 불러오지 못했습니다.','연결 상태와 현재 역할을 확인한 뒤 다시 시도해 주세요.',button('다시 조회','refresh','primary')));
    return;
  }
  const oldScroll=main.querySelector('.chat-history')?.scrollTop;
  frame(screen.render(ctx()));
  screen.afterRender?.(ctx(),oldScroll);
}
async function refresh({quiet=false,completeMutation=false}={}){
  const token=epoch, revision=++serial, r=role, p=path, s=controller.signal;
  const retrying=!completeMutation&&data===null&&message!=null;
  if(!quiet){loading=true;if(data===null)render();}
  try{
    if(routes[p]?.[0]!==r)return;
    const fresh=await api.case(r,s);
    if(token!==epoch||revision!==serial)return;
    const next=await (screens[p]?.load?.(r,fresh,s,ui)??null);
    if(token!==epoch||revision!==serial)return;
    const changed=JSON.stringify(info)!==JSON.stringify(fresh)||JSON.stringify(data)!==JSON.stringify(next);
    info=fresh;
    if(quiet && (busy || dialog.open || main.querySelector('input[type=file]')?.files?.length || main.contains(document.activeElement)&&['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName))){renderShell();return;}
    data=next;loading=false;if(completeMutation)busy=false;
    if(message?.polling||retrying)setMessage(null);
    if(!quiet||changed)render();
  }catch(e){
    if(token!==epoch||revision!==serial||e.name==='AbortError')return;
    loading=false;if(completeMutation)busy=false;
    if(!quiet||!data){setMessage({text:e.message,tone:e.status===403?'permission':'error',items:e.items});render();}
    else if(!message||message.polling)setMessage({tone:'warning',text:'최신 정보를 가져오지 못했습니다. 이전 조회 결과를 표시합니다.',polling:true});
  }finally{if(token===epoch&&revision===serial)loading=false;}
}
async function mutate(fn,{success,after,start,onError,refreshAfter=true}={}){
  if(busy)return;
  const token=epoch, r=role;
  busy=true; setMessage(null);
  start?.();
  document.querySelectorAll('#screen button,#screen input,#screen select,#screen textarea,#edit-dialog button,#edit-dialog input,#edit-dialog textarea,#edit-dialog select').forEach(el=>{if(!el.disabled){el.dataset.busy='1';el.disabled=true;}});
  live.textContent='처리 중입니다.';
  try{
    const result=await fn(r,token);
    if(token!==epoch)return;
    if(success)setMessage({tone:'success',text:typeof success==='function'?success(result):success});
    await after?.(result);
    if(token===epoch&&refreshAfter)await refresh({completeMutation:true});
    return result;
  }catch(e){
    if(token!==epoch)return;
    setMessage({text:e.message,tone:e.status===403?'permission':e.status===409?'warning':'error',items:screens[path]?.errorItems?.(e.items||[])||e.items});
    if(onError){busy=false;onError(e);}
    if(e.status===409){dialog.close();await refresh({completeMutation:true});}
  }finally{
    if(token===epoch){busy=false;document.querySelectorAll('[data-busy]').forEach(el=>{el.disabled=false;delete el.dataset.busy;});}
  }
}
function openDialog(title,body){
  dialog.innerHTML='<div class="dialog-head"><h2 id="edit-title">'+esc(title)+'</h2><button class="icon-button" data-act="close-dialog" aria-label="닫기">×</button></div><div class="dialog-notice"></div>'+body;
  dialog.showModal();
}
function navigate(next,{replace=false,keepRole=true}={}){
  clearInterval(timer);controller?.abort();controller=new AbortController();epoch++;
  if(dialog.open)dialog.close();
  if(path==='/chat')ui.chatPending=null;
  path=next; if(!keepRole&&routes[path])role=routes[path][0];
  sessionStorage.setItem('autorag.role',role);
  info=null;data=null;busy=false;message=null;loading=true;
  if(location.pathname!==path)history[replace?'replaceState':'pushState']({},'',path+location.search);
  render();refresh();
  timer=setInterval(()=>{if(!loading&&!busy)refresh({quiet:true});},3000);
  window.scrollTo({top:0,behavior:'instant'});
}
document.addEventListener('click',e=>{
  const r=e.target.closest('[data-role]');
  if(r){role=r.dataset.role;navigate(home[role]);return;}
  const link=e.target.closest('[data-route]');
  if(link){e.preventDefault();navigate(link.dataset.route);return;}
  const action=e.target.closest('[data-act]');
  if(!action||action.disabled)return;
  if(action.dataset.act==='home')navigate(home[role]);
  else if(action.dataset.act==='dismiss')setMessage(null);
  else if(action.dataset.act==='close-dialog')dialog.close();
  else if(action.dataset.act==='refresh')refresh();
  else if(!busy)screens[path]?.action?.(action.dataset.act,ctx(),action);
});
document.addEventListener('submit',e=>{
  if(!e.target.matches('[data-form]'))return;
  e.preventDefault();if(!busy)screens[path]?.submit?.(e.target.dataset.form,new FormData(e.target),ctx(),e.target);
});
document.addEventListener('change',e=>screens[path]?.change?.(e,ctx()));
window.addEventListener('popstate',()=>navigate(location.pathname,{replace:true}));
navigate(path,{replace:true});
