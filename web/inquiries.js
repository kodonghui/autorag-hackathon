import {api} from './api.js';
import {esc,badge,button,empty,section,head,stat,ver,fmtDate} from './app.js';
import {routeButton} from './components.js';
const inquiryStatus={open:'열린 문의',answered:'완료 문의'};
export const inquiryScreen={
  async load(role,info,signal,ui){
    const [open,answered]=await Promise.all([api.inquiries(role,'open',signal),api.inquiries(role,'answered',signal)]);
    let latest=null;
    if(info.latestVersion!=null)latest=await api.latest(role,signal);
    return {open,answered,latest};
  },
  render({info,data,ui}){
    if(!data)return head('문의함','후임자의 업무 문의에 답변합니다.')+empty('문의를 조회하지 못했습니다.','연결 상태를 확인해 주세요.',button('다시 조회','refresh','primary'));
    const status=ui.inquiryFilter||'open',list=data[status],selected=list.find(i=>i.id===ui.selectedInquiry)||list[0];
    const tabs='<div class="segmented" aria-label="문의 상태">'+['open','answered'].map(s=>'<button type="button" data-act="filter:'+s+'" aria-pressed="'+String(s===status)+'">'+inquiryStatus[s]+' <b>'+data[s].length+'</b></button>').join('')+'</div>';
    const cards=list.length?'<div class="stack">'+list.map(i=>'<button type="button" class="inquiry-card '+(selected?.id===i.id?'selected':'')+'" data-act="select:'+esc(i.id)+'"><div class="row"><span class="small mono">'+esc(i.id)+'</span>'+badge(i.status==='open'?'답변 대기':'완료',i.status==='open'?'amber':'green')+'</div><h3>'+esc(i.question)+'</h3><p>'+esc(i.draft)+'</p>'+(i.version!=null?'<span class="small">'+esc(ver(i.version))+' 반영 완료</span>':'')+'</button>').join('')+'</div>':empty(status==='open'?'열린 문의가 없습니다.':'완료된 문의가 없습니다.',status==='open'?'후임자가 모르는 내용을 문의하면 이곳에 표시됩니다.':'답변을 완료하면 새 승인 버전으로 반영됩니다.');
    let details=empty('선택한 문의가 없습니다.');
    if(selected){
      const answered=selected.status==='answered';
      details='<div class="inquiry-details"><div class="row"><span class="small mono">'+esc(selected.id)+'</span>'+badge(answered?'답변 완료':'답변 필요',answered?'green':'amber')+'</div><h2>'+esc(selected.question)+'</h2><div class="callout"><span class="small">베타봇 문의 초안</span><p>'+esc(selected.draft)+'</p></div>'+
      (answered?'<div class="answer-complete"><span class="small">상급자 답변</span><h3>'+esc(selected.answer)+'</h3><span>'+esc(ver(selected.version))+' 승인본에 반영 · '+esc(fmtDate(selected.answeredAt))+'</span></div>'+routeButton('버전 관리로 이동','/versions','secondary'):
      '<form data-form="inquiry:'+esc(selected.id)+'" class="field-group"><label class="field"><span>답변 (필수)</span><textarea name="answer" required placeholder="후임자에게 전달할 답변을 입력하세요."></textarea></label><label class="field"><span>반영할 지식 항목</span><select name="itemKey"><option value="">새 질문·답변으로 추가</option>'+((data.latest?.items||[]).map(i=>'<option value="'+esc(i.key)+'" '+(i.label===selected.question?'selected':'')+'>'+esc(i.label)+' · '+esc(i.value??'미확인')+'</option>').join(''))+'</select></label><label class="field"><span>변경 이유 (기존 항목 선택 시 필수)</span><textarea name="reason" placeholder="이전 값에서 변경하는 이유를 입력하세요."></textarea></label><div class="callout">답변 완료와 동시에 승인본 '+esc(ver((info.latestVersion||0)+1))+'이 생성됩니다.</div><div class="actions"><button class="button primary">답변 완료</button></div></form>')+'</div>';
    }
    return head('문의함','후임자가 확인하지 못한 정보를 보완해 지식을 갱신합니다.',routeButton('버전 관리','/versions','secondary'),'STEP 04 · 상급자')+
      '<div class="stats">'+stat('열린 문의',data.open.length+'건','답변 대기')+stat('완료 문의',data.answered.length+'건','승인본 반영')+stat('최신 승인본',ver(info.latestVersion),'현재 공개 버전')+'</div>'+
      '<div class="grid-two inquiry-grid"><div>'+section('문의 목록',tabs+cards,badge(list.length+'건'))+'</div><div>'+section('문의 답변',details)+'</div></div>';
  },
  action(action,c){
    if(action.startsWith('filter:')){c.ui.inquiryFilter=action.slice(7);c.ui.selectedInquiry=null;c.refresh();}
    if(action.startsWith('select:')){c.ui.selectedInquiry=action.slice(7);c.refresh();}
  },
  submit(name,form,c){
    if(!name.startsWith('inquiry:'))return;
    const id=name.slice(8),answer=String(form.get('answer')||'').trim(),key=String(form.get('itemKey')||''),reason=String(form.get('reason')||'').trim();
    if(!answer||key&&!reason){c.setMessage({tone:'warning',text:!answer?'답변을 입력해 주세요.':'기존 항목을 변경할 때는 이유를 입력해 주세요.'});return;}
    c.mutate(r=>c.api.answerInquiry(r,id,answer,key||undefined,reason||undefined),{success:result=>ver(result.version.version)+' 승인본에 답변을 반영했습니다.',after:result=>{c.ui.inquiryFilter='answered';c.ui.selectedInquiry=result.inquiry.id;}});
  }
};
