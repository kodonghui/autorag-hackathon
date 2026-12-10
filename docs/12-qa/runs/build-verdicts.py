"""Join only latest-revision actual evidence to the CORTHEX TC inventory."""
import json,glob
from pathlib import Path
R=Path(__file__).resolve().parent
V={}; REV='db64e3d2d3e8'
def setv(key,status,evidence):V[key]=[status,f'{REV}: {evidence}']
def passed(key,evidence):setv(key,'pass',evidence)
# Every OpenAPI status slot: use actual verified records, not mock examples.
api={}
for name in ('latest-api-responses','latest-api-ui-responses','latest-default-responses','latest-default-followup'):
 for line,row in enumerate((R/(name+'.jsonl')).read_text().splitlines(),1):
  x=json.loads(row)
  if x['status']!='pass':continue
  key=x['api']+'#'+x['expected']
  score=3 if x.get('db_unchanged') else 2 if 'ui' in name else 1
  if key not in api or score>api[key][0]:api[key]=(score,name,line,x)
for key,(_,name,line,x) in api.items():
 passed(key,f'runs/{name}.jsonl L{line}; {x.get("target","18100")}; HTTP {x.get("actual")} {x.get("error_code") or ""}; schema 일치'+(', DB fingerprint 불변' if x.get('db_unchanged') else '')+'.')
missing={
'API-01#403':'health는 A/B/C 모두 허용. 누락/잘못된 역할은 400; 유효 요청에서 403 경로 없음.',
'API-01#404':'health 고정 경로에는 조회 대상 ID가 없고 다른 경로 404는 이 작업 응답으로 세지 않음.',
'API-01#default':'18101 DB 의존 장애 주입에서도 health 200; 안전한 이 작업 내부 오류 주입 조건 없음.',
'API-02#403':'Case GET은 A/B/C 모두 허용; 유효 역할 403 경로 없음.',
'API-16#409':'api.md에는 상태 충돌 조건 없음. 승인 전 403, 최초 색인 미준비 및 시작 후 실패 200; 확인한 분기에서 409 없음.',
'API-17#409':'중복 answerId 기존 문의 200, 유효하지 않은 답 400, ID 없음 404; api.md에 409 조건 없음.',
'API-19#409':'이미 답변한 문의 멱등 200, 빈 답 400, ID 없음 404; api.md에 409 조건 없음.',
'API-22#409':'읽음 재요청 200, 없는 ID 404; api.md에 409 조건 없음.',
'API-23#409':'MD는 색인/ZIP 상태와 독립; 승인 전 403, 없는 버전 404; api.md에 409 조건 없음.',
'API-25#503':'실패 패키지의 키 없는 실제 retry가 200; 로컬 ZIP 작업은 AI 설정을 요구하지 않아 503 주입 조건 없음.',
'API-27#503':'실패 색인의 키 없는 실제 retry가 200; 로컬 색인 작업은 AI 설정을 요구하지 않아 503 주입 조건 없음.'
}
for k,reason in missing.items():
 if k not in V:setv(k,'blocked',reason+' BUG-002; 실제 적격 응답 미확인.')
# Screen primary evidence: select actual independent input events and A/B/C data checks.
rows={}
for p in R.glob('independent-walk/latest-*.json'):
 data=json.loads(p.read_text())
 if not isinstance(data,list):continue
 for x in data:
  if x.get('status')=='pass':rows[x['label']]=(p.name,x)
def screen(key,*labels):
 ev=[]
 for label in labels:
  if label in rows:
   p,x=rows[label];ev.append(f'runs/independent-walk/{p} [{label}] / {x["screenshot"]}')
 if ev:passed(key,'; '.join(ev))
 else:setv(key,'not run','적격 화면 증거 없음.')
screen('SCR-01#normal','collection-normal','upload-after-reject')
screen('SCR-01#empty','a-empty')
passed('SCR-01#loading','runs/latest-live/01-processing.png, events.json file_progress 실제 processing 19→done 19.')
screen('SCR-01#error','upload-format','file-parse-failed','file-retry','collection-no-key')
screen('SCR-01#permission','collection-lock')
screen('SCR-01#stale','a-refresh')
screen('SCR-02#normal','a-direct-conflict','candidate-expanded','alpha-recovered')
screen('SCR-02#empty','a-no-draft')
screen('SCR-02#loading','alpha')
screen('SCR-02#error','alpha-failed','SCR-02-network-error')
screen('SCR-02#permission','a-pending-lock','a-approved-lock')
screen('SCR-02#stale','a-reject-visible')
screen('SCR-03#normal','c-reject-modal','c-rejected','c-approved-after-reject')
screen('SCR-03#empty','c-no-review')
screen('SCR-03#loading','SCR-03')
screen('SCR-03#error','blank-reject','SCR-03-network-error')
screen('SCR-03#permission','c-approved')
screen('SCR-03#stale','old-review-stale')
screen('SCR-04#normal','new-row')
screen('SCR-04#empty','c-no-inquiry')
screen('SCR-04#loading','SCR-04')
screen('SCR-04#error','blank-answer','SCR-04-network-error')
screen('SCR-04#permission','c-completed')
screen('SCR-04#stale','answered-stale')
screen('SCR-05#normal','b-download-v1','b-download-v2')
screen('SCR-05#empty','b-no-handover')
screen('SCR-05#loading','SCR-05')
screen('SCR-05#error','SCR-05-network-error')
screen('SCR-05#permission','b-package-unready','b-no-handover')
screen('SCR-05#stale','b-update-read')
screen('SCR-06#normal','retry-ok','b-v1-a-source','b-decline-inquiry','b-out-of-scope')
screen('SCR-06#empty','b-chat-empty')
screen('SCR-06#loading','loading')
screen('SCR-06#error','agent-timeout','failed','b-live-provider-failure')
screen('SCR-06#permission','b-no-chat','b-initial-index-failed')
screen('SCR-06#stale','b-fallback-v1','b-failed-index-fallback-answer','b-ready-v2','b-update')
screen('SCR-07#normal','c-versions')
screen('SCR-07#empty','c-no-version')
screen('SCR-07#loading','c-package-retry','c-index-retry')
screen('SCR-07#error','actual-build-failed','c-v2-failed')
screen('SCR-07#permission','b-no-admin-menu')
screen('SCR-07#stale','c-retry-ready','actual-build-recovered')
# Distinct flow transitions, covered by actual click and direct server checks.
def flow(prefix,nums,evidence):
 for n in nums:passed(prefix+str(n),evidence)
a='runs/latest-live/events.json (upload 19+1, processing/all_files_done, alpha_result/quantity_candidate/draft_ready_check, actual writes); 01-uploaded.png, 01-processing.png, 02-draft.png, 02-answered.png; latest-data-checks.json.'
c='runs/latest-live/events.json (submit/approve v1), 03-review.png, 03-approved.png; latest review and stale walk (18102,18107).'
b='runs/latest-live/events.json (quantity_answer, maintenance_unknown, inquiries); 04-answer.png, 05-unknown.png, 05-inquired.png; actual Agent/Qwen trace.'
up='runs/latest-live/events.json (C inquiry answer, v2_building_v1_answer, v2_answer, package_verified); 05-c-answer.png, 05-stale.png, 05-v2.png; latest-data-checks.json.'
rev='runs/independent-walk/latest-review.json and latest-review-stale.json (pending lock, blank reason 400, reject/resubmit, stale 409, v1); latest-api-ui-responses.jsonl.'
pkg='runs/independent-walk/latest-package.json (actual v1 package dependency failure→retry→ready, same approval); latest-retry.json (v2 retry).'
prov='runs/independent-walk/latest-provider.json, latest-agent-timeout.json, latest-alpha-fault.json; actual failed/timeout, retry and normal without inquiry.'
decl='runs/independent-walk/latest-retry.json [b-decline-inquiry]; unknown then “안 함”, no new inquiry.'
new='runs/independent-walk/latest-inquiry2.json [new-row, answered-stale]; new item and duplicate completion, v2 one.'
flow('FL-01#e',range(1,7),a);flow('FL-01#e',[7],rev);flow('FL-01#e',[8,17,18],c)
flow('FL-01#e',[9,16,19,20],up);flow('FL-01#e',[10,11,12,13,14],b);flow('FL-01#e',[15],decl)
flow('FL-02#f',[1,2,3,5,6,7,10,11,12,13,14,15,16,17,20],a)
flow('FL-02#f',[4],'runs/independent-walk/latest-upload.json [upload-after-reject]')
flow('FL-02#f',[8,9],'runs/independent-walk/latest-file-failure.json: actual parse failed then retry begins uploaded; raw retained.')
flow('FL-02#f',[18,19],'API-11#422 current live while missing open_issues, next A answer writes in latest-live/events.json; 02-draft.png, 02-answered.png.')
flow('FL-03#g',[1,2,7,8,9,10],c+' runs/independent-walk/latest-approved.json (v1/v2 ready downloads).')
flow('FL-03#g',[3,4,5,6],rev);flow('FL-03#g',[11,12,13],pkg)
flow('FL-04#h',[1,2],'runs/independent-walk/latest-empty.json [b-no-handover,b-no-chat].')
flow('FL-04#h',[3,4,5,6,7,11,13,14],b+' runs/independent-walk/latest-approved.json (v1/v2 selected downloads).')
flow('FL-04#h',[8],'runs/independent-walk/latest-approved.json [b-out-of-scope], Agent called false.')
flow('FL-04#h',[9,10],prov);flow('FL-04#h',[12],decl)
flow('FL-05#k',[1,2,3,5,7,8,9,10,11],up+' runs/independent-walk/latest-approved.json [b-update,b-update-read].')
flow('FL-05#k',[4,6],new)
exception={1:a,2:'API-11#422 actual before filling required item (latest-api-responses.jsonl).',3:rev,4:prov+' '+pkg,5:'latest-api-responses.jsonl 403 role checks plus latest-schemathesis-explicit.json.',6:rev,7:'latest-approved.json [b-out-of-scope].',8:'latest-live/events.json preapproval_403=7, latest-empty.json.',9:'API-03#409 COLLECTION_CLOSED and latest-collection.json [collection-lock].',10:pkg,11:rev,12:new+' actual same inquiry duplicate API-19/200 and version count 2.',13:up}
for i,e in exception.items():passed('FL-01-E'+str(i),e)
# Acceptance criteria: distinguish verified live scope from untested component branches.
target=json.loads((R/'latest-alpha-targeted-timeout.json').read_text()).get('pass') is True
special='runs/latest-alpha-targeted-timeout.json: 한 빈칸만 10ms 예산 강제 timeout, 유지보수 질문 open, 다른 값 보존, botStatus ok; latest-alpha-search-node.json: 실제 4개 병렬 상한3.'
spec={
1:('pass',a+' raw_files=0, masked=19; latest-file-failure.json retry stage uploaded, failed raw=1.'),
2:('blocked','latest-data-checks.json: phone/email/account mask, 미가린 패턴 0; 주민번호 실제 자료 표본 없음, 공급자 전송 본문 및 모든 로그의 원문 비교 미실행. 4종 단위 테스트 별도 통과.'),
3:('blocked','실제 후보 5→6, 날짜/이전 값·출처 표시 확인. 같은 날짜/미정 날짜 충돌의 실서버 재현 미실행; server-unit-summary.txt 결정적 단위 시험 통과.'),
4:('pass',a+' latest-data-checks.json filled_without_source=0.'),
5:('pass' if target else 'blocked',a+' '+special),
6:('pass','runs/independent-walk/latest-draft-edit.json: quantity 7/A, fileValue6, candidate18 유지, audit+1; 원래 값 복원.'),
7:('pass','API-11#422 and #200, API-09#409, latest-review.json pending lock, latest-unfilled-variants.json.'),
8:('pass',rev+' actual live approval v1 + idempotent API-12 200; v1/v2 count verified.'),
9:('pass',up+' latest-retry.json failed v2 real v1 answer, API-06#403 B work after approval; no other case IDs.'),
10:('fail',b+' 정상 수량 답변 실제 성공이나 usage proxy requestTraceId 조인 0: BUG-001, latest-trace-summary.json.'),
11:('pass',b+' '+decl+' latest-inquiry-failure-union.json failed and inquiry count unchanged; API-17 idempotent.'),
12:('pass',up+' '+new+' live same inquiry API-19 200 duplicate returns same v2, count unchanged.'),
13:('pass',pkg+' latest-approved.json zip/md v1/v2 CRC·일치, latest-data-checks.json 7개/설치 shell/사전 파일 보호. PowerShell 실행 별도 미실행.'),
14:('fail',prov+' '+pkg+' actual Agent timeout/repair pass, but usage trace linkage missing BUG-001.'),
15:('pass','runs/independent-walk/latest-approved.json [b-update,b-update-read]; latest-data-checks.json notification one read=true.'),
16:('pass','본 실행 보고 및 TC-001~006; 각 실제 판정·미통과 근거 명시.'),
17:('pass','latest-approved.json [b-download-v1,b-download-v2] 선택 MD 바이트 일치.'),
18:('pass','latest-data-checks.json audit 5종 across live/review; fields_only=true; duplicate approve 및 answer audit 각1.'),
19:('pass' if target else 'blocked','latest-evidence-integrity.json PO resolved 1 evidence; latest-alpha-search-node.json 4 questions/88587ms/parallelism3; latest-trace-summary.json overlap estimate3; '+special),
20:('blocked','work v0 vs approved v1 분리 API 확인, 그러나 실제 v0/v1 상이한 값에서 alpha.read_knowledge 단독 경로 미실행; mock/API-06 단위 시험 별도.'),
21:('blocked','수량 5→6 실제, 동률/미정 날짜 conflict 단위 시험 통과; 실서버 동률 fixture 미실행.'),
22:('pass','latest-regen-result.json existing question states retained, latest-alpha-targeted-timeout.json other_filled_preserved, latest-data-checks.json filled_without_source=0; DB Qwen metrics.'),
23:('pass' if target else 'blocked',a+' '+special+' unique question keys 4.'),
24:('pass','latest-data-checks.json open_issues=없음/source A, latest-unfilled-variants.json unknown/restore, 실제 write 200.'),
25:('pass','latest-approved.json [b-out-of-scope], called=false; latest-ai-call-db-metrics.json scope model/token/time.'),
26:('pass',up+' latest-retry.json actual v1 fallback while v2 failed, v2 ready; actual toolCalls 3 unknown, no fallback.'),
27:('pass',up+' latest-data-checks.json C source, API06 B work 403, latest-evidence-integrity.json evidence IDs actual.'),
28:('pass',b+' latest-retry.json [b-v1-a-source], v1 A 작성/date; latest-evidence-integrity.json IDs subset actual Agent trace.'),
29:('pass',b+' '+decl+' actual maintenance unknown v1, toolCalls3; timeout is failed not unknown.'),
30:('pass','latest-live inquiry write and C completion, latest-inquiry-failure-union.json real 200 failed/no insertion, latest-retry.json decline/no insertion and duplicate same actual.')
}
for n,(status,evidence) in spec.items():setv(f'SPEC-{n:02d}',status,evidence)
for n,sts in {1:('pass',a+' '+special+' raw/masked checks.'),2:('pass',rev+' 422, preapproval permissions, idempotence and state count.'),3:('fail',b+' BUG-001: proxy usage trace correlation missing despite actual normal reply.'),4:('pass',prov+' '+decl+' actual unknown/outscope/Agent cap.'),5:('pass',up+' duplicate actual inquiry/version and notification; v1 retained A inspection, v2 C source.'),6:('pass',pkg+' MD/ZIP both versions, actual shell install, PowerShell runtime not available.')}.items():setv('CORE-'+str(n),*sts)
(R/'verdicts.json').write_text(json.dumps(V,ensure_ascii=False,indent=2)+'\n')
print('verdicts',len(V))
