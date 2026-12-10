import {esc,button,badge,empty,source} from './app.js';
export const table=(headers,rows)=>'<div class="table-wrap"><table><thead><tr>'+headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
export const routeButton=(text,path,kind='primary')=>'<a class="button '+kind+'" href="'+path+'" data-route="'+path+'">'+esc(text)+'</a>';
export const fixedLabels={customer:'고객사·사업명',po_number:'발주 번호',spec:'장비 사양',quantity:'장비 수량',delivery_date:'납품일',delivery_site:'납품 장소',unit_cost:'매입 단가',open_issues:'진행 중 이슈·다음 할 일'};
export const labelFor=(k)=>fixedLabels[k]||k;
export const reasonText={timeout:'시간 초과',error:'호출 오류',index_building:'색인 준비 중',index_failed:'색인 생성 실패'};
export const itemBadge=(state)=>state==='filled'?badge('채움','green'):state==='unknown'?badge('모름','amber'):badge('확인 필요','amber');
export function itemTable(items,{editable=false,missing=[]}={}){
  const rows=items.map(i=>'<tr class="'+(missing.includes(i.key)?'missing-row':'')+'"><td><strong>'+esc(i.label||labelFor(i.key))+'</strong><div class="small">'+itemBadge(i.state)+'</div></td><td><strong>'+esc(i.value??'—')+'</strong>'+(i.fileValue!=null&&i.fileValue!==i.value?'<span class="small">자료 값: '+esc(i.fileValue)+'</span>':'')+'</td><td><span class="source-tag">'+esc(source(i.source))+'</span></td>'+(editable?'<td>'+button('수정','edit:'+i.key,'quiet')+(i.key==='open_issues'?button('없음','no-issues','quiet'):'')+'</td>':'')+'</tr>');
  return rows.length?table(['항목','값','출처',...(editable?['작업']:[])],rows):empty('표시할 항목이 없습니다.');
}
export const buildBadge=(state)=>state==='ready'?badge('준비 완료','green'):state==='failed'?badge('실패','red'):badge('준비 중','blue');
export function downloadBlob(blob,filename){
  const href=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=href;a.download=filename;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(href),1000);
}
export function downloadVersion(c,kind,version){
  return c.mutate(r=>kind==='package'?c.api.downloadPackage(r,version):c.api.downloadHandover(r,version),
    {after:blob=>downloadBlob(blob,kind==='package'?'handover-v'+version+'.zip':'handover-v'+version+'.md'),success:kind==='package'?'워크플로우 패키지를 내려받았습니다.':'인수인계서를 내려받았습니다.',refreshAfter:false});
}
// Render server Markdown as text-only structural HTML; no embedded HTML or remote resources.
export function documentHTML(md){
  return '<div class="markdown-doc">'+String(md||'').split(/\r?\n/).map(line=>{
    const h=line.match(/^(#{1,6})\s+(.+)$/);
    if(h){const size=Math.min(h[1].length+1,6);return '<h'+size+'>'+esc(h[2])+'</h'+size+'>';}
    if(/^\s*[-*]\s+/.test(line))return '<div class="md-bullet">• '+esc(line.replace(/^\s*[-*]\s+/,''))+'</div>';
    if(!line.trim())return '';
    return '<p>'+esc(line)+'</p>';
  }).join('')+'</div>';
}
