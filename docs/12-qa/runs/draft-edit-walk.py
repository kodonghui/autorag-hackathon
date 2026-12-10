"""Actual A quantity conflict edit and long candidate panel on a disposable latest draft."""
import requests,json
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:18103';ROOT=BASE+'/api/cases/case-1'
OUT=Path(__file__).with_name('independent-walk');rows=[]
def get(path,r='A'):return requests.get(ROOT+path,headers={'X-Role':r},timeout=10).json()
def report(q,label,screen,expected,obs,ok):
    shot='latest-draft-edit-'+label+'.png';q.screenshot(path=str(OUT/shot))
    rows.append(dict(label=label,screen=screen,expected=expected,observed=obs,status='pass' if ok else 'fail',screenshot=shot))
    (OUT/'latest-draft-edit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(label,rows[-1]['status'],flush=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=str(Path.home()/'.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell'))
 q=b.new_page(viewport={'width':1920,'height':1080},locale='ko-KR');q.goto(BASE+'/draft?mock=0');q.wait_for_timeout(500)
 d=get('/draft');assert d['status']=='draft' and d['botStatus']=='ok'
 quantity=next(i for i in d['items'] if i['key']=='quantity')
 before=len([x for x in get('/audit','C') if x['action']=='edit_item' and x['targetId']=='quantity'])
 count=len(quantity.get('candidates',[]));prior=quantity['value']
 # The fixture currently has the approved material's 6; choose a distinct QA edit
 # to prove that the displayed material value is retained separately.
 q.locator('[data-act="edit:quantity"]').click();q.locator('textarea[name="value"]').fill('7')
 with q.expect_response(lambda r:r.url.endswith('/draft/items/quantity') and r.request.method=='PATCH') as res:q.get_by_role('button',name='저장',exact=True).click()
 q.wait_for_timeout(350)
 item=next(i for i in get('/draft')['items'] if i['key']=='quantity')
 after=len([x for x in get('/audit','C') if x['action']=='edit_item' and x['targetId']=='quantity'])
 obs={'HTTP':res.value.status,'value':item['value'],'sourceKind':(item.get('source') or {}).get('kind'),'fileValue':item.get('fileValue'),'candidatesBefore':count,'candidatesAfter':len(item.get('candidates',[])),'auditDelta':after-before}
 report(q,'a-direct-conflict','SCR-02#normal','A 직접 수정, 자료 후보·원래 값 보존, audit 1건',obs,res.value.status==200 and item['value']=='7' and (item.get('source') or {}).get('kind')=='A' and len(item.get('candidates',[]))==count and after-before==1)
 # Expand long quantity candidate detail using the actual label.
 details=q.locator('details').filter(has_text='이전 자료 및 후보').first
 if details.count():
  details.locator('summary').click();q.wait_for_timeout(200)
  q.mouse.move(950,710);q.mouse.wheel(0,1100);q.wait_for_timeout(250)
  report(q,'candidate-expanded','SCR-02#normal','후보 목록 열고 스크롤, 오버플로 없음',{'open':details.get_attribute('open') is not None,'width':q.evaluate('document.documentElement.scrollWidth')},details.get_attribute('open') is not None and q.evaluate('document.documentElement.scrollWidth<=innerWidth'))
 # Restore the original value in this QA-only draft.
 q.locator('[data-act="edit:quantity"]').click();q.locator('textarea[name="value"]').fill(str(prior))
 with q.expect_response(lambda r:r.url.endswith('/draft/items/quantity') and r.request.method=='PATCH') as res:q.get_by_role('button',name='저장',exact=True).click()
 assert res.value.status==200
 b.close()
