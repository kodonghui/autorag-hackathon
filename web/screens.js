import {esc,badge,button,empty,section,head,stat,source} from './app.js';
import {draftScreen} from './draft.js';
import {reviewScreen} from './review.js';
import {inquiryScreen} from './inquiries.js';
import {handoverScreen,chatScreen} from './beta.js';
import {versionsScreen} from './versions.js';
import {reasonText} from './components.js';
const table=(headers,rows)=>'<div class="table-wrap"><table><thead><tr>'+headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
const fileStage={uploaded:'업로드',masked:'개인정보 가리기',indexed:'색인',extracted:'값 추출'};
const fileState={queued:['대기','neutral'],processing:['처리 중','blue'],done:['완료','green'],failed:['실패','red']};
const routeButton=(text,path,kind='primary')=>'<a class="button '+kind+'" href="'+path+'" data-route="'+path+'">'+esc(text)+'</a>';
const files={
  async load(role,info,signal,ui){
    const files=await import('./api.js').then(({api})=>api.files(role,signal));
    let draft=null;
    if(info.collectionClosed&&files.every(f=>f.status==='done')){
      try{draft=await import('./api.js').then(({api})=>api.draft(role,signal));}
      catch(e){if(e.status!==404)throw e;}
    }
    return {files,draft};
  },
  render({info,data,ui,busy}){
    if(!info||!data)return head('자료 수집','인수인계 자료를 모으고 지식으로 정리합니다.')+empty('자료를 조회하지 못했습니다.','연결 상태를 확인해 주세요.',button('다시 조회','refresh','primary'));
    const list=data.files,closed=info.collectionClosed;
    const done=list.filter(f=>f.status==='done').length,failed=list.filter(f=>f.status==='failed').length;
    const draft=data.draft, generating=closed&&!failed&&done===list.length&&(!draft||draft.botStatus==='running');
    const complete=closed&&!failed&&done===list.length&&draft?.botStatus==='ok';
    const action=complete?routeButton('인수인계 작성으로 이동','/draft'):closed?button(generating?'알파봇 초안 생성 중':'수집 완료','noop','primary',true):button('수집 끝내기','close-collection','primary',!list.length||busy);
    const rows=list.map(f=>'<tr><td><strong>'+esc(f.name)+'</strong>'+(f.error?'<span class="small error-text">'+esc(f.error)+'</span>':'')+'</td><td>'+esc(f.type.toUpperCase())+'</td><td>'+esc(fileStage[f.stage]||f.stage)+'</td><td>'+badge(...(fileState[f.status]||['확인 필요','amber']))+'</td><td>'+ (f.status==='failed'?button('다시 하기','retry-file:'+f.id,'secondary',busy):'—')+'</td></tr>');
    const rejection=(ui.rejected||[]).length?'<div class="callout warn"><strong>업로드되지 않은 자료</strong><ul>'+ui.rejected.map(f=>'<li>'+esc(f.name)+' · '+esc(f.reason==='unsupported_type'?'지원하지 않는 파일 형식':f.reason)+'</li>').join('')+'</ul></div>':'';
    const form='<form data-form="upload" class="upload-area"><div class="upload-mark" aria-hidden="true">↑</div><div class="field"><span>인수인계 자료 선택</span><div class="file-picker"><input id="files" class="file-input" type="file" name="files" aria-label="인수인계 자료 선택" multiple '+(closed||busy?'disabled':'')+'><label for="files" class="file-trigger">파일 선택</label><span id="file-selection" class="small" aria-live="polite">선택한 파일 없음</span></div><small>XLSX · DOCX · PDF · EML · HWPX · PPTX</small></div><button class="button primary" '+(closed||busy?'disabled':'')+'>업로드</button></form>';
    const status=closed?(failed?'<div class="callout warn">처리하지 못한 자료가 있습니다. 해당 파일을 다시 처리한 뒤 초안을 확인하세요.</div>':generating?'<div class="callout"><span class="spinner"></span> 자료 처리가 끝났습니다. 알파봇이 초안을 생성하고 있습니다.</div>':complete?'<div class="callout">자료 처리와 초안 생성이 완료되었습니다.</div>':draft?.botStatus==='failed'?'<div class="callout warn">알파봇 초안 생성 실패 · '+esc(draft.botReason||'오류')+' '+button('초안 다시 만들기','retry-draft','secondary',busy)+'</div>':'<div class="callout"><span class="spinner"></span> 개인정보를 가린 뒤 색인과 지식 추출을 진행합니다.</div>'):'';
    return head('자료 수집','자료를 업로드하고 알파봇 초안을 생성합니다.',action,'STEP 01 · 전임자')+
      '<div class="stats">'+stat('수집한 자료',list.length+'개','업로드 성공')+stat('처리 완료',done+' / '+list.length+'개','가리기 · 색인 · 추출')+stat('처리 실패',failed+'개','재시도 가능')+stat('수집 상태',closed?'수집 종료':'수집 중',closed?'추가 업로드 잠김':'파일 추가 가능')+'</div>'+
      section('자료 업로드',form+rejection+status,closed?badge('읽기 전용','neutral'):badge('수집 중','green'))+
      section('수집 자료 '+list.length+'개',list.length?table(['파일명','형식','처리 단계','상태','작업'],rows):empty('아직 모인 자료가 없습니다.','인수인계할 업무 자료를 선택해 업로드하세요.'),button('새로고침','refresh'));
  },
  submit(name,form,c){
    if(name!=='upload')return;
    const list=form.getAll('files').filter(f=>f.name);
    if(!list.length){c.setMessage({tone:'warning',text:'파일을 선택해 주세요.'});return;}
    c.mutate(r=>c.api.upload(r,list),{success:result=>result.accepted.length+'개 자료가 등록되었습니다.',after:result=>{c.ui.rejected=result.rejected;}});
  },
  action(action,c){
    if(action==='close-collection')c.mutate(r=>c.api.closeCollection(r),{success:'자료 수집을 끝냈습니다. 처리를 시작합니다.'});
    if(action.startsWith('retry-file:'))c.mutate(r=>c.api.retryFile(r,action.slice(11)),{success:'파일을 다시 처리합니다.'});
    if(action==='retry-draft')c.mutate(r=>c.api.rebuildDraft(r),{success:'알파봇 초안을 다시 만들고 있습니다.'});
  },
  change(e){
    if(e.target.id!=='files')return;
    const selected=Array.from(e.target.files);
    const text=document.querySelector('#file-selection');
    if(text)text.textContent=selected.length>1?selected[0].name+' 외 '+(selected.length-1)+'개':selected[0]?.name||'선택한 파일 없음';
  }
};
export const screens={'/':files,'/draft':draftScreen,'/review':reviewScreen,'/inquiries':inquiryScreen,'/handover':handoverScreen,'/chat':chatScreen,'/versions':versionsScreen};
