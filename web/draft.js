import {api} from './api.js';
import {esc,badge,button,empty,section,head,source} from './app.js';
import {table,routeButton,fixedLabels,labelFor,reasonText,itemTable} from './components.js';
function candidateCards(d,knowledge,locked){
  const meaningful=(rows,item)=>rows.length>0&&(item?.state==='empty'||rows.some(r=>r.previousValue!=null)||new Set(rows.map(r=>r.value).filter(v=>v!=null)).size>1);
  const byKey=new Map(d.items.filter(i=>meaningful(i.candidates||[],i)).map(i=>[i.key,i.candidates]));
  for(const row of knowledge){
    if(byKey.has(row.key))continue;
    const variants=knowledge.filter(x=>x.key===row.key);
    if(meaningful(variants,d.items.find(i=>i.key===row.key)))byKey.set(row.key,variants);
  }
  if(!byKey.size)return '';
  return '<div class="candidate-deck">'+[...byKey].sort(([a],[b])=>Number(b==='quantity')-Number(a==='quantity')).map(([key,cands])=>{
    const latests=cands.filter(x=>x.isLatest&&x.value!=null);
    const latest=latests[0]||cands[0];
    const previous=latest.previousValue??cands.find(x=>x.id!==latest.id&&x.value!==latest.value&&x.date&&latest.date&&x.date<latest.date)?.value;
    const disputed=!latest.confirmedByA&&(new Set(latests.map(x=>x.value)).size!==1||cands.some(c=>c.id!==latest.id&&c.value!==latest.value&&latest.date&&latest.date===c.date));
    if(disputed)return '<div class="candidate-card"><div class="row"><strong>'+esc(latest.label||labelFor(key))+'</strong>'+badge('결정일 확인 필요','amber')+'</div><p>자료의 값과 결정일을 비교해 전임자가 확인한 값을 기록하세요.</p><div class="stack">'+cands.map(c=>'<div class="row candidate-option"><div><strong>'+esc(c.value??'미확인')+'</strong> <span class="small">'+esc(c.date||'결정일 미확인')+'</span><div class="small">'+esc(source(c.source))+'</div></div>'+(!locked&&c.value!=null&&!c.confirmedByA?button('이 값 확인','confirm:'+key+':'+c.id,'quiet'):'')+'</div>').join('')+'</div></div>';
    return '<div class="candidate-card"><div class="row"><div><span class="small">'+esc(latest.label||labelFor(key))+' · 최신 후보</span><div class="candidate-values">'+(previous!=null?'<span class="prior">'+esc(previous)+'</span><span class="arrow">→</span>':'')+'<strong>'+esc(latest.value??'미확인')+'</strong></div></div>'+badge(latest.confirmedByA?'A 확인 완료':'최신 후보',latest.confirmedByA?'green':'blue')+'</div><div class="small">'+esc(latest.date||'결정일 미확인')+' · '+esc(source(latest.source))+'</div>'+(latest.reason?'<p>'+esc(latest.reason)+'</p>':'')+(locked?'':(latest.confirmedByA||latest.value==null?'':button('최신 값으로 확인','confirm:'+key+':'+latest.id,'primary')))+(cands.length>1?'<details><summary>이전 자료 및 후보 '+cands.length+'건</summary><div class="stack">'+cands.map(c=>'<div class="row candidate-option"><div><strong>'+esc(c.value??'미확인')+'</strong> <span class="small">'+esc(c.date||'결정일 미확인')+'</span><div class="small">'+esc(source(c.source))+'</div></div>'+(!locked&&c.value!=null&&!c.confirmedByA?button('이 값 확인','confirm:'+key+':'+c.id,'quiet'):'')+'</div>').join('')+'</div></details>':'')+'</div>';
  }).join('')+'</div>';
}
function alphaQuestions(d,locked){
  if(!d.questions?.length)return empty('추가 질문이 없습니다.','자료에서 확인한 항목을 검토하세요.');
  const questions=[...d.questions].sort((a,b)=>Number(b.state==='open')-Number(a.state==='open'));
  return '<div class="stack">'+questions.map(q=>{
    const item=d.items.find(i=>i.key===q.itemKey);
    const qBadge=q.state==='resolved'?badge('자료에서 확인','green'):q.state==='answered'?badge('답변 완료','green'):q.state==='unknown'?badge('모름','amber'):badge('추가 확인','blue');
    return '<article class="question-card"><div class="row"><span class="bot-label">알파봇</span>'+qBadge+'</div><h3>'+esc(q.text)+'</h3>'+(q.state!=='open'?'<div class="callout">'+esc(item?.value??(q.state==='unknown'?'모름':'자료 확인 완료'))+'<div class="small">'+esc(source(item?.source))+'</div></div>':locked?'<p class="muted">답변 입력이 잠겼습니다.</p>':'<form data-form="answer:'+esc(q.id)+'" class="field-group"><label class="field"><span>답변</span><textarea name="answer" placeholder="확인한 내용을 입력하세요." required></textarea></label><div class="actions"><button class="button primary">답변 저장</button>'+button('모름','unknown:'+q.id,'secondary')+'</div></form>')+'</article>';
  }).join('')+'</div>';
}
export const draftScreen={
  errorItems:items=>items.map(labelFor),
  async load(role,info,signal){
    let draft=null,knowledge=[];
    try{draft=await api.draft(role,signal);}catch(e){if(e.status!==404)throw e;}
    if(draft){try{knowledge=await api.knowledge(role,'work',signal);}catch(e){if(e.status!==404)throw e;}}
    return {draft,knowledge};
  },
  render({info,data}){
    const d=data?.draft;
    if(!d)return head('인수인계 작성','자료의 근거를 확인하고 인수인계서를 작성합니다.')+(info?.status==='processing'?'<div class="loading"><span class="spinner"></span> 알파봇 초안 생성 대기 중…</div>':empty('아직 작성할 초안이 없습니다.','자료를 수집한 뒤 초안을 생성하세요.',routeButton('자료 수집으로 이동','/')));
    const locked=d.status!=='draft'||d.botStatus==='running',missing=d.missingItems||[];
    const allItems=Object.entries(fixedLabels).map(([key,label])=>d.items.find(i=>i.key===key)||{key,label,value:null,state:'empty',source:null}).concat(d.items.filter(i=>!(i.key in fixedLabels)));
    const filled=allItems.filter(i=>i.key in fixedLabels&&i.state==='filled').length;
    const approveButton=button(d.status==='pending'?'승인 대기 중':d.status==='approved'?'승인 완료':'승인 요청','submit-draft','primary',locked||d.botStatus==='failed');
    const status=d.botStatus==='running'?'<div class="callout"><span class="spinner"></span> 알파봇이 초안과 보완 질문을 만들고 있습니다.</div>':d.botStatus==='failed'?'<div class="callout warn">알파봇 처리 실패 · '+esc(reasonText[d.botReason]||'오류')+' '+button('다시 만들기','rebuild')+'</div>':d.status==='pending'?'<div class="callout">검토 요청 '+esc(d.reviewId)+' · 상급자 승인 전까지 수정할 수 없습니다.</div>':d.status==='approved'?'<div class="callout">인수인계서가 승인되어 수정할 수 없습니다.</div>':'';
    const required=missing.length?'<div class="callout warn">확인이 필요한 필수 항목: '+esc(missing.map(labelFor).join(', '))+'</div>':'';
    const reject=d.rejectReason?'<div class="notice warning">반려 사유: '+esc(d.rejectReason)+'</div>':'';
    const progress='<div class="draft-progress"><div><span class="small">필수 항목</span><strong>'+filled+' / 8 <small>채움</small></strong></div><div class="progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="8" aria-valuenow="'+filled+'" aria-label="필수 항목 채움"><div style="width:'+Math.min(100,filled/8*100)+'%"></div></div>'+badge(d.canSubmit?'승인 요청 가능':d.status==='draft'?'확인 필요':d.status==='pending'?'승인 대기':'승인 완료',d.canSubmit?'green':'amber')+'</div>';
    return head('인수인계 작성','알파봇이 자료에서 찾은 값과 출처를 검토하세요.',approveButton,'STEP 02 · 전임자')+reject+status+progress+required+
      '<div class="grid-two"><div>'+section('인수인계서 초안',candidateCards(d,data.knowledge,locked)+itemTable(allItems,{editable:!locked,missing}),badge(locked?'읽기 전용':'편집 가능',locked?'neutral':'green'))+
      section('작업본 지식 표',data.knowledge.length?'<div class="scroll-region">'+table(['항목','값','결정일','출처','이전 값'],data.knowledge.map(i=>'<tr><td>'+esc(i.label)+'</td><td>'+esc(i.value??'미확인')+'</td><td>'+esc(i.date??'—')+'</td><td>'+esc(source(i.source))+'</td><td>'+esc(i.previousValue??'—')+'</td></tr>'))+'</div>':empty('지식 표가 비어 있습니다.'))+'</div><div>'+
      section('알파봇 보완 질문',alphaQuestions(d,locked),badge(d.questions.filter(q=>q.state==='open').length+'개 확인 필요','blue'))+'</div></div>';
  },
  action(action,c){
    const d=c.data?.draft;if(!d)return;
    if(action==='submit-draft')c.mutate(r=>c.api.submit(r),{success:'상급자에게 승인 요청을 보냈습니다.'});
    if(action==='rebuild')c.mutate(r=>c.api.rebuildDraft(r),{success:'알파봇 초안을 다시 만들고 있습니다.'});
    if(action==='no-issues')c.mutate(r=>c.api.editItem(r,'open_issues','없음'),{success:'남은 이슈 없음으로 확인했습니다.'});
    if(action.startsWith('edit:')){
      const key=action.slice(5),item=d.items.find(i=>i.key===key);
      c.openDialog((item?.label||labelFor(key))+' 수정','<form data-form="edit:'+esc(key)+'" class="dialog-body field-group"><label class="field"><span>값</span><textarea name="value">'+esc(item?.value??'')+'</textarea></label><div class="small">직접 작성한 값의 출처는 A 작성으로 기록됩니다.</div><div class="actions"><button class="button primary">저장</button>'+button('취소','close-dialog','secondary')+'</div></form>');
    }
    if(action.startsWith('confirm:')){const [,key,...parts]=action.split(':');c.mutate(r=>c.api.confirmCandidate(r,key,parts.join(':')),{success:'자료 출처와 함께 최신 후보를 확인했습니다.'});}
    if(action.startsWith('unknown:'))c.mutate(r=>c.api.answerQuestion(r,action.slice(8),{unknown:true}),{success:'모름으로 기록했습니다.'});
  },
  submit(name,form,c){
    if(name.startsWith('edit:'))c.mutate(r=>c.api.editItem(r,name.slice(5),String(form.get('value')??'').trim()),{success:'값을 수정했습니다.',after:c.closeDialog});
    if(name.startsWith('answer:')){const answer=String(form.get('answer')??'').trim();if(!answer){c.setMessage({tone:'warning',text:'답변을 입력해 주세요.'});return;}c.mutate(r=>c.api.answerQuestion(r,name.slice(7),{answer}),{success:'A 답변을 저장했습니다.'});}
  }
};
