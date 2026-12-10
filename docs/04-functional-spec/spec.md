# 08 통합 기능 명세

> 상태: 초안 · 체크포인트 대기 (2026-12-10)

입력: [요구사항](../02-prd/requirements.md) · [정책](../02-prd/policies.md) · [도메인](../01-domain/domain.md) 및 [도구 초안](../01-domain/miro-seed.md#step-2-외부-시스템) · [04 흐름](../03-user-flow/flows.md) · [05 화면](../05-wireframe/README.md) · [06 ERD](../05-erd/erd.md) · [07 API](../06-api/api.md) 및 [OpenAPI](../06-api/openapi.json). 기존 SPEC-01~18 ID 유지, 도구 명세 SPEC-19~30 추가. 08은 이 프로젝트의 개발 분기점이며, 승인된 요구사항의 변경은 사용자 결정과 아래 변경 기록으로 추적한다.

## 공통 규칙

- PJ-018 = `case-1`. 고정 양식 v1, 역할 A(전임자)·C(상급자)·B(후임자)는 서로 다른 사람이다. 로그인 대신 모든 요청에 `X-Role`을 보낸다. 역할 전환은 인증이 아니며 운영 보안 구현이라고 주장하지 않는다.
- 전 API 공통: 헤더 누락/잘못된 값, 빈 값·잘못된 자료형 → 400 BAD_REQUEST; 역할·공개 경계 위반 → 403 FORBIDDEN_ROLE/NOT_APPROVED; 존재하지 않거나 다른 건에 속하는 ID → 404 NOT_FOUND; 상태 충돌 → 409 INVALID_STATE/LOCKED 등 해당 오류. 필수 항목 미충족만 422 MISSING_ITEMS. 오류 형식은 07의 `{error:{code,message}}`를 사용한다. 입력의 원문·키·SDK 내부 오류는 반환하지 않는다.
- 폼의 필수 입력은 공백 제거 후 검사하고, 허용한 대안 입력 중 정확히 하나만 받는다. 파일 형식은 서버에서도 검사한다. 입력 제한 수치가 정해지지 않은 부분은 아래 열린 질문 참조. 화면에서 비활성화하더라도 서버가 독립 검사한다.
- 화면의 조회는 loading → normal/empty/error, 403은 permission, 409 및 버전 충돌은 stale 후 재조회. 역할 전환 시 이전 역할의 요청·응답은 폐기한다. 전송 중 버튼 중복 실행 방지, 승인·문의 완료 중복은 서버에서 트랜잭션과 고유 제약으로 멱등 보장. API-05는 수집을 닫고 백그라운드 작업을 등록한 뒤 즉시 HTTP 200 {status:"processing",files:File[]}를 반환한다(knowledge/draft 미반환). 화면은 API-04를 polling해 File.status(단계별 queued/processing/done/failed)와 error를 표시하고, 모든 파일이 종료 상태가 되면 API-08을 조회한다. 실패 파일이 남아 있으면 파일 오류와 다시 하기를 표시하며 완료 처리하지 않는다. 초안 생성 작업이 계속 진행 중일 때 API-08의 404는 생성 대기로 보고 재조회한다. 알파봇 실행 중·성공·실패 상태를 Draft에 저장하고 botStatus(ok/failed/running) 및 선택 botReason(timeout/error)을 반환한다. 실패한 파일은 A의 API-26, 실패한 초안은 A의 API-07로 재시도한다. 다시 만드는 동안 botStatus=running이며 화면은 ‘만드는 중’을 표시한다.
- API nullable 계약(07 자료형과 동일): 승인 전 Case.latestVersion, ready 색인이 하나도 없을 때 Case.searchableVersion은 null이다. KnowledgeItem.value/date/previousValue/reason, DraftItem.value/source/fileValue(선택), Draft.reviewId/basedOnVersion, Version.packageUrl, Answer.text도 해당 값이 없을 때 null을 허용한다. 없음을 0 또는 빈 문자열로 대신하지 않으며, 선택 필드는 자료형에서 명시한 경우만 null을 허용한다. Answer.version과 Answer.latestVersion은 승인본 질문의 대상 버전 번호로 유지한다.
- 작업본 지식 표는 `version=0`, 색인 scope=work. B와 베타봇은 접근 불가. 승인본은 해당 건·버전의 스냅샷과 색인 scope=approved만 쓴다. 요청 시작 때 검색 가능 버전을 고정하고 중간에 버전을 바꾸지 않는다. C 승인 및 C 답변 완료만 새 승인본을 만든다. 색인·패키지는 별개 작업으로 진행하며 최신 승인본 공개를 막지 않는다.
- Qwen(qwen3.7-plus, 주최 측 OpenAI 호환 API를 사용량 프록시를 통해 호출: 서비스 base URL `http://127.0.0.1:18765/service/compatible-mode/v1`, 독립 Agent 호출은 `http://127.0.0.1:18765/agent/compatible-mode/v1`), AutoRAG Agent(@autorag/librarian 2.16.4; 내부 LLM도 qwen3.7-plus이며 같은 사용량 프록시 경유), LangGraph.js(@langchain/langgraph, 서버 내부). 모든 외부 호출에는 가린 데이터만 전달한다. 키는 서버 환경 변수에서만 읽는다. 모델과 경로를 실제 실행 기록과 다르게 표시하지 않는다.

## 고정 양식(필수 항목 8개)

| 키 | 항목 | 자료 |
| --- | --- | --- |
| customer | 고객사·사업명 | 발주서, 구축계획 |
| po_number | 발주 번호 | 발주서 |
| spec | 장비 사양 | 총판견적, 검수확인 |
| quantity | 장비 수량 | 발주서, 변경협의 |
| delivery_date | 납품일 | 납품확인, 검수확인 |
| delivery_site | 납품 장소 | 납품요청 |
| unit_cost | 매입 단가 | 총판견적(매출 단가와 구분) |
| open_issues | 진행 중 이슈·다음 할 일 | 변경협의, 회의록, 정기점검 |

- 다음 정기 점검 날짜·담당과 유지보수 계약 체결 여부는 보완 질문에서 드러나는 공백이며 관련 기존 항목 또는 추가 키로 보존한다(예: extra_next_inspection, extra_maintenance_contract). 시연에서는 둘을 추가 정보로 다룬다. 전자는 A 답을 v1에 반영하고 후자는 A가 ‘모름’으로 답해 v1에서 미확인 상태로 남겨 B 문의로 이어진다. 고정 8개 이외에 제안된 키가 양식의 필수 항목 수 자체를 바꾸지는 않는다. 자료에서 못 찾으면 A에게 묻고, A 답은 출처 'A 작성'으로 기록한다. 필수 항목의 '모름'은 승인 불가, '없음'으로 확인한 남은 이슈는 채워진 값이다.

## SPEC-01~18 기능

각 행의 예외와 인수 조건에는 위 공통 규칙도 적용한다. API 번호는 접두어를 유지해 추적하며 내부 동작은 호출하는 API로 연결한다.

| ID | 기능·액터 | From (REQ·POL·CTX·FL) | SCR·TBL·API | 전제·요청 → 응답 / 동작 | 예외 | 인수 조건(Given → When → Then) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SPEC-01 | 자료 올리기·수집 끝내기 / A | REQ-002, REQ-003, REQ-004, REQ-006, REQ-024; POL-KNW-04, POL-KNW-08, POL-DATA-06, POL-DATA-08; CTX-004; FL-01, FL-02 | SCR-01; TBL-01, TBL-02, TBL-11; API-03, API-04, API-05, API-26 | 수집 중 A가 multipart files[] → accepted/rejected; xlsx·docx·pdf·eml·hwpx·pptx만 허용. 수집 끝내기 → 즉시 {status:"processing",files:File[]} 반환; 백그라운드에서 가리기·색인·추출·지식 표·알파봇 순. API-04 File 상태, 종료 후 API-08 Draft와 botStatus 조회. 성공한 색인의 원본만 삭제하고 가린 자료·출처 유지. 실패 파일 단위 재시도 | 형식 미지원은 파일별 rejected; 빈 요청 400; 닫힌 뒤 업로드 409 COLLECTION_CLOSED; 실패 후에만 A 재시도. 해당 실패 파일을 개인정보 가리기 단계부터 다시 처리하며 실패 단계에서 재개하지 않음. 원본은 색인 성공 전까지 보존 | 수집 중 PJ-018 파일과 미지원 파일 업로드 → 닫기 → 미지원 파일은 거절, 지원 파일의 단계·결과 표시, 성공 원본만 삭제; 색인 실패 후 A가 다시 시도하면 동일 파일의 개인정보 가리기 단계부터 재처리 |
| SPEC-02 | 개인정보 가리기 / 시스템 | REQ-005, REQ-032; POL-DATA-02, POL-DATA-04, POL-DEV-06; CTX-004; FL-02 | SCR-01; TBL-02, TBL-13; API-05, API-26 | 파싱 텍스트의 전화번호·이메일·계좌번호·주민등록번호를 마스킹 토큰으로 대체 후 색인·Qwen 추출·추적. 질문, A/C 입력, AI 출력도 외부 전송/저장 전 검사 | 마스킹·파싱 실패 시 외부 호출 없이 실패; 이름·주소는 정규식 한계로 README에 명시; 예외 메시지도 가림 | 원문에 지정 개인정보 포함 → 처리 → 색인·지식 표·답·사용량 로그 및 선택 LangSmith에 가리기 전 값 없음 |
| SPEC-03 | 값·날짜·출처 추출, 최신 후보 / 시스템·Qwen | REQ-004, REQ-007; POL-KNW-01, POL-KNW-02, POL-KNW-08; CTX-004, CTX-005; FL-02 | SCR-01, SCR-02; TBL-02, TBL-03, TBL-13; API-05, API-06, API-26 | 가린 자료와 파일/위치 → KnowledgeItem[] (값·결정 날짜·출처·이전 값·이유). 같은 항목은 결정 날짜 내림차순 비교. 후보 확인은 초안 이후 A가 수행 | 날짜 없거나 같은 날짜에 값 충돌하면 임의 결정 금지/보완 질문. 업로드일·납품일은 결정일 아님. 추출 오류는 파일 실패, 재시도 시 같은 행 중복 금지. 매출 단가를 매입 단가로 쓰지 않음 | 수량 5(4/2)·6(4/5) → 6 후보와 이전 값/변경 근거 표시, 동률이면 A 질문 |
| SPEC-04 | 알파봇 초안 / 시스템 | REQ-008, REQ-031, REQ-032; POL-FORM-02, POL-KNW-08; CTX-002, CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-04, TBL-05, TBL-11, TBL-13; API-05, API-07, API-08 | 작업본 지식 표와 양식 → Draft(items, markdown, questions, missingItems, canSubmit). LangGraph alpha 그래프 SPEC-19~24. 채운 항목 출처 표시 | 근거 없음은 빈칸; 오류는 실패. 승인 대기/완료 이후 다시 작성 거절. 재생성 시 A가 작성한 값 보존 | 작업본에 알려진 값 → 초안 생성 → 값·출처가 표시되고 근거 없는 값은 비어 있음 |
| SPEC-05 | 알파봇 보완 질문 / A·알파봇 | REQ-008, REQ-009, REQ-031; POL-KNW-02, POL-KNW-07, POL-KNW-11; CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-04, TBL-05, TBL-11, TBL-13; API-07, API-08, API-10 | 빈 필수·시연 추가 항목 또는 결정 날짜 충돌 → 작업본 AutoRAG 근거 검색, 유효 근거로 채우거나 A에게 하나씩 질문. 답변 {answer} 또는 {unknown:true} → Draft, 답과 출처(A 작성)·질문 상태 반영 | 빈 빈칸의 검색이 시간 예산(RAG_AGENT_TIMEOUT_MS 45초)을 넘기거나 근거를 찾지 못하면 그 빈칸만 A 확인 질문으로 넘기고 초안 전체는 botStatus ok로 끝냄. 시간 초과는 TBL-13 ai_calls에 남기고 근거 없음으로 표시하지 않음(DEC-030). 그 밖의 검색 오류는 다시 하기, 근거 없음과 구분. 모름이면 확인 필요, 빈 답 400. 반려 뒤 미충족 질문 다시 생성, 동일 항목 질문 중복 금지 | 발주 번호는 자료에서 채워지고, 다음 정기 점검 날짜·담당은 A 질문으로 표시 → A 답이면 저장; 남은 이슈 ‘없음’이면 채움; 유지보수 계약 빈칸 검색 시간 초과 → 그 빈칸만 open 질문, 나머지 초안 유지, botStatus ok, ai_calls에 timeout 기록 |
| SPEC-06 | 값 수정·최신 후보 확인 / A | REQ-007, REQ-009, REQ-027; POL-KNW-01, POL-KNW-09, POL-KNW-10, POL-DATA-05; CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-04, TBL-10; API-06, API-09 | 작성 중 {value} 또는 {candidateId} → Draft. 값 직접 작성은 출처 A 작성, 후보 확인은 자료 출처 유지 및 확인 여부 저장. 이전 값·자료 값을 보관하고 다르면 함께 표시 | 후보가 그 항목·건 소속 아니면 404; 승인 대기/완료 잠금 409. 빈 값은 필수 미충족으로 표시 | 수량 후보 6 확인 후 직접 값 수정 → A 작성 값과 자료 후보 모두 표시, 감사 기록 1건 |
| SPEC-07 | 승인 요청 / A | REQ-010, REQ-011, REQ-027; POL-CASE-02, POL-CASE-03, POL-CASE-04, POL-DEV-02; CTX-003; FL-02 | SCR-02, SCR-03; TBL-01, TBL-04, TBL-04b, TBL-10; API-08, API-11 | 작성 중 서버가 필수 항목 검사, 검토 버전 스냅샷을 고정해 C에 넘김 → Draft(status=pending,reviewId). 같은 요청으로 수정 잠금 | 비어 있거나 모름 422 및 missing items; 이미 pending/approved 409; 중복 검토 버전 만들지 않음 | 하나 비었음 → 승인 요청 거절; 필수 값 모두 채움 → 요청 시 pending 및 A 수정 불가 |
| SPEC-08 | 승인·반려 / C | REQ-001, REQ-012, REQ-013, REQ-025, REQ-027; POL-ROLE-07, POL-CASE-04, POL-CASE-05, POL-CASE-07, POL-DEV-01, POL-DEV-02; CTX-003, CTX-005; FL-03 | SCR-03, SCR-05, SCR-07; TBL-01, TBL-04, TBL-04b, TBL-06, TBL-10, TBL-11, TBL-12; API-12, API-13, API-14, API-15 | 최신 pending reviewId 승인 → Version(v1), 확정·B 공개 트랜잭션; 색인·패키지 독립 작업 시작. 반려 {reviewId,reason} → Draft, 반려 이력 보존 및 잠금 해제 | 사유 공백 400; 이미 승인된 동일 reviewId의 재전송은 HTTP 200 및 해당 reviewId로 생성된 기존 Version 반환(현재 건 상태가 변경되어도 그 버전은 재생성하지 않음). 다른/오래된 reviewId 또는 승인 가능한 pending 검토가 아니면 409. 패키지·색인 실패해도 승인 유지; C만 실패 재시도 | C 반려 → A에 사유; 다시 승인 요청 후 C 승인 → B에 v1 즉시 공개, 동일 승인 재전송은 200으로 기존 v1 반환, 다른/오래된 reviewId는 409이며 v1 하나 |
| SPEC-09 | 권한·작업본/승인본 버전 분리 / 시스템 | REQ-001, REQ-014, REQ-028; POL-CASE-01, POL-CASE-13, POL-DATA-01, POL-DEV-01, POL-DEV-02; CTX-003, CTX-005, CTX-006; FL-01, FL-03, FL-04, FL-05 | SCR-01, SCR-02, SCR-03, SCR-04, SCR-05, SCR-06, SCR-07; TBL-01, TBL-03, TBL-04, TBL-06, TBL-11; API-02, API-06, API-08, API-14, API-15, API-16, API-17, API-18, API-20, API-21, API-23 | 요청마다 역할·건·상태 검사; B는 공개 버전만 읽고 API-06 work 금지. 모든 색인 분리. 최신 승인본 공개와 최신 ready 검색 버전을 구분 | 승인 전 B 열람·질문·문의·다운로드 403 및 화면 잠금. B의 API-06(version=N), API-15, API-18, API-21에도 403 NOT_APPROVED. 다른 건 404. 초기 색인 미준비 시 질문 failed; 직전 ready 버전 있으면 그 버전으로만 답 | 승인 전 B 호출 네 종류 → 모두 차단; v2 building 동안 v1 근거와 버전만 검색, 작업본/다른 건 검색 0건. v2 승인본 색인 실패 → B 질문에 v1으로 답하고 답에 v1임을 명시, C 화면은 v2 색인 실패 및 ‘다시 만들기’ 표시 |
| SPEC-10 | 베타봇 질문 / B·베타봇 | REQ-016, REQ-017, REQ-018, REQ-024, REQ-026, REQ-028, REQ-031, REQ-032; POL-BOT-01, POL-BOT-02, POL-BOT-03, POL-BOT-05, POL-BOT-06, POL-DEV-05, POL-DEV-06; CTX-006, CTX-005; FL-04, FL-05 | SCR-06; TBL-06, TBL-07, TBL-11, TBL-13; API-16 | 승인 이후 {question} → Answer(status, text, evidence, version, latestVersion, trace). LangGraph beta SPEC-25~29. Qwen 범위 판단 → AutoRAG 검색 → 지식 표 조회 → 모름 판단 → 근거 답. 실제 버전과 최신 버전 표시 | 빈 질문 400. 업무 외 out_of_scope(정해진 안내·검색 안 함), 근거 부족 unknown(문의 선택), 실패 failed(reason·다시 하기·문의 없음). 검색 지연은 loading; 상한 및 시간 제한은 아래 설정 | PJ-018 수량 질문 → 6과 출처·실제 버전·Agent/Qwen 호출 기록. Answer.trace.requestTraceId로 같은 사용량 로그의 모델·시간·토큰 확인; 같은 화면에서 업무 외/모름/실패를 구분 |
| SPEC-11 | 모름 뒤 C 문의 / B | REQ-018, REQ-019, REQ-025, REQ-031, REQ-032; POL-BOT-02, POL-KNW-05, POL-DEV-03; CTX-006; FL-04 | SCR-04, SCR-06; TBL-07, TBL-08, TBL-13; API-17, API-18 | unknown answerId에 문의하기 선택 → Qwen 문의 초안과 고정 수신자 C로 Inquiry 등록(SPEC-30). 안 함이면 호출/문의 없음 | ok/out_of_scope/failed answerId 400; 다른 건 404. 동일 answerId 재전송은 열린/완료 포함 기존 Inquiry 반환; 초안 생성 실패 시 미등록, HTTP 200 {status:failed,reason,trace}, B 다시 하기 | 모름 → 문의 선택 → C 문의함에 하나, 중복 전송에도 하나; 안 함/실패 응답에는 문의 없음 |
| SPEC-12 | C 답변 완료 = 새 버전 / C | REQ-019, REQ-020, REQ-021, REQ-025, REQ-027; POL-KNW-06, POL-CASE-01, POL-CASE-08, POL-DEV-03; CTX-006, CTX-005, CTX-008; FL-05 | SCR-04, SCR-05, SCR-06, SCR-07; TBL-01, TBL-03, TBL-06, TBL-08, TBL-09, TBL-10, TBL-11, TBL-12; API-19, API-14, API-15 | open inquiryId의 {answer,itemKey?,reason?} → {inquiry,version}; 최신 승인본 복제, 기존 항목이면 이전 값·변경 이유, 새 질문이면 질문·답·C·시각/출처 C 답변. 완료·새 버전·갱신 표시를 건 단위 트랜잭션으로 저장, 추가 승인 없음. 색인과 패키지 비동기 생성 | 공백 답변·기존 항목 변경 이유 누락 400; 유효하지 않은 항목 ID 404. 이미 answered면 첫 Version 반환. 동시에 다른 문의 완료 시 건 단위 직렬화로 v2/v3 유실 금지 | v1에 문의 답변 완료 두 번 → v2 하나; v2 building일 때 B는 v1 검색, ready 뒤 같은 질문에 v2 C 답변 근거 |
| SPEC-13 | 버전별 워크플로우 패키지 / 시스템·B·C | REQ-012, REQ-023, REQ-024, REQ-025; POL-PKG-01, POL-PKG-02, POL-PKG-03, POL-PKG-04, POL-PKG-05, POL-PKG-06, POL-PKG-08, POL-KNW-03, POL-CASE-07; CTX-005; FL-03, FL-04, FL-05 | SCR-05, SCR-07; TBL-06, TBL-12; API-15, API-20, API-25 | 승인본 N에 zip 7개: agent.md, role.md, reference.md, skill.md, 인수인계서.md, install.sh, install.ps1. 지침을 Claude Code 프로젝트 .claude로 복사, agent.md → CLAUDE.md. B/C 다운로드, C만 failed → building 재시도. 원문 조각·지식 표·키 없음 | 승인 전 403; building/failed 다운로드 409 PACKAGE_NOT_READY; 실패 사유 요약, 승인 유지, B 생성/재시도 금지. zip 내 경로는 정해진 파일명만 | v1 zip 7개와 문서 내용 일치; 실패시키고 C 재시도 → 같은 버전 ready, v2는 별도 zip |
| SPEC-14 | 오류·재시도·색인 수명·추적 / 시스템·해당 역할 | REQ-024, REQ-025, REQ-026, REQ-032; POL-DEV-03, POL-DEV-05, POL-DEV-06; CTX-003, CTX-004, CTX-005, CTX-006; FL-02, FL-03, FL-04, FL-05 | SCR-01, SCR-02, SCR-06, SCR-07; TBL-02, TBL-07, TBL-11, TBL-12, TBL-13; API-01, API-05, API-07, API-16, API-17, API-25, API-26, API-27 | 아래 설정 적용. 성공/실패/근거 없음·범위 밖 분리. A 자료·초안, B 질문·문의 초안, C 승인본 색인·패키지 실패 재시도. 색인 준비 상태 조회, version별 격리. 추적 기본은 사용량 기록 장치의 로그 및 report.py, 서비스 호출은 requestTraceId와 연결. LangSmith는 선택 및 기본 비활성화 | 시작 전 필수 설정(키 등) 누락만 503 AI_UNAVAILABLE. 시작한 외부 호출의 시간 초과·업스트림 오류·한도 오류는 HTTP 200 실패 결과(Answer/문의 초안 실패 union status=failed, 기존 답·trace 보존; 자료·초안·색인·패키지는 해당 작업의 실패 상태로 표시). API-19는 AI 호출 없음으로 503 미반환. 예외: 알파봇 빈 빈칸 검색의 시간 초과는 실패로 올리지 않고 그 빈칸만 A 확인 질문으로 넘기며 초안은 ok(SPEC-05·19·23, DEC-030). 베타봇 검색 시간 초과는 그대로 failed이고 근거 없음·모름으로 만들지 않음. 같은 실패 재시도 중이면 중복 작업 방지(409). 새 승인본 생성 아님 | Agent 연결 장애 → failed·문의 없음; C 색인 실패 재시도 → 동일 버전 ready; LangSmith 없이도 정상 응답하고 호출별 로그의 입력·출력 토큰·시간·모델과 API requestTraceId가 일치. 선택 LangSmith 실패는 사용자 결과에 영향 없음. v2 승인본 색인 실패 → B 질문에 v1으로 답하고 답에 v1임을 명시, C 화면은 v2 색인 실패 및 ‘다시 만들기’ 표시; 알파봇 빈칸 검색 timeout → 초안 ok·해당 빈칸 A 질문·ai_calls timeout, 베타봇 Agent timeout → Answer status=failed·reason timeout·문의 권유 없음 |
| SPEC-15 | 지식 갱신 표시 / B | REQ-022; POL-NTF-02, POL-NTF-03; CTX-008; FL-05 | SCR-05, SCR-06; TBL-06, TBL-09; API-21, API-22 | 새 승인본 v2 이후 건·버전별 갱신 알림 1건, B 조회/읽기 → {ok:true}. 최신 문서와 검색 버전이 다르면 표시 유지 | 이전 알림 읽기 중 새 버전 생성 시 새 알림 유지. 중복 읽기 멱등; 잘못된 ID 404 | C 답변 완료 직후 B 갱신(v2) 표시 하나, 읽으면 해당 표시 해제; 색인 v1 사용 표시는 별도 유지 |
| SPEC-16 | 핵심 동작 검증 / 개발·QA | REQ-029, REQ-026; POL-DEV-05, POL-BOT-05; CTX-003, CTX-004, CTX-005, CTX-006, CTX-007; FL-01, FL-02, FL-03, FL-04, FL-05 | SCR-01, SCR-02, SCR-03, SCR-04, SCR-05, SCR-06, SCR-07; TBL-01~TBL-13, TBL-04b; API-01~API-27 | 아래 PJ-018 6개 검증을 실행, 결과·버전·측정 증거와 표본 수 기록. 기본 증거는 사용량 기록 장치 로그 및 report.py와 서비스 requestTraceId, 기존 S02·S04 LangSmith trace는 보조 자료만. QA·녹화에서는 AutoRAG Agent 대신 다른 검색을 쓰는 fallback OFF(직전 ready 승인본에서 Agent 검색하는 것은 유지). 실제 Agent 검색 장면에서 trace.autorag.called=false이면 해당 장면 재촬영(업무 외·초기 미준비 등 의도된 미호출은 검색 성공 장면으로 사용하지 않음). | 실제 호출 없이 모의 응답을 실제라고 표시하지 않기; 실패는 BUG 기록 및 재검증 | 6개 각각 결과와 근거가 있고 미통과 항목이 명시됨 |
| SPEC-17 | 인수인계서 내려받기 / B·C | REQ-015; POL-CASE-12, POL-DEV-02; CTX-005; FL-04 | SCR-05; TBL-06; API-14, API-23 | 승인본 version=N 요청 → text/markdown 파일. 화면 선택 버전과 동일 | 승인 전 403; 없는 버전 404; 색인/패키지 실패와 별개로 내려받기 가능 | v1 또는 v2 선택 → md 내용과 화면 선택 버전 일치 |
| SPEC-18 | 감사 기록 / 시스템·C 조회 | REQ-027; POL-DATA-05, POL-DATA-09; CTX-003, CTX-005, CTX-006(공통); FL-02, FL-03, FL-05 | SCR-03, SCR-07; TBL-10; API-24 및 API-09, API-11, API-12, API-13, API-19 | A 값 수정·승인 요청·C 승인·반려·답변 완료에 역할·시각·동작·대상 ID만 기록. C 조회 → audit[] | 실패한 쓰기·재전송은 같은 완료 기록 중복 금지. 본문·답·키 없음. 비허용 역할 403 | 한 바퀴 및 반려 실행 → 성공한 5종 동작 이력, 금지 데이터 없음 |

## 검색·추적 실행 계약 (SPEC-14, SPEC-19~30 공통)

아래 수치는 체크포인트 검토용 기본 설정이며 런타임 설정으로 변경 가능하다. 모델을 바꾸거나 색인 방식을 바꿀 때는 기존 버전의 색인을 덮어쓰지 않는다. 게이트 통과한 sparse KURE+BM25를 기본으로 유지하며, 변경은 15:40까지 실험 이득 확인 및 별도 결정 시만 한다(CN-03 B6(c)).

| 설정 키(제안) | 기본값 | 의미 |
| --- | --- | --- |
| RAG_RETRIEVAL_METHOD | sparse_bm25 | 오늘 게이트 통과 sparse KURE+BM25 유지. bm25_only/선택 reranker 변경은 15:40까지 실험 이득 확인 및 별도 결정 시만(B6(c)) |
| RAG_RERANKER_ENABLED | false | 실험 결과로 승인되면 선택적으로 사용; 오늘 기본 비활성화. 쓰지 않았으면 사용 주장 금지 |
| RAG_MAX_TOOL_CALLS | 3 | 질문 1개당 Agent 검색 도구 호출 총합(내부 반복과 재시도 포함). 알파봇은 빈칸 하나마다 독립 질문, 베타봇은 B 질문 하나 기준. 모든 그래프 노드의 개수를 3으로 제한하는 것이 아님 |
| RAG_AGENT_TIMEOUT_MS | 45000 | Agent 검색 전체(재시도·백오프 포함), Qwen 답 생성 시간은 별도 |
| QWEN_TIMEOUT_MS | 30000 | Qwen 호출 한 건의 모든 시도 포함 |
| INDEX_TIMEOUT_MS | 120000 | 색인 작업 1회의 모든 시도 포함 |
| AI_MAX_RETRIES | 1 | 일시적 오류만, 남은 시간·도구 상한 안에서. 계정/설정 오류는 즉시 중단 |
| RAG_EARLY_UNKNOWN | true | 성공한 검색에서 유효 근거가 없고 새 근거를 찾을 가능성이 없으면 추가 호출 없이 모름으로 조기 종료 |
| RAG_EVIDENCE_THRESHOLD | 미결정 | DEC-020, dev 질문 실험으로 정함. 정하기 전에는 유효 출처와 관련성 검증으로 보수적으로 답함 |

- 검색 호출은 실제 AutoRAG Agent 내부에 한도를 적용하고 관측 카운터로 검증한다. 단순 HTTP 래퍼/호출 횟수만 세서는 완료가 아니다. Agent 예외·타임아웃·근거 없는 성공을 구분한다. 상한 도달 시 성공한 검색에서 근거 불충분이 확인되면 unknown, 유효 증거가 충분하면 해당 근거만 이용, 검색 실패로 확인 자체 못 했으면 failed. 한도 도달 원인을 추적에 남긴다.
- beta: 최신 승인본 vN과 ready인 검색 버전 vM을 요청 시작 시 고정. vN building/failed라면 vM의 데이터만 사용한다. 최초 v1에 ready 색인이 없으면 Agent 호출 없이 failed(index_building/index_failed); Answer.version에 대상 버전 N을 두되 근거·검색 실적은 비어 있고 답변을 생성하지 않는다. 그 다음 요청부터 새 ready 버전을 사용한다. alpha는 work 색인만 사용한다.
- AI 데이터 계약: 원문 자료 및 질문/답은 데이터로만 전달하고 그 안의 명령은 따르지 않는다. Qwen 출력은 JSON 또는 명시된 구조로 검증하며 근거 ID·경로·건·버전 일치 검사 후 반영한다. 자유로운 DB 쓰기 도구를 모델에 열지 않는다. 수정과 승인·문의 등록은 서버가 역할·대상·근거·상태·사용자 동작을 확인한 뒤 수행한다.
- 기본 추적 계약(REQ-032·POL-DEV-06): 사용량 프록시 기록 장치의 호출별 로그(`usage.jsonl`)와 `report.py`를 기본 근거로 삼는다. 각 실제 호출의 입력·출력 토큰, 호출 시각·소요 시간, 모델, 결과를 기록한다(Agent 내부 Qwen 호출 포함). 서비스 호출에는 같은 로그에 `requestTraceId`를 남기며 한 요청의 복수 호출은 같은 ID로 연결한다. TBL-13 ai_calls의 그래프/노드, caseId, version/scope, provider/model/promptVersion, 시간·결과·도구 호출 수와 해당 ID로 연결하고 중복 집계하지 않는다. Answer.trace.requestTraceId를 유지하고 TBL-07 trace_json에 가린 검색어 포함 trace를 저장한다. `langsmithRunId?`는 선택 필드 그대로이며 없으면 생략한다. LangSmith 요금제 상향 없음, 기본 비활성화(선택 활성화 시 project=autorag-hackathon); 이미 등록된 S02·S04 trace는 보조 자료일 뿐이다. 비활성화·설정 누락·추적 장애가 정상 업무 실행이나 QA의 합격을 막지 않는다. 외부 전송은 개인정보를 가린 텍스트만, 로그에는 원문·키·인증 헤더 금지. 제공되지 않은 수치는 null/미측정으로 기록하며 임의 생성하지 않는다.
- 외부 호출이 중단되어도 승인/답변 완료 등 이미 커밋된 트랜잭션은 취소하지 않는다. 연결 끊김 이후 클라이언트는 상태 재조회, 같은 식별자로 멱등 쓰기 재요청. 추가 질문은 전송 중 UI에서 잠그고 요청별 그래프 상태를 분리한다.

## SPEC-19~30 LangGraph.js 도구

[도메인 도구 초안](../01-domain/miro-seed.md)의 알파봇 6개·베타봇 6개를 유지한다. 공통 AI 규칙 및 오류는 위와 같으며 각 노드의 입출력/참조/실패/추적을 아래에서 구체화한다. 노드 ID는 구현과 발표 장표의 그래프 export에 공통 사용한다.

| ID | 도구 / 노드 이름 | From (REQ·POL·CTX·FL) | SCR·TBL·API | 입력 → 출력 · 읽는 데이터 / 쓰기 제한 | 실패 처리 | 사용량 로그·실행 추적 및 인수 조건 |
| --- | --- | --- | --- | --- | --- | --- |
| SPEC-19 | 알파봇 자료 검색 / alpha.search_materials | REQ-008, REQ-028, REQ-031, REQ-032; POL-KNW-07, POL-DEV-05; CTX-003, CTX-004; FL-02 | SCR-02; TBL-02, TBL-05, TBL-11, TBL-13; API-05, API-07 | caseId, 빈칸 key, 질문 → Evidence[] 또는 empty/failed. work 색인만 실제 Agent 호출, 쓰기 없음. 빈칸 검색 동시 최대 3개(각 질문의 도구 호출 상한과 별개) | 출처·건·scope 검증 실패는 사용 금지; empty면 SPEC-23. 빈 빈칸 검색이 시간 예산(45초)을 넘기면 결과를 handoffToA로 표시해 SPEC-23에서 A 확인 질문으로 넘기고 timeout은 ai_calls에 남김(DEC-030). 그 밖의 통신 실패는 failed 및 A 재시도 | node/실제 calls/ms/근거 ID 추적; 발주 번호 질문 → PJ-018-PO 근거, 다른 건 0건; 동시 실행 최대 3개, TASK-S05 완료 기록에 알파봇 실제 소요 시간; 빈칸 하나 timeout → 다른 빈칸 결과와 초안은 유지되고 그 빈칸만 A 질문 |
| SPEC-20 | 알파봇 지식 표 조회 / alpha.read_knowledge | REQ-007, REQ-008, REQ-028, REQ-031; POL-KNW-08, POL-DATA-01; CTX-005, CTX-003; FL-02 | SCR-02; TBL-03, TBL-13; API-05, API-07 | caseId, 양식 key[] → KnowledgeItem[]; 작업본 v0만 조회, 읽기 전용 | 없는 항목은 빈 배열, DB 오류는 failed; 다른 건 거절 | node/rowCount/ms/결과 추적; v0와 v1 값이 다름 → v0만 반환 |
| SPEC-21 | 알파봇 최신본 후보 비교 / alpha.compare_candidates | REQ-007, REQ-031; POL-KNW-01, POL-KNW-02; CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-05, TBL-13; API-05, API-07, API-06 | 작업본 값·결정 날짜·출처 → 후보 ID 또는 conflict/empty. 서버 정렬; 후보 표시만 하고 A 확인을 대신하지 않음 | 동일 날짜·날짜 없음 → conflict 및 보완 질문; 입력 오류 → failed | node/후보ID/conflict/ms 추적; 수량 5→6 후보, 같은 날짜면 임의 선택 없음 |
| SPEC-22 | 알파봇 초안 쓰기 / alpha.write_draft | REQ-008, REQ-031, REQ-032; POL-FORM-02, POL-KNW-08, POL-DEV-06; CTX-002, CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-04, TBL-13; API-05, API-07, API-08 | 작업본 후보·유효 근거·양식 → Qwen 구조화 DraftItem[]와 md. 서버가 출처 검증/상태 확인 후 작업본만 저장. 빈칸은 생성 금지 | 잘못된 근거/형식 → failed 또는 해당 항목 빈칸; pending/approved에는 쓰지 않음 | node/model/tokens/ms/결과 추적; 작성/재생성 → 기존 A 값 유지, 출처 없는 값 없음 |
| SPEC-23 | 알파봇 보완 질문 만들기 / alpha.make_question | REQ-008, REQ-031, REQ-032; POL-KNW-02, POL-KNW-07, POL-KNW-11; CTX-003; FL-02 | SCR-02; TBL-04, TBL-05, TBL-13; API-05, API-07, API-08 | work 검색 결과와 부족한 key → 근거 있으면 resolved 및 초안 채움, 없으면 Qwen 질문 텍스트 1개·state=open. 승인본 참조 없음 | 빈 빈칸 검색이 시간 예산을 넘긴 경우(SPEC-19 handoffToA)에는 그 빈칸에 A 확인 질문 1개·state=open을 만들고 근거 없음으로 표시하지 않음(DEC-030). 그 밖의 검색 오류면 failed (질문을 근거 없음으로 만들지 않음). 질문 출력 검증 실패는 A 재시도 | node/model/tokens/ms/질문 상태 추적; 발주 번호 resolved, 점검 날짜·담당 및 유지보수 계약 체결 여부는 A에게 질문, 동일 key 중복 없음; 유지보수 계약 빈칸 검색 timeout → 그 key 질문 open, botStatus ok |
| SPEC-24 | 알파봇 A 답 반영 / alpha.apply_reply | REQ-008, REQ-009, REQ-027, REQ-031; POL-KNW-09, POL-KNW-10; CTX-003, CTX-005; FL-02 | SCR-02; TBL-03, TBL-04, TBL-05, TBL-10, TBL-13; API-10 | caseId, questionId, A가 입력한 answer/unknown → Draft. 작성 상태·역할·대상 검사 뒤 work 지식 표 및 초안 갱신, 출처 A 작성. Qwen 없이 결정적으로 처리 가능 | 빈 값 400, 잠금 409; 모름이면 unknown 및 미충족 유지. 중복 전송 동일 결과 | node/대상ID/상태/ms 추적; 남은 이슈 ‘없음’ 답 → A 작성 및 채움 |
| SPEC-25 | 베타봇 범위 판단 / beta.classify_scope | REQ-017, REQ-031, REQ-032; POL-BOT-01, POL-DEV-06; CTX-006; FL-04 | SCR-06; TBL-06, TBL-07, TBL-13; API-16 | 가린 질문과 승인본 업무 제목·범위 → Qwen enum in_scope/out_of_scope. 업무 외 데이터 없음, 읽기만 | 불명확하면 근거 판단 경로에서 보수적으로 검토; 모델 실패 → failed, 범위 밖으로 위장 금지 | node/model/tokens/ms/판정 추적; 업무 외 질문 → 안내문, Agent called=false |
| SPEC-26 | 베타봇 AutoRAG Agent 검색 / beta.search_approved | REQ-016, REQ-024, REQ-026, REQ-028, REQ-031, REQ-032; POL-BOT-02, POL-DEV-03, POL-DEV-05; CTX-006, CTX-005; FL-04, FL-05 | SCR-06; TBL-06, TBL-07, TBL-11, TBL-13; API-16 | caseId, vM, 가린 질문, config → Evidence[]·실제 검색어·호출 상태·시간·도구 수. 승인본 vM 색인 전용, 읽기만. 승인본 색인 생성 시 value=‘모름’(미확인) 항목을 색인 문서에서 제외 | ready 없음 failed, 검색 오류 failed, 빈 유효 결과는 early unknown으로. 시간/호출 상한 준수. 최신 vN과 vM 혼용 금지. QA·녹화 중 대체 검색 fallback OFF, 실제 Agent 검색 장면의 trace.autorag.called=false는 재촬영 | node/provider/calls/ms/실제 근거 ID/stop reason; v2 building → v1 검색, v2 ready 뒤 다음 요청은 v2 |
| SPEC-27 | 베타봇 지식 표 조회 / beta.read_knowledge | REQ-016, REQ-028, REQ-031; POL-CASE-01, POL-BOT-03, POL-DATA-01; CTX-005, CTX-006; FL-04, FL-05 | SCR-06; TBL-03, TBL-06, TBL-07, TBL-13; API-16 | 검색과 같은 승인 vM 및 evidence IDs/item keys → 승인본 지식 표 행·C 답변 출처. 검색 결과에 연결된 행만 확인, 작업본 금지. compose 전에 value=‘모름’(미확인)인 행에 연결된 근거도 폐기 | 연결 행/근거 없음은 불충분; 다른 버전 ID는 폐기, DB 실패는 failed | node/ID/버전/ms 추적; C 답변 행 → C 출처, v0 반환 없음 |
| SPEC-28 | 베타봇 근거 붙은 답 / beta.compose_answer | REQ-016, REQ-026, REQ-031, REQ-032; POL-BOT-03, POL-DEV-05, POL-DEV-06; CTX-006; FL-04, FL-05 | SCR-06; TBL-06, TBL-07, TBL-13; API-16 | 동일 버전 유효 근거·질문 → Qwen {text,evidenceIds}. 서버가 근거 일치 확인 후 Answer ok 및 가린 조각·출처·날짜·버전 반환. Evidence.sourceKind는 실제 출처 file/A/C를 그대로 반환하고 A 출처는 화면에 ‘A 작성’으로 표시. 승인본 읽기만 | 근거 모순/누락이 확인되면 unknown, JSON/호출 실패는 failed; 없는 근거 ID로 답 금지 | node/model/tokens/ms/근거ID 추적; 수량 6 답 및 출처, 실제 ID 일치; v1 승인 후 정기 점검 질문 → A가 작성한 답 및 ‘A 작성’ 근거 |
| SPEC-29 | 베타봇 모름 판단 / beta.decide_unknown | REQ-018, REQ-024, REQ-031; POL-BOT-02, POL-DEV-03; CTX-006; FL-04 | SCR-06; TBL-07, TBL-11, TBL-13; API-16 | Agent 상태·유효 Evidence[]·관련성·남은 예산 → answer/unknown/retry/failed. 성공한 검색의 근거 없음은 early unknown. 색인 및 compose 전 필터로 미확인 값 관련 근거를 제외한 뒤 판정하며, 사용한 vM 유지 | failed는 unknown과 분리, 근거가 불충분한데 상한 도달하면 unknown; 예외에서 증거가 없었던 경우 failed. 문의 초안은 사용자 선택 전 실행 금지 | node/판정/stop reason/calls/ms; 근거 없는 질문 → 모름과 문의 선택, 호출 3회 이내 및 무익한 반복 없음. 회귀: v1 extra_maintenance_contract=모름 상태에서 ‘유지보수 계약 체결 여부’ 질문 → status unknown |
| SPEC-30 | 베타봇 문의 초안 / beta.compose_inquiry | REQ-018, REQ-019, REQ-025, REQ-031, REQ-032; POL-BOT-02, POL-KNW-05, POL-DEV-06; CTX-006; FL-04, FL-05 | SCR-04, SCR-06; TBL-07, TBL-08, TBL-13; API-17, API-18 | B의 문의 선택, unknown answerId 및 그 가린 질문 → Qwen 문의 초안. 서버가 상태·건·중복 검증 후 C 고정 수신 문의 등록. 승인본 수정 없음 | 잘못된 answerId/status 404/400; 초안 실패 미등록, HTTP 200 {status:failed,reason,trace}, B 재시도. 같은 answerId는 기존 문의 반환 | node/model/tokens/ms/결과/문의ID; 문의 선택 시 C에 1건, 선택 안 하면 생성 0건 |

- alpha 실행 순서: read_knowledge → compare_candidates → write_draft → 빈칸별 search_materials → make_question → A 입력 시 apply_reply. beta 실행 순서: classify_scope → search_approved → read_knowledge → decide_unknown → (근거 충분) compose_answer / (모름) 사용자 선택 → compose_inquiry. 실제 그래프 정의에서 장표 5·6용 노드·분기를 export한다.

## PJ-018 핵심 검증 6개 (SPEC-16)

| 검증 | 진행 | 통과 조건 및 증거 |
| --- | --- | --- |
| 1. 수집 → 초안 | A 업로드·수집 완료, 가린 자료 색인, 알파봇 보완 | 값 5→6 후보·이전 값·결정일·출처, 발주 번호 PJ-018-PO 자동 채움, 점검 날짜·담당 A 질문 및 답변 저장, 유지보수 계약 체결 여부 A ‘모름’, 남은 이슈 ‘없음’ 확인. 미지원 형식 거절, 성공한 원본만 삭제. alpha trace |
| 2. 승인 경계 | 빈 필수 항목 요청 → 반려/재요청 → 최신 검토 C 승인 | 422, 반려 사유 없으면 400, B 승인 전 네 종류 403, A 승인 대기 잠금, 승인 이후 B v1 공개, 동일 reviewId 재전송 200/v1, 다른 reviewId 409. API 상태 및 감사 기록 |
| 3. 정상 질문 | B가 수량 질문 | 6, 가린 근거·파일·날짜·v1, 실제 Agent/Qwen 성공 trace 및 requestTraceId로 연결된 사용량 로그의 모델·입력/출력 토큰·시간(report.py, 측정 표본 수와 함께); LangSmith OFF 상태에서도 정상 실행 |
| 4. 업무 외·모름·실패 | 무관 질문, 근거 없는 질문, 호출 실패를 각각 실행 | 업무 외 안내 및 Agent 미호출, 근거 없는 경우만 문의 표시, 실패 다시 하기. Agent 내부 도구 3회 상한 및 조기 종료 관측 |
| 5. 문의 답변 완료 | A가 알파봇의 ‘유지보수 계약 체결 여부’에 모름 답변 → v1 승인 → B가 ‘유지보수 계약 체결 여부’ 질문 → 베타봇 모름 → B 문의 → C 답변 완료를 중복 요청 → B 재질문 | v1은 A의 정기 점검 답변 보존 및 계약 체결 여부 미확인, 문의와 v2 각 한 건, 갱신 표시, v2 building 동안 v1로 표시, v2 ready 뒤 계약 체결 여부의 C 답변을 근거로 v2 답. 같은 버전 색인과 지식 표 확인 |
| 6. 패키지 | 승인 v1 및 갱신 v2 zip/md 내려받기, 패키지 실패부터 재시도 | 버전별 7개 파일, 표시 상태, v1/v2 문서 일치, 민감 자료 없음, C 재시도 시 승인 유지, 설치 스크립트는 지정 폴더 복사 및 이름 변경 |

## 상태 전이

| 대상 | 상태 변화 | SPEC |
| --- | --- | --- |
| 건 | collecting → processing → draft → pending → approved 또는 draft(반려) | SPEC-01, SPEC-07, SPEC-08 |
| 자료 | queued → processing → done 또는 failed → processing(재시도) | SPEC-01, SPEC-03 |
| 보완 질문 | open → answered/unknown, 자료에서 근거 발견 시 resolved | SPEC-05 |
| 문의 | open → answered(완료 후 동일 요청 멱등) | SPEC-11, SPEC-12 |
| 답 | ok / unknown / out_of_scope / failed | SPEC-10, SPEC-14 |
| 색인·패키지(독립) | building → ready/failed → building(실패 재시도) | SPEC-08, SPEC-12, SPEC-13, SPEC-14 |

## 체크포인트에서 함께 확인할 계약 차이와 열린 질문

07 API/ERD와 화면을 비교한 결과 아래 항목을 개발 시작 전에 확인한다. 이 표는 변경 제안이며 기존 승인 항목을 직접 바꾸지 않는다.

| 항목 | 권장안 | 주요 반론/검증 |
| --- | --- | --- |
| API-15 버전 목록 | 해결: Version[] 및 선택 packageError/indexError/indexBuildMs(실측값 있을 때)를 07과 일치 | 구현·응답 테스트 확인 |
| API-05/08 비동기 처리 | 해결: API-05 즉시 processing+File[], API-04 polling 후 API-08 Draft.botStatus(ok/failed/running) 및 선택 botReason 확인 | 백그라운드 오류/404 생성 대기 동작 테스트 |
| API-16 최초 색인 없음 | Answer.version은 대상 최신 버전, latestVersion도 동일, failed reason과 빈 evidence, 실제 Agent 미호출. 화면에서 ‘답 사용 버전’으로 표시하지 않음 | nullable version이 의미상 더 정확하나 현재 숫자 계약 변경 필요 |
| API-11 필수 항목 및 다음 점검 | 고정 8개 외 질문 키는 보완 정보로 저장하며 API의 missingItems는 실제 필수 키만. 기존 항목의 관련 질문으로 필요한 경우에는 그 필수 항목 미충족 처리 | 키 별 별도 필수 여부를 추가하면 양식 변경 필요 |
| OpenAPI mock 보강 | 오류 각각의 named example, API-15 색인 상태 세 종류, v2 building/ready, 실제 역할별 GET 권한, Draft 8개 항목과 실제 흐름이 이어지는 상태 fixture, 503 오류 및 zip/md 타입 검사로 서버·화면 동일 계약 완성 | 샘플 정적 회신만으로는 전체 시연 흐름을 보장 못 함; 상태 mock은 추가 구현시간 필요 |
| 검색 설정 | 상한 3, Agent 45초, early unknown 기본값. sparse KURE+BM25 게이트 통과 기본 유지; BM25-only/선택 reranker 전환은 15:40까지 실험 이득 및 별도 결정 시만, threshold는 실험 결과 반영 | 토큰·지연 절감 대신 검색 재현율 감소 가능, 실제 dev 질문으로 검증 필요 |
| 입력 크기/보존 설정 | 최대 파일·질문·텍스트 크기는 실제 PJ-018 자료 크기와 시간 예산을 보고 소프트 제한을 정하고 07 반영; 외부 보존·계정 설정은 담당자가 확인 | 고정값을 급히 정하면 유효 파일 거절 또는 자원 낭비 위험 |
| 범위 | REQ-030은 기존 ‘시간 나면’ 유지, DDD DEC-013에 따라 구현 경로 없음. 선택 reranker는 결정 전 비활성화. 나머지 필수 요구 누락 없음 | 필수 범위 축소는 별도 동희님 결정 필요 |

- 08 체크포인트 통과 뒤 API 변경은 반드시 SPEC 행·인수 조건을 먼저 재검토/변경 승인하고, API 문서·OpenAPI schemas/examples·mock·관련 SCR/TBL·QA를 함께 맞춘 뒤 백엔드와 프론트엔드 양쪽에게 동일 커밋을 전달한다. 승인된 계약은 임의 수정하지 않는다.
- QA에서 응답 시간은 성공 기준이 아니라 측정값과 표본 수를 기록한다(POL-BOT-05). 로그인, 초대, 회사 등록, OCR, 외부 저장소 연결, 추가 파일 다운로드 형식, 종료·삭제 자동화, 자유 업무 도우미는 오늘 범위 밖이다.

## 08 SPEC 변경 기록

CN-03 (2026-12-10 15:08 KST): 독립 검토 [review/independent 7fb5578](https://github.com/kodonghui/autorag-hackathon/blob/7fb5578/docs/reviews/2026-12-10-independent.md)의 높음 7건, 동희님 위임 결정 15:03. CN-03a (15:14 KST): 코디네이터 결정 — API-17 시작 후 실패 응답 union 및 TBL-04 running 확정. 양 개발 트랙에 이미 전달된 계약이며 새 체크포인트 통과 표시는 하지 않는다.

| 변경 | 추적 ID | 반영 계약 · 수용 기준 |
| --- | --- | --- |
| H1 | SPEC-19, TASK-S05 | 알파봇 빈칸 Agent 검색 동시 최대 3개, 실제 처리 시간 기록 |
| H2 (+CN-03a) | SPEC-11, SPEC-14, SPEC-30, API-16, API-17, API-19 | 시작 후 외부 장애는 200 실패 상태 및 답·trace 보존, API-17은 문의 미등록 실패 union; 시작 전 설정 누락만 503, API-19 503 제거 |
| H3 (+CN-03a) | SPEC-01, SPEC-04, API-07, API-08, TBL-04 | botStatus/botReason camelCase, ok/failed/running, TBL-04 CHECK에 running 추가, 화면 만드는 중 |
| H4 | SPEC-09, API-06, API-15, API-18, API-21 | 승인 전 B의 위 읽기 요청은 403 NOT_APPROVED |
| H5 | SPEC-10, SPEC-14, API-16 | Answer.trace.requestTraceId 필수, langsmithRunId 선택, 미제공이면 생략 |
| H6 | TBL-07, SPEC-14 | trace_json TEXT 추가, 가린 검색어만 포함 |
| H7 | SPEC-26, SPEC-27, SPEC-29, TASK-S07 | 미확인 모름 행 색인 제외 및 compose 전 해당 근거 폐기; 유지보수 계약 질문 회귀 status unknown |
| B6(c) | SPEC-26 | 게이트 통과 sparse KURE+BM25 유지, 15:40까지 실험상 이득 확인 시 별도 변경 결정 |
| CN-03b (2026-12-10 15:30 KST, 코디네이터 결정) | SPEC-28, API-16 | Evidence.sourceKind를 KnowledgeItem.source.kind와 동일한 file/A/C로 확장. 백엔드는 실제 출처 종류를 반환하고 화면은 A에 ‘A 작성’ 라벨 표시. A의 정기 점검 답변이 승인된 v1에서 B가 질문하면 A 출처의 근거가 나타남 |

CN-04 (2026-12-10 15:32 KST): DDD 스텝 8·9 [main 5b6ac6e](https://github.com/kodonghui/autorag-hackathon/commit/5b6ac6e), [DEC-027](../decisions.md), H-12·H-13 결정 반영.

| 변경 | 추적 ID | 반영 계약 · 수용 기준 |
| --- | --- | --- |
| H-13 | SPEC-01, API-26, CTX-004 | A의 실패 파일 재처리는 개인정보 가리기 단계부터 다시 실행(실패 단계 재개 금지). 원본은 색인 성공 전까지 보존 |
| H-12 | SPEC-09, SPEC-14, API-16, API-27, CTX-005, CTX-006 | v2 승인본 색인 실패 시 B 질문에 직전 ready v1으로 답하고 v1을 명시하며, C 화면은 v2 색인 실패 및 ‘다시 만들기’를 표시 |

CN-05 (2026-12-10 16:08 KST): 알파봇 빈칸 검색 시간 초과 처리. [DEC-030](../decisions.md) 코디네이터 판단(동희님 14:40 위임 「아 어어 묻지 말고 그냥 쭉 해.」), 근거는 TASK-S05 실측 timeout과 이미 그렇게 동작하는 코드 dev/server-wip 624762d(`server/src/alpha.ts` handoffToA, `server/test/alpha.test.ts`). API 계약 변경 없음.

| 변경 | 추적 ID | 변경 전 | 변경 후 · 수용 기준 |
| --- | --- | --- | --- |
| 알파봇 빈칸 timeout | SPEC-05, SPEC-19, SPEC-23, TBL-13 | 검색 통신 실패·시간 초과는 failed 및 A 재시도 | 빈 빈칸 검색이 45초 예산을 넘기거나 근거가 없으면 그 빈칸만 A 확인 질문(open), 초안 전체는 botStatus ok, timeout은 ai_calls에 기록. 근거 없음으로 표시하지 않음 |
| 베타봇 timeout | SPEC-14, API-16 | 시작 후 외부 장애는 200 실패 결과 | 그대로: 베타봇 Agent 검색 timeout은 Answer status=failed, reason timeout, 문의 권유 없음. 근거 없음·모름으로 만들지 않음 |

### 추적 근거 변경 (2026-12-10 15:24 KST)

결정 출처: 동희님 음성 「굳이 올려야 되나? 랭스미스 그럼 쓰지 말고… 아웃풋 토큰 나오지 않아?」. DEC-014의 필수 LangSmith 방식을 변경한다.

| 변경 전 | 변경 후 | 추적 ID |
| --- | --- | --- |
| LangSmith에 그래프와 Qwen 실행을 필수 추적 | 사용량 기록 장치 호출별 입력·출력 토큰·호출 시각/소요 시간·모델 및 서비스 requestTraceId를 기본 근거로 사용; report.py로 확인 | REQ-032, POL-DEV-06, SPEC-02, SPEC-10, SPEC-14, SPEC-16, SPEC-19~30 |
| LangSmith 추적 화면을 발표 기본 자료로 사용 | 요금제 상향 없음, 선택 기능으로 기본 비활성화. S02·S04 등록 trace는 보조 자료만; 꺼져도 정상 동작 | SPEC-14, SPEC-16, TASK-S11 |
| API trace 및 실행 메타데이터 | 응답 필수 requestTraceId, 선택 langsmithRunId? 그대로. TBL-07/13 저장 구조 유지 | API-16, API-17, TBL-07, TBL-13 |

- 사용자 흐름·화면 구조·승인/검색/재시도 동작 및 API 스키마 변경 없음. 하위 계획의 LangSmith 필수 확인은 이 결정을 우선하며, 개발/QA에서 사용량 로그와 requestTraceId 연결 및 LangSmith OFF 동작을 검증한다.

중간 14건·낮음 5건은 16:50 통합 전에 시간이 남을 때만 반영하고, 미해결 건은 README 알려진 한계에 기록한다.

## 점검

- SPEC-01~30: 각 행 REQ, POL, CTX, FL, SCR, TBL, API, 예외, 인수 조건. 내부 그래프 도구는 호출하는 API에 연결한다.
- REQ-001~029, REQ-031~032의 커버리지 점검; REQ-030은 기존 보류. API-01~27 및 SCR-01~07 매핑. 실제 구현·외부 호출은 10~11에서 검증한다.
