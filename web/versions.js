import {api} from './api.js';
import {esc,badge,button,empty,section,head,stat,ver,fmtDate} from './app.js';
import {buildBadge,routeButton,downloadVersion,itemTable} from './components.js';
import {auditPanel} from './review.js';
function buildInfo(v,kind,busy){
  const status=v[kind+'Status'],error=v[kind+'Error'];
  const title=kind==='index'?'검색 색인':'워크플로우 패키지';
  const desc=status==='failed'?error||title+' 생성 실패':status==='ready'?(kind==='index'&&typeof v.indexBuildMs==='number'?'생성 시간 '+(v.indexBuildMs/1000).toLocaleString('ko-KR',{maximumFractionDigits:2})+'초':'생성 완료'):'백그라운드에서 생성 중입니다.';
  const action=status==='failed'?button('다시 만들기','retry-'+kind+':'+v.version,'secondary',busy):kind==='package'?button('ZIP 내려받기','download-package:'+v.version,'secondary',busy||status!=='ready'):'';
  return '<div class="version-build"><div class="row"><strong>'+title+'</strong>'+buildBadge(status)+'</div><p class="'+(status==='failed'?'error-text':'muted')+'">'+esc(desc)+'</p>'+(action?'<div class="actions">'+action+'</div>':'')+'</div>';
}
export const versionsScreen={
  async load(role,info,signal){
    const [versions,audit]=await Promise.all([api.versions(role,signal),api.audit(role,signal)]);
    return {versions,audit};
  },
  render({info,data,busy}){
    if(!info||!data)return head('버전 관리','승인본 색인과 패키지의 생성 상태를 확인합니다.')+empty('버전을 조회하지 못했습니다.','연결 상태를 확인해 주세요.',button('다시 조회','refresh','primary'));
    const list=data.versions.slice().sort((a,b)=>b.version-a.version);
    const cards=list.map(v=>'<article class="version-card"><div class="version-head"><div><div class="row"><h2>'+esc(ver(v.version))+'</h2>'+ (v.version===info.latestVersion?badge('최신 승인본','green'):'')+(v.version===info.searchableVersion?badge('검색 사용 중','blue'):'')+'</div><div class="small">'+esc(fmtDate(v.approvedAt))+' · '+esc(v.cause==='inquiry'?'문의 답변 반영':'인수인계 승인')+'</div></div>'+button('MD 내려받기','download-md:'+v.version,'secondary',busy)+'</div><div class="version-build-grid">'+buildInfo(v,'index',busy)+buildInfo(v,'package',busy)+'</div><details class="doc-details"><summary>승인본 항목 확인</summary>'+itemTable(v.items)+'</details></article>').join('');
    return head('버전 관리','승인 버전마다 색인과 워크플로우 패키지를 관리합니다.',routeButton('검토','/review','secondary')+routeButton('문의함','/inquiries','secondary'),'STEP 07 · 상급자')+
      '<div class="stats">'+stat('최신 승인본',ver(info.latestVersion),'문서 공개 버전')+stat('검색 가능 버전',ver(info.searchableVersion),'현재 사용 중인 색인')+stat('승인 버전',list.length+'개','독립 스냅샷')+'</div>'+
      (list.length?section('승인 버전 목록','<div class="stack">'+cards+'</div>',button('새로고침','refresh')):empty('아직 승인된 인수인계서가 없습니다.','검토를 승인하면 버전별 색인과 패키지를 확인할 수 있습니다.',routeButton('검토로 이동','/review')))+auditPanel(data.audit);
  },
  action(action,c){
    const [name,id]=action.split(':'),version=Number(id);
    if(name==='retry-index')c.mutate(r=>c.api.retryIndex(r,version),{success:ver(version)+' 검색 색인을 다시 만들고 있습니다.'});
    if(name==='retry-package')c.mutate(r=>c.api.retryPackage(r,version),{success:ver(version)+' 워크플로우 패키지를 다시 만들고 있습니다.'});
    if(name==='download-md')downloadVersion(c,'md',version);
    if(name==='download-package')downloadVersion(c,'package',version);
  }
};
