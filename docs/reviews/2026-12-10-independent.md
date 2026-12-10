# 독립 검토: 01~09 설계 문서 (2026-12-10)

> 상태: 검토 기록. 이 문서는 지적과 제안만 담고, 01~09 문서와 승인된 항목을 바꾸지 않음.

- 검토자: 설계에 참여하지 않은 독립 검토 세션(Orca 작업 task_22e7de0cd889)
- 기준 커밋: 처음 검토는 main `a4758c8`(09 WBS `b9b4c7e` 포함), 블로커는 이 커밋 기준으로 14:57 KST에 코디네이터에게 먼저 보냄. 블로커 반영은 main `add08ec`(15:00 KST)에서 다시 확인함.
- 읽은 문서: `docs/02-prd/`(brief·requirements·policies), `docs/decisions.md`, `docs/changes/2026-12-10-langgraph.md`, `docs/01-domain/domain.md`·`miro-seed.md`, `docs/03-user-flow/flows.md`, `docs/05-wireframe/`, `docs/05-erd/erd.md`, `docs/06-api/api.md`·`openapi.json`, `docs/04-functional-spec/spec.md`, `docs/10-wbs/wbs.md`, 제출 기준(`qwen-prep/inputs/submission-criteria-2026-12-10-1400.md`).
- 기준: CORTHEX corthex-define(04 기능 명세 점검), corthex-contract(06 API 점검), corthex-build(10 WBS 점검).

## 결론

- 블로커 6건(B1~B6) 중 5건과 B6의 (a)·(b)는 `add08ec`에 반영됨(아래 '블로커 반영 확인'). 남은 것은 B6 (c) 질문 하나.
- 블로커 밖에서는 높음 7건(반영으로 새로 생긴 H7 포함), 중간 14건, 낮음 5건. 추적 ID는 문서 사이에서 끊긴 곳이 없음(스크립트로 확인). 주로 남은 것은 API 계약과 화면·ERD 사이의 작은 차이, 시연 경로의 시간, 그리고 WBS의 시연 준비 작업 공백임.

## 확인한 것(통과)

| 확인 | 방법 | 결과 |
| --- | --- | --- |
| 문서가 참조하는 REQ·POL·CTX·TERM·SCR·TBL·API·SPEC·DEC가 모두 정의되어 있는지 | 정의 표와 참조를 정규식으로 대조하는 스크립트 | 개발 문서 사이에서 끊긴 참조 없음. 예외는 낮음 L1(삭제된 POL 인용)뿐 |
| REQ-001~032가 SPEC에 연결되는지 | 같은 스크립트 | 모두 연결됨. REQ-030은 '시간 나면'으로 SPEC에 보류 표시 |
| OpenAPI 27개 작업 | `x-corthex`, 응답별 example, `jsonschema`로 example 검증 | 27개 모두 API ID·SPEC·SCR 있음, 모든 응답에 example 있음, 스키마와 어긋나는 example 0건 |
| 09 WBS가 API-01~27·SPEC-01~30을 트랙에 배치하는지 | WBS 표의 ID 범위를 펼쳐 대조 | 서버·화면 두 트랙 모두 빠진 API·SPEC 없음(SPEC-16은 QA 작업 S10·W07이 맡음) |
| 13:00 이후 커밋만 인정 | `git log` 시각 | main 첫 커밋 13:02 KST, `dev/web-wip` `a682f62` 13:14 KST, `dev/server-wip` `9e89b6b` 13:14 KST. 13:00 전 커밋 없음 |
| AutoRAG Agent + qwen3.7-plus 실제 호출 | `qwen-prep/agent-gate/*/gate-result.json`(13:34 KST) | host·docker 두 번 모두 `success: true`, `model: qwen3.7-plus`, 걸린 시간 27,120ms·32,343ms. 서비스 서버 안 호출은 아직 아님(도메인 H-07 열림) |

## 블로커(14:57 KST 코디네이터에게 보냄)

| 순위 | 문서·ID | 무엇이 틀렸나 | 가장 작은 수정 |
| --- | --- | --- | --- |
| B1 | API-15 · SCR-07 · TASK-W06 | api.md는 `{version, approvedAt, cause, packageStatus, packageError?}`(indexStatus 없음), OpenAPI는 Version 전체(indexStatus 있음, packageError 없음). SCR-07은 버전별 색인 상태·시간·오류와 패키지 오류가 있어야 API-25·27 다시 하기를 그림 | API-15 = Version[]에 `packageError?`·`indexError?`·`indexBuildMs?`. api.md 행과 OpenAPI를 같게 |
| B2 | OpenAPI 스키마 vs api.md 자료형 | 화면에 필요한 속성이 스키마에 없음: `Answer.reason`, `Answer.trace.fallback`, 422 본문의 `items[]`, `Inquiry.answer·answeredAt·version`, `File.error`, `Version.packageError`. 상태값이 enum이 아님 | api.md의 TS 자료형을 OpenAPI 스키마에 그대로 옮김 |
| B3 | API-12 vs SPEC-08 · TBL-06 `UNIQUE(case_id, source_id)` | 같은 reviewId로 승인을 다시 보내면 SPEC-08·ERD는 기존 Version(200), api.md는 '대기 중이 아니면 409' | API-12: 같은 reviewId 재전송 → 200 기존 Version, 다른·오래된 reviewId → 409 |
| B4 | 시연 경로 FL-05 · SPEC-16 #5 · ERD 예시 행 | 시연용 '모름' 질문이 없음. DEC-008·SPEC-05에 따라 다음 정기 점검은 A가 초안에서 답하므로 v1에 들어감. ERD mock 행은 같은 내용을 C가 v2에서 만든 것으로 둠 | SPEC-16 #5에 질문을 이름으로 적고 ERD 예시 행을 맞춤(추천: DEC-003 ③ '유지보수 계약 체결 여부') |
| B5 | API-05 · SPEC 공통 규칙 | API-05는 200 본문에 최종 결과를 주는 동기 호출인데 SPEC은 처리 중 API-04, 끝나면 API-08을 조회하라고 함. 처리 시간은 몇 분일 수 있음(높음 H1) | API-05는 즉시 `processing`과 File[]를 돌려주고 처리는 백그라운드, 화면은 API-04 → API-08을 조회 |
| B6 | 가산점(Agent·Qwen) · SPEC-26 · SPEC-16 | (a) `trace.fallback` 경로가 녹화 중 돌면 Agent 장면을 잃음. (b) SPEC에 'Agent 내부 LLM = qwen3.7-plus' 문장이 없음. (c) 작업본 색인의 희소 모델 KURE-Sparse-nano는 Qwen이 아님(miro-seed.md:68) | (a) QA·녹화 때 fallback 끔, `trace.autorag.called=false` 장면은 다시 찍음. (b) SPEC 공통 규칙에 한 줄. (c) 'Qwen 모델만' 규칙이 LLM만 가리키는지 확인(검토자는 LLM만이라고 추정, 확인하지 않음) |

코디네이터 회신(15:00 KST 전후): B1~B6을 07·08에 반영 중. B4는 '유지보수 계약 체결 여부', B5는 비동기로 정함.

## 높음

| 순위 | 문서·ID | 무엇이 틀렸나 | 가장 작은 수정 |
| --- | --- | --- | --- |
| H1 | SPEC-04·SPEC-19 · TASK-S05 · 시연 영상 3분 | 알파봇은 빈칸마다 Agent 검색을 함. 게이트에서 Agent 한 번이 27~32초. 자료로 채울 빈칸 4개와 A에게 물을 빈칸 3개(DEC-003 ②·③)를 차례로 찾으면 수집 끝내기 한 번에 약 3~4분(추정, 7회 × 30초). B 질문도 한 번에 30초 안팎 | SPEC-19에 '빈칸 검색은 동시에 최대 N개(예: 3)' 또는 '빈칸 여러 개를 한 번의 Agent 검색으로' 중 하나를 적고, S05 완료 조건에 실제 걸린 시간 기록. 영상은 처리 구간을 잘라 쓰는 것을 I03에 적음 |
| H2 | SPEC-14 · api.md 오류 코드 · OpenAPI 503 | SPEC-14는 'failed 또는 503 AI_UNAVAILABLE'. api.md 오류 코드 목록에 AI_UNAVAILABLE이 없음. OpenAPI는 API-05·07·16·17·19·25·26·27에 503을 둠. 화면은 API-16 시간 초과가 200 `failed`인지 503인지 알 수 없음. API-19(답변 완료)는 AI를 부르지 않는데 503이 있음 | 규칙 한 줄: 시작된 요청의 외부 호출 실패는 200 + `status: failed`(답·trace 유지), 503은 시작 전 설정 누락(키 없음)만. api.md 목록에 `AI_UNAVAILABLE`(503)·`INTERNAL_ERROR`(default) 추가, API-19의 503은 빼거나 이유 적기 |
| H3 | API-07·08 Draft `bot_status`·`bot_reason`(add08ec에서 추가) | 추가는 됐지만 (1) 다른 속성은 모두 camelCase인데 이 둘만 snake_case라 화면 자료형이 섞임, (2) 값이 `ok`·`failed`뿐이라 API-07로 다시 만드는 동안 '만드는 중'을 표시할 수 없음(첫 생성은 404 대기로 정함) | `botStatus`·`botReason`으로 이름을 맞추고 `running` 값 추가. 이름을 지금 바꾸기 어렵다면 snake_case를 그대로 두고 두 트랙에 알림 |
| H4 | SPEC-09 · OpenAPI 403 NOT_APPROVED | 승인 전 B 차단은 API-14·16·17·20·23에만 `NOT_APPROVED` 예시가 있음. api.md는 API-15도 B에 403 NOT_APPROVED라고 적었는데 OpenAPI에 없음. API-06 `version=N`, API-18, API-21을 B가 승인 전에 부르면 무엇을 받는지 정해지지 않음 | API-15에 403 NOT_APPROVED 예시 추가(add08ec 뒤에도 API-15의 403 예시는 FORBIDDEN_ROLE 하나뿐). API-06(N)·API-18·API-21은 승인 전 B에 403 NOT_APPROVED 또는 빈 배열 중 하나로 정해 api.md에 적음 |
| H5 | TBL-13 `request_trace_id` · REQ-026 · SPEC-14 | ERD는 '응답의 traceId와 같음'이라 적었는데 Answer·Draft에 traceId가 없음. 화면 trace, ai_calls, LangSmith를 한 요청으로 묶을 공통 ID가 응답에 없음 | `Answer.trace.requestTraceId`·`langsmithRunId?` 추가(TBL-07에 `langsmith_run_id`는 이미 있음) |
| H6 | TBL-07 answers · `Answer.trace` | 응답의 `trace.autorag.query·hits·toolCalls·ms`와 `qwen.ms`를 저장하는 열이 없음(ai_calls에도 query·hits 없음). 답을 다시 읽는 API도 없음. SPEC-16 #3의 '측정 표본 수'와 README 근거를 나중에 모을 수 없음 | TBL-07에 `trace_json TEXT`(가린 검색어만) 한 열 추가 |
| H7 | SPEC-29 · SPEC-16 #5 · TBL-03 v1 `extra_maintenance_contract='모름'`(add08ec) | 시연 '모름' 질문의 v1 값이 문자 '모름'으로 승인본에 들어감. 승인본 색인에 이 행이 들어가면 Agent가 이 행을 찾아 오고 Qwen이 '모름으로 적혀 있습니다'를 `ok`로 답할 수 있음. SPEC-29는 '모름 값은 근거가 아님'이라고만 적고 어디서 거르는지 없음 | SPEC-26·27에 한 줄: 승인본 색인 문서에서 value='모름'(미확인) 항목을 빼거나, compose 전에 그 행에 연결된 근거를 버림. S07 완료 조건에 '유지보수 계약 질문 → status unknown' 실제 확인 |

## 중간

| 순위 | 문서·ID | 무엇이 틀렸나 | 가장 작은 수정 |
| --- | --- | --- | --- |
| M1 | API-19 · SPEC-12 | SPEC-12는 잘못된 항목 키 404, 문의가 다른 건이면 404. api.md 행의 오류는 400·403만 | api.md API-19 오류에 404 추가 |
| M2 | api.md 공통 오류 · API-03 | `UNSUPPORTED_TYPE`(415)가 목록에 있는데 어느 API도 돌려주지 않음(API-03은 200 + `rejected[]`) | 목록에서 415를 빼거나, 쓰는 경우를 한 줄로 정함 |
| M3 | TBL-10 `action` vs API-24 · SPEC-18 | DDL은 `retry_package`를 허용, API-24 enum과 SPEC-18은 5종. 색인 다시 하기(API-27)는 기록 대상이 아님 | 5종으로 둘지 `retry_package`·`retry_index`를 넣을지 정해 DDL·API-24·SPEC-18을 같게 |
| M4 | TBL-13 `graph` vs SPEC-30 | DDL의 graph enum에 `inquiry_draft`가 있는데 SPEC-30은 문의 초안을 베타봇 그래프 노드 `beta.compose_inquiry`로 둠. 장표 5·6 그래프 그림과 추적 이름이 갈림 | 문의 초안은 `graph='beta'`, `node='beta.compose_inquiry'`로 적고 enum에서 `inquiry_draft`를 뺌 |
| M5 | FL-03 T5~T7 · FL-01-E10 vs sitemap·SPEC-13 | 흐름은 패키지·색인 다시 하기를 'SCR-03 버전 목록'에 둠. 사이트맵·SPEC-13·W06은 SCR-07 | flows.md의 해당 SCR 열을 SCR-07로 |
| M6 | SPEC-05 · TBL-05 questions | '같은 항목 질문 중복 금지'를 막는 제약이 없음 | `CREATE UNIQUE INDEX questions_open_key ON questions(case_id, item_key) WHERE state='open'` 또는 서버 규칙으로 명시 |
| M7 | REQ-022 vs SPEC-15 | REQ-022는 '새 승인본이 생기면' 표시, SPEC-15는 'v2 이후'. v1 승인 때 알림을 만드는지 정해지지 않음(TBL-09는 버전마다 하나) | SPEC-15에 'v1 첫 공개는 알림 없음' 또는 'v1부터'를 한 줄로 |
| M8 | SPEC 공통 규칙 '역할 전환 시 이전 역할 응답 폐기' · SCR-06 | 답 목록 API가 없어서 B → C → B로 돌아오면 앞서 받은 '모름' 답이 사라짐. FL-01 영상 순서(SCR-06 → SCR-04 → SCR-06)에서 대비 장면이 약해짐 | '폐기'는 전송 중인 요청만 뜻한다고 적고, 화면은 역할별 대화를 메모리에 유지 |
| M9 | DEC-020 `RAG_EVIDENCE_THRESHOLD` 미결정 · TASK-S07 | 기준값이 없으면 시연 질문이 ok인지 unknown인지 정해지지 않음. WBS에 정하는 사람·시각이 없음 | S07 완료 조건에 '기준값 확정, 수량 질문 → ok, 유지보수 계약 질문 → unknown 실제 확인' 추가 |
| M10 | WBS · FL-01-E1 · SPEC-02 | 시연 때 올릴 PJ-018 파일 목록(지원 파일, 거절될 jpg 하나, 가리기를 보여 줄 개인정보 포함 파일)을 고정하는 작업이 없음. WIP 메모에 '1,062건 전체 색인과 섞지 않음' 경고만 있음 | S03 또는 코디네이터 작업에 '시연 자료 세트(경로·개수) 고정' 추가 |
| M11 | SPEC-14 '실제 Agent 도구 호출 수' · `trace.autorag.toolCalls` | 게이트 결과는 `searched: 1`인데 `toolQueries`는 0건. 화면에 `toolCalls: 0`이 찍히면 Agent를 안 쓴 것처럼 보일 수 있음(관찰, 원인은 확인하지 않음) | S02 완료 조건에 'toolCalls 값의 출처를 Agent 내부 카운터로 확인하고, 실제 검색에서 0이 아닌 값' 추가 |
| M12 | RAG_AGENT_TIMEOUT_MS 45000 · AI_MAX_RETRIES 1 | Agent 한 번이 27~32초라 45초 안에 재시도가 들어갈 여유가 거의 없음. 사용량 프록시가 느려지면 시연 중 failed 가능 | '남은 시간이 직전 소요 시간보다 길 때만 재시도'를 SPEC-14에 적고, M1에서 실측값으로 상한을 다시 봄 |
| M13 | API-16 OpenAPI 409 · API-22 409 · API-23 409 | 이 작업들에 409 응답이 있는데 어떤 상태 충돌인지 SPEC·api.md에 없음 | 쓰지 않으면 `x-corthex.omit`으로 옮기고, 쓰면 경우를 한 줄로 적음 |
| M14 | API-12 OpenAPI 예시 | add08ec에서 '같은 reviewId 재전송 → 200 기존 Version'이 api.md·ERD에 들어갔지만 OpenAPI API-12의 200 예시는 `normal` 하나뿐이라 화면 mock이 재전송 경우를 재현하지 못함 | API-12 200에 `resent` 예시(v1, indexStatus ready) 추가 |

## 낮음

| 순위 | 문서·ID | 무엇이 틀렸나 | 가장 작은 수정 |
| --- | --- | --- | --- |
| L1 | policies.md POL-CASE-01·02 · domain.md CTX-007 | 정책 표는 POL-CASE-01·02의 SPEC에 SPEC-08을 적었는데 SPEC-08 행은 둘을 인용하지 않음. 도메인 CTX-007이 '뺌'으로 정리된 POL-EVAL-01을 인용함 | SPEC-08 From에 POL-CASE-01·02 추가, CTX-007의 POL-EVAL-01 인용은 '뺌' 표시 |
| L2 | OpenAPI API-16 example | `normal` 예시가 발주 번호 답임. SPEC-10 인수 조건은 수량 6. `out_of_scope` 예시는 `qwen.called: true`인데 `ms: 0` | normal 예시를 수량 6 답으로, out_of_scope의 qwen.ms를 0이 아닌 예시 값으로 |
| L3 | API Case `searchableVersion` · TBL-01 | 열이 없고 rag_indexes에서 계산하는 값인데 ERD에 계산 방법이 없음 | ERD 규칙 표에 'searchableVersion = scope=approved, status=ready 중 가장 큰 version' 한 줄 |
| L4 | SCR-06 loading '약 20초 경험값' · OpenAPI `ms: 20000` | 예시 숫자가 화면 문구에 들어가면 측정값처럼 보일 수 있음(WBS는 측정값으로 쓰지 않는다고 적음) | 화면 문구는 숫자 없이 '검색 중'으로 |
| L5 | WBS 시간표 | S01 6분, S04 5분처럼 짧고, M3(16:25)가 S07(16:17~16:27) 끝나기 전에 있음. 계획값이라고 적혀 있어 결함은 아님 | M3 확인 대상을 S06까지로, S07은 M4에서 확인 |

## WBS 공백 요약

- 시연 준비: 시연 자료 세트(M10), 시연 '모름' 질문과 근거 기준값(B4·M9)에 담당과 시각이 없음.
- 측정: 처리 시간(H1), 답 trace 저장(H6), toolCalls 출처(M11)가 완료 조건에 없음. 영상과 README가 이 값을 씀.
- 계약 변경 경로: WBS는 '08 먼저, 이후 07·화면·테스트'라고 적어 ORDER.md 규칙과 맞음(옛 WBS의 '06 먼저'는 사라짐).

## 블로커 반영 확인(main `add08ec`, 15:01 KST)

| 블로커 | 결과 | 근거 |
| --- | --- | --- |
| B1 API-15 | 반영됨 | api.md API-15 = `Version[]` + `packageError?`·`indexError?`·`indexBuildMs?`. OpenAPI API-15 응답 속성에 indexStatus·indexError·indexBuildMs·packageError 있음 |
| B2 OpenAPI 스키마 | 반영됨 | Answer에 `reason`·`trace.fallback`, status enum 4종. 422 본문에 `items`(required). Inquiry에 answer·answeredAt·version. File에 error·status enum. `jsonschema`로 모든 example 다시 검증해 어긋남 0건 |
| B3 API-12 멱등 | 반영됨 | api.md API-12, ERD 규칙 표, SPEC-16 #2에 '같은 reviewId 재전송 → 200 기존 Version, 다른·오래된 reviewId → 409'. OpenAPI 예시는 M14 |
| B4 시연 '모름' 질문 | 반영됨 | 고정 양식 아래 문단, SPEC-05, SPEC-16 #1·#5, ERD 예시 행이 '유지보수 계약 체결 여부'(extra_maintenance_contract)로 맞춰짐. 새 위험은 H7 |
| B5 API-05 | 반영됨(비동기) | api.md API-05 = 즉시 `{status:"processing", files}`, SPEC 공통 규칙에 API-04 폴링 → API-08, File.status·Draft.bot_status 실패 처리. 새 문제는 H3 |
| B6 (a) fallback | 반영됨 | SPEC-16: QA·녹화 때 fallback OFF, `trace.autorag.called=false` 장면 재촬영 |
| B6 (b) Agent 내부 LLM | 반영됨 | SPEC 공통 규칙: 'AutoRAG Agent 내부 LLM도 qwen3.7-plus, 같은 사용량 프록시 경유' |
| B6 (c) 희소 모델 | 열림 | 문서에 언급 없음. 코디네이터가 제출 기준과 맞춰 확인해야 함 |

## 확인하지 않은 것

- Miro 보드: 읽지 않고 `miro-seed.md`로 대신함.
- 도메인 스텝 4~9: 검토 시각 기준으로 아직 들어오는 중이라 확정본을 보지 못함.
- 코드, 실제 서버 호출, 브라우저 화면: 이 검토는 문서만 봄.
- 'Qwen 모델만' 규칙이 희소 모델에도 적용되는지(B6 c): 제출 기준 원문 PDF를 보지 않음.
