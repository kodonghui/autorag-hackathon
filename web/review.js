import {api} from './api.js';
import {esc,badge,button,empty,section,head,ver,fmtDate} from './app.js';
import {table,itemTable,routeButton,documentHTML} from './components.js';
const auditLabels={edit_item:'항목 수정',submit:'승인 요청',approve:'승인',reject:'반려',answer_inquiry:'문의 답변 완료'};
export function auditPanel(audit=[]){
  return section('감사 기록',audit.length?'<div class="scroll-region audit-list">'+table(['시각','역할','작업','대상'],audit.map(a=>'<tr><td>'+esc(fmtDate(a.at))+'</td><td>'+badge(a.role)+'</td><td>'+esc(auditLabels[a.action]||a.action)+'</td><td class="mono">'+esc(a.targetId)+'</td></tr>'))+'</div>':empty('아직 감사 기록이 없습니다.'),badge(audit.length+'건'));
}
export const reviewScreen={
  async load(role,info,signal){
    const audit=await api.audit(role,signal);
    let draft=null,version=null;
    if(info.status==='pending'){try{draft=await api.draft(role,signal);}catch(e){if(e.status!==404)throw e;}}
    if(info.latestVersion!=null){try{version=await api.latest(role,signal);}catch(e){if(e.status!==404)throw e;}}
    return {draft,audit,version};
  },
  render({info,data}){
    const d=data?.draft,v=data?.version;
    if(!data)return head('인수인계 검토','전임자가 제출한 인수인계서를 확인하고 승인합니다.')+empty('검토 정보를 불러오지 못했습니다.','연결 상태를 확인해 주세요.',button('다시 조회','refresh','primary'));
    if(!d||d.status!=='pending'){
      return head('인수인계 검토','전임자가 제출한 인수인계서를 검토합니다.',routeButton('버전 관리','/versions','secondary'),'STEP 03 · 상급자')+
      (v?'<div class="callout approval-banner"><div><span class="small">최신 승인본</span><h2>'+esc(ver(v.version))+' · 승인 완료</h2><p>'+esc(fmtDate(v.approvedAt))+'</p></div>'+routeButton('승인본 상태 보기','/versions')+'</div>':empty('대기 중인 검토 요청이 없습니다.','전임자가 승인 요청을 보내면 이곳에서 검토할 수 있습니다.'))+
      (v?section('승인된 인수인계서',itemTable(v.items),badge(ver(v.version),'green')):'')+auditPanel(data.audit);
    }
    return head('인수인계 검토','제출된 문서와 자료 근거를 확인해 승인 또는 반려합니다.',button('반려','reject','danger')+button('승인','approve','primary'),'STEP 03 · 상급자')+
    '<div class="review-banner"><div><span class="small">검토 ID</span><strong class="mono">'+esc(d.reviewId)+'</strong></div><div><span class="small">작성 상태</span>'+badge('승인 대기','amber')+'</div><div><span class="small">문서 편집</span>'+badge('스냅샷 고정','neutral')+'</div></div>'+
    '<div class="grid-two"><div>'+section('제출된 인수인계서',itemTable(d.items),badge('읽기 전용'))+'</div><div>'+
    section('문서 미리보기','<div class="document scroll-region">'+documentHTML(d.markdown)+'</div>',badge('검토 요청본','blue'))+
    section('검토 결과','<div class="small">승인하면 검토 요청본이 새로운 승인 버전으로 공개됩니다. 반려할 때는 확인이 필요한 내용을 사유에 남기세요.</div>')+'</div></div>'+auditPanel(data.audit);
  },
  action(action,c){
    const d=c.data?.draft;if(!d||d.status!=='pending')return;
    const id=d.reviewId;
    if(action==='approve')c.mutate(r=>c.api.approve(r,id),{success:v=>ver(v.version)+' 승인 완료. 색인과 패키지 준비를 시작합니다.'});
    if(action==='reject')c.openDialog('검토 요청 반려','<form data-form="reject" class="dialog-body field-group"><input type="hidden" name="reviewId" value="'+esc(id)+'"><label class="field"><span>반려 사유 (필수)</span><textarea name="reason" required placeholder="확인이 필요한 항목과 사유를 입력하세요."></textarea></label><div class="actions"><button class="button danger">반려하기</button>'+button('취소','close-dialog')+'</div></form>');
  },
  submit(name,form,c){
    if(name!=='reject')return;
    const reason=String(form.get('reason')||'').trim(),id=String(form.get('reviewId')||'');
    if(!reason){c.setMessage({tone:'warning',text:'반려 사유를 입력해 주세요.'});return;}
    c.mutate(r=>c.api.reject(r,id,reason),{success:'전임자에게 반려 사유를 보냈습니다.',after:c.closeDialog});
  }
};
