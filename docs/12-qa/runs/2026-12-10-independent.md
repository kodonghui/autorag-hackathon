# PJ-018 독립 QA · 2026-12-10

**검증 대상**: origin/dev/integration 최신 스냅샷 db64e3d2d3e8 (16:33 KST fetch, 17:03 기준 동일). qa/independent-1610. 구현에 참여하지 않은 QA 워커가 실행했다. 통합 시연 서버 18080과 그 relay는 건드리지 않았다.

**환경**: 최초 6a7d73b(16:11 스냅샷, 18090~18098) 검증 후 새 통합 커밋이 올라와 별도 fresh-volume 서버에서 다시 검증했다. 최종 집계에는 db64e3d만 반영한다. Linux Docker Compose, Node 24, Python Playwright 1.65.3/Headless Chromium 실제 입력 이벤트. 1920×1080·390×844, A·C·B 역할. Qwen 키는 지정 파일을 env로만 전달; 워커 전용 Unix relay → host 127.0.0.1:18765. LangSmith OFF. 키·원문 로그·보존용 DB·다운로드 실물은 커밋하지 않았다.

| 구분 | 통과 / 전체 | 실패 | 막힘/미실행 |
| --- | ---: | ---: | ---: |
| 시연 핵심 6개 | **5 / 6** | 1 | 0 |
| SPEC 수용 기준 (행 단위, 모든 조건 충족 필요) | **24 / 30** | 2 | 4 |
| FL 전이 (78 화살표 + 13 명시 실패 전이) | **91 / 91** | 0 | 0 |
| OpenAPI 실제 응답 상태 슬롯 | **149 / 160** | 0 | 11 |
| SCR 화면 상태 (7 × 6) | **42 / 42** | 0 | 0 |
| 전체 TC | **311 / 329** | 3 | 15 |

[TC-001~329 계획 및 각 판정](../test-plan.md) · [TC 연결표](tc-map.json) · [판정 원천](verdicts.json). FL 판정은 실제 클릭과 실제 API 분기의 상태·데이터 증거를 함께 세었다. 일부 실패/경쟁 전이는 독립 확정 상태를 준비한 실제 서버에서 발사했다. SPEC 전체 조건 충족 여부와 화면 전이 작동 여부는 서로 대체하지 않는다.

## 핵심 6개 결과

| TC | 검증 | 판정 | 실제 확인 및 남은 점 |
| --- | --- | --- | --- |
| TC-001 | 수집→초안 | pass | 지원 19개, 미지원 1개 거절; 19개 모두 extracted/done, 원본 0, masked 19. 수량 5→6, 후보 18개와 출처, 발주 PJ-018-PO 해결, 점검일·담당 A 답, 계약 모름, 이슈 없음. 실제 파일 파싱 실패→동일 ID uploaded부터 재처리, 실패 원본 1개 보존. 10ms 제어된 특정 빈칸 timeout도 다른 값을 보존하고 질문 open/botStatus ok. [실행](latest-live/events.json), [데이터](latest-data-checks.json), [파일 실패](independent-walk/latest-file-failure.json), [CN-05](latest-alpha-targeted-timeout.json) |
| TC-002 | 승인 경계 | pass | B 승인 전 7개 GET 실제 403; 422 빈 필수, A pending 잠금, C 공백 반려 400·사유/재요청, 오래된 review 409(실제 오래 열린 탭), 같은 review 200 멱등, v1 공개. [review](independent-walk/latest-review.json), [stale](independent-walk/latest-review-stale.json), [직접 응답](latest-api-responses.jsonl) |
| TC-003 | 정상 질문·추적 | **fail** | 실제 수량 6/v1, 근거 1개, Agent/Qwen 양쪽 실제 호출 및 정상 UI 확인. 그러나 사용량 프록시 exact requestTraceId 조인 0/21로 요구된 호출별 사용량 증명 불가. [BUG-001](../bugs/BUG-001.md), [답변](latest-live/04-answer.png), [trace 비교](latest-trace-summary.json) |
| TC-004 | 업무 외·모름·실패 | pass | out_of_scope Agent 미호출, 유지보수 계약 v1 unknown/근거 없음(검색 toolCalls=3), 안 함→문의 0, 실제 relay 장애 failed/retry, 10ms 제어 Agent timeout 200 failed/timeout·문의 금지, 복구 정상 답. [승인 후 직접](independent-walk/latest-approved.json), [실패/복구](independent-walk/latest-provider.json), [Agent timeout](independent-walk/latest-agent-timeout.json), [안 함](independent-walk/latest-retry.json) |
| TC-005 | 문의→새 버전 | pass | 실제 B unknown→문의 1, C 완료 v2 1개, 동일 답변 재전송에도 v2 하나. ready v1 중 최신 v2, 실제 같은 질문의 C 근거 v2. A 작성 점검 답변 보존 및 v1 A 근거 별도 질문. B 갱신 표시 읽음 1개 해제. C 새 항목과 다중 탭 중복 완료도 검증. 문의 초안 실제 장애 200 failed/미등록. [실행](latest-live/events.json), [inquiry 변형](independent-walk/latest-inquiry2.json), [union 실패](latest-inquiry-failure-union.json) |
| TC-006 | 패키지·MD | pass | v1/v2 선택 MD와 ZIP 본문 바이트 일치, CRC, 7개 파일. v1 실제 출력 의존성 장애로 실패→C retry→ready(승인 유지), v2 색인/패키지 실패 준비 후 실제 retry와 B fallback/갱신. shell 설치 지정 디렉터리 복사 및 agent.md→CLAUDE.md, 기존 파일 보호 확인. PowerShell 실행은 별도 미실행. [다운로드](independent-walk/latest-approved.json), [실제 v1 패키지 실패](independent-walk/latest-package.json), [v2 재시도](independent-walk/latest-retry.json), [데이터](latest-data-checks.json) |

## 실제 API · 모든 선언 응답 슬롯

- OpenAPI 3.1의 27개 operation × 선언 응답 160개(각 default 포함). **149/160** 실제 발사·상태 코드·오류 코드·응답 schema 확인. 실제 200 성공경로 27/27이고, 서버 내부 default 500/INTERNAL_ERROR는 **26/27**(의존성 일시 실패를 준비한 별도 keyless QA DB, 각 그룹마다 복구). 올바른 요청의 응답을 보내며, 임의 공격 입력이나 생성 탐색을 사용하지 않았다.
- **Schemathesis 4.30.1 27/27 operation**: 작성한 개별 계약 사례를 실제 keyless 18101에 전송해 status_code, content_type, response_schema 검사. CLI examples phase는 schema에 request example이 거의 없어 12 GET 중 1개만 선택 사례가 있었다(4 사례 통과, 11 skip). 이 한계를 보완한 explicit 27 cases를 별도로 실행했다. [실행](latest-schemathesis-explicit.txt) · [개별 기록](latest-schemathesis-explicit.json) · [초기 CLI 결과](schemathesis-examples.txt).
- 오류 응답 전후 각 QA DB의 관련 14개 테이블 snapshot fingerprint를 비교한 105회: **105/105 불변**. 비동기/다른 선행 조건의 경우 실제 건 상태·별도 파일/버전/문의/알림 count로 확인했다. default 장애는 각각 의존성 복원 후 원상 확인.
- named error 예시 distinct code 일치 **128/148**. [예시별 일치 여부](latest-error-example-coverage.json). 상태 슬롯 집계와 별개다. 특히 실제 API-05#409 COLLECTION_CLOSED, API-07#409 LOCKED는 api.md/SPEC 규칙에 맞지만 OpenAPI named example의 INVALID_STATE와 달라 예시 정합성은 미완료(아래 BUG).
- API-16 200 상태: 실제 ok, unknown, out_of_scope, failed(error/timeout/index_building/index_failed), stale vM/vN, C v2, A source v1 검증. non-QA fallback 예시는 QA에서 OFF로서 실행하지 않았다. API-17 200 정상/failed union 실제 발사, 실패 시 문의 count 불변. API-09/10의 200 미충족, API-11#422도 실제 발사. [index unready](latest-index-unready-variants.json), [unfilled](latest-unfilled-variants.json), [InquiryFailure](latest-inquiry-failure-union.json).
- [응답별 실제 요청/결과](latest-api-responses.jsonl), [UI가 실제 보낸 응답](latest-api-ui-responses.jsonl), [default storage outage](latest-default-responses.jsonl), [개별 의존 장애](latest-default-followup.jsonl). 각 TC에 결과 파일 행 번호를 기록했다. 초기 선행 조건을 잘못 예상한 시도(예: draft 미생성 상태 409 기대→404)는 보존하되, 맞는 상태로 재실행한 증거가 판정을 결정한다. 일반 오류 코드를 실제 요청으로 확인하지 못한 named example을 모의 검사로 실서버 통과 처리하지 않았다.

### 실제 미실행 11개 (모두 blocked)

| API 응답 | 이유 |
| --- | --- |
| API-01#403 | health는 A/B/C 모두 허용, 헤더 오류는 400 |
| API-01#404 | 고정 health 경로에 대상 ID 없음(다른 경로 404 금지) |
| API-01#default | DB 장애 주입에도 health 200, 안전한 해당 작업의 내부 오류 조건 없음 |
| API-02#403 | Case 읽기는 A/B/C 모두 허용 |
| API-16#409 | 승인 전 403, 최초 미준비/시작 후 장애 200; 409 선행 상태 정의 없음 |
| API-17#409 | 중복 200, 잘못된 답 상태 400, 대상 없음 404 |
| API-19#409 | 완료 중복 200, 빈 답 400, 대상 없음 404 |
| API-22#409 | 읽음 중복 200, 대상 없음 404 |
| API-23#409 | MD는 ZIP/색인 독립; 403/404만 해당 업무 분기 |
| API-25#503 | 실제 실패 패키지 keyless retry 200. AI 설정이 불필요한 로컬 작업 |
| API-27#503 | 실제 실패 색인 keyless retry 200. AI 설정이 불필요한 로컬 작업 |

[BUG-002](../bugs/BUG-002.md)에서 계약 담당자의 도달 조건 확정 또는 승인된 계약 정정을 요청한다.

## 화면 직접 걷기

실제 브라우저 A→C→B→C→B 전체 7경로의 버튼 클릭·파일 선택·폼 입력·제출·역할 전환·다운로드를 실행했다. Pinned 실제 브라우저 실행 전체 완료, pageErrors=[] (412.272초). 별도의 독립 직접 조작에서는 미승인/대기/완료/반려·오래 열린 탭, 새/기존 문의 항목, 200 failed·timeout과 재질문, 실제 파일 및 패키지 오류·재시도, 역할별 잠금, 390px, 스크롤·후보 펼침·Esc·Tab·Back을 확인했다. 요청 실패 화면은 실제 로컬 서버의 브라우저 transport offline 후 재연결로 검사했고, 로딩은 실제 API 응답의 제어 latency 및 실제 비동기 job으로 관찰했다(응답 stub 아님). 화면 상태는 [TC](../test-plan.md) 기준 42/42. 실제 데이터를 준비한 오류 상태와 정상 실제 흐름은 별도 프로젝트에서 실행했다.

- 실제 브라우저 실행: [활동 이벤트](latest-live/events.json), [캡처 시점](latest-live/marks.json). 역할 검사/서버 데이터 검사를 그 증거에 연결한다.
- [interaction-check plan](../interaction-plan.json) · [실행 결과](latest-interaction-keyless.txt): 7경로 × 1920/390, error 0, warn 0. 이 도구의 측정과 실제 클릭의 판정은 별개. 초기 6a7d의 숨겨진 file input 자체를 visible 기대했던 잘못된 검사 selector는 실제 보이는 label로 정정 후 0 errors 확인.
- [후보 패널과 A 입력](independent-walk/latest-draft-edit.json), [Back·Tab·스크롤](independent-walk/latest-hand-extra.json), [로딩](independent-walk/latest-loading.json), [네트워크 오류/회복](independent-walk/latest-network.json).
- 현 구현에 별도 확대/패닝이 필요한 그림·iframe·외부 링크가 없어 그 제스처는 해당 없음. Chromium headless 실제 pointer/keyboard이며 사람의 화면 사용이나 화면 위 실제 터치/트랙패드, Safari/Firefox, 화면 낭독기는 안 했다. 독립 QA 한 명의 작업으로 별도 신규 독자 세션은 사용자 지시에 따라 시작하지 않았다. 자동 도구 결과를 인간이 직접 사용했다고 주장하지 않는다.
- 실제 정상 브라우저의 실패가 아닌 테스트 도구 문제: 최초 Playwright 라이브러리 의존 누락은 QA 임시 경로에 라이브러리를 설치해 해결했다. 2차 탭의 문의 완료 초기 시도는 입력 선택이 빠져 응답 타임아웃이었고, 올바른 새 항목 선택으로 실제 탭 재실행 200 및 version count=2 확인. alpha running 문구 matcher와 retry 버튼 selector의 거짓 음성은 원래 판정 및 실제 캡처에 근거한 정정 기록을 함께 남겼다.

### 실제 메트릭 (표본 수 1씩, 성능 임계값 판정 아님)

| 측정 | 실측 | 증거 |
| --- | --- | --- |
| 업로드→수집 처리 등록 | 5.877초(시작 기준) | latest-live/events.json |
| 파일 19개 완료 | 151.495초(시작 기준) | file_progress/all_files_done |
| alpha 전체 초안 완료 | 257.535초(시작 기준) | alpha_result |
| alpha 검색 batch | 88.587초, 대상 4, 설정 병렬 상한3, 겹침 추정3 | latest-alpha-search-node.json / latest-trace-summary.json |
| 수량 v1 질문 | 21.731초, Agent 17.751초, Qwen 3.794초 | quantity_answer |
| 유지보수 v1 모름 | 26.707초, toolCalls 3 | maintenance_unknown |
| v2 building 중 v1 답 | 33.551초 | v2_building_v1_answer |
| v2 C 근거 답 | 22.399초 | v2_answer |

DEC-030(CN-05): 최초 스냅샷에서 alpha timeout 후 open 질문·botStatus ok를 관찰했고, 최신 승인 계약에서 이 동작이 허용됨을 확인했다. 최신 일반 실행의 timeout은 open_issues 한 건; 유지보수 계약만 미확인인 별도 최신 fixture의 10ms 제어 테스트에서 그 key open, 다른 filled 유지, timeout 기록, botStatus ok를 재검증했다. [자연 실행 노드](latest-alpha-search-node.json) · [특정 빈칸 제어 테스트](latest-alpha-targeted-timeout.json). Agent timeout 10ms의 결과는 실패 semantics 증거일 뿐 기본 45초 성능 측정이 아니다.

## 일부 SPEC 수용 기준이 아직 완전 통과하지 않은 이유

| SPEC | 판정 | 이유 |
| --- | --- | --- |
| SPEC-02 | blocked | 실제 masked 19, email 11/phone 10/account 2 masking marker 및 검사 패턴 0. 주민번호 포함 실서버 자료 표본과 외부 요청/모든 로그 원문 대조가 없으므로 전체 개인정보 조건은 미검증. 4종 마스킹 단위 시험은 별도 통과. |
| SPEC-03 | blocked | 5→6/date/previous/source 실제 확인. 같은 날짜·미정 날짜 충돌의 실서버 준비/재현은 미실행. |
| SPEC-10 | fail | Qwen/Agent 답 자체 정상이나 요청별 사용량 proxy join 없음, BUG-001. |
| SPEC-14 | fail | 외부 오류/timeout/retry/index lifecycle 정상, 같은 trace 사용량 증거 미확인, BUG-001. |
| SPEC-20 | blocked | 승인 scope 분리 API/데이터 확인. v0와 v1 값이 의도적으로 다른 fixture에서 alpha.read_knowledge 단독 경로 미실행. |
| SPEC-21 | blocked | 후보 확인 실제 통과, 동률·결정 날짜 미정인 충돌은 단위 시험만 통과. |

다른 미실행 variant: PowerShell install.ps1 실기기 설치(환경에 pwsh 없음; shell 설치 실행 및 보호 동작 통과), QA 금지 non-QA fallback, 실제 사용자가 읽는 화면 신규 독자 세션, Firefox/Safari/touch. 선행 상태·계약을 실제로 재현하지 않은 항목은 통과로 올리지 않았다.

## Mock-only / 결정적 단위시험 (실서버·실제 AI와 별개)

| 검사 | 통과 / 전체 | 성격 |
| --- | ---: | --- |
| 서버 단위/격리 시험 | 18 / 18 | keyless, fake/fixed provider fixture; 개인정보 4종, 같은 날 충돌, 오류/role 등 별도 |
| 웹 client/contract 단위 | 8 / 8 | 27 operation의 204 named/binary example 확인, mock state protocol |
| 모의 브라우저 전체 경로 | 1 / 1 | 7 경로 A→C→B→C→B; 4 답 상태·fallback·ZIP/MD |
| 모의 브라우저 상태/reflow | 49 / 49 | named fixture/stub, 경쟁상태·reflow·keyboard |

[서버 시험](latest-mock-only/server-unit-summary.txt) · [웹 시험](latest-mock-only/web-unit-summary.txt) · [모의 전체](latest-mock-only/walk.txt) · [모의 상태](latest-mock-only/states.txt). 최초 컨테이너 단위 시험에서 OpenAPI 파일을 QA 컨테이너에 복사하지 않아 ENOENT였으며, 정확한 최신 계약 파일을 테스트 입력 위치에 복사하고 전부 재실행해 통과했다. 제품 코드나 계약은 수정하지 않았다.

## 릴리스 게이트 (권한 있는 결정 전)

**No-go 추천**: 실제 329 TC 중 311 통과, 실패 3, blocked 15(총 미통과 18 gate TC), waiver 0. BUG-001 S2/P1 및 BUG-002 S3/P2 open. 특히 정상 답 6/v1, v2/C 근거, UI 42/42는 동작하지만 필수 trace join과 선언 응답 전부를 증명하지 못했다. 사용량 기록 장치 trace 연결 및 OpenAPI의 실제 도달 조건을 담당자가 확인해야 한다. QA는 수정·merge·release·go 승인하지 않는다.

## 실행 재현·정리

- 18100: 실제 fresh-volume 전체 흐름. 18101: 키 없는 계약/일시 저장 의존 장애/빈·업로드 상태. 18102: 검토 확정 스냅샷 재현 및 실제 ZIP 출력 장애. 18103: 작업본 재생성·A 편집/제어 timeout. 18104: 실제 파싱 실패 후 키 없음. 18105: 승인본 v2 실패 상태/실제 fallback·재시도/Agent timeout. 18106/18108: 열린 문의 스냅샷, 새 항목·중복 완료. 18107: 오래 열린 검토 화면. 모든 서버는 별도 QA project/volume이며 snapshot은 이 QA 워커가 만든 이전 데이터만 복제했다.
- [직접 API](api-responses.py), [Schemathesis](schemathesis-explicit.py), [default 의존 장애](default-responses.py), [default 보완](default-followup.py), [독립 화면 입력](independent-walk.py), [stale/문의/네트워크](extra-state-walk.py), [실패](fault-union-alpha.py), [후보 편집](draft-edit-walk.py), [패키지](extra-collection-package.py), [계약 plan 생성](make-plan.py). 기본값은 전부 로컬 QA 경로, 테스트 자격 및 자료만 사용한다.
- 최초 기록은 [pinned-live](pinned-live/events.json), [baseline-data-checks](baseline-data-checks.json), [baseline API](api-responses.jsonl)로 남겼으며 최신 집계에서 제외했다. 제품의 변경은 승인된 DEC-030/CN-05와 beta 정규화 보완; 따라서 최신 revision에서 다시 전체 흐름과 계약을 검증했다.
- QA 전용 스택만 종료, 저장 볼륨은 재현용으로 남긴다. 통합 18080/다른 워커 프로젝트와 공유 proxy를 건드리지 않는다.

## 실제 캡처별 독립 워크 결과

| 실행 | 화면 상태 | 결과 | 캡처 |
| --- | --- | --- | --- |
| latest-agent-timeout / agent-timeout | SCR-06#error | pass | [캡처](independent-walk/latest-agent-timeout.png) |
| latest-alpha-fault / alpha-failed | SCR-02#error | pass | [캡처](independent-walk/latest-alpha-fault-alpha-failed.png) |
| latest-alpha-fault / alpha-recovered | SCR-02#normal | pass | [캡처](independent-walk/latest-alpha-fault-alpha-recovered.png) |
| latest-approved / a-refresh | SCR-01#stale | pass | [캡처](independent-walk/latest-approved-a-refresh.png) |
| latest-approved / a-approved-lock | SCR-02#permission | pass | [캡처](independent-walk/latest-approved-a-approved-lock.png) |
| latest-approved / c-approved | SCR-03#permission | pass | [캡처](independent-walk/latest-approved-c-approved.png) |
| latest-approved / c-versions | SCR-07#normal | pass | [캡처](independent-walk/latest-approved-c-versions.png) |
| latest-approved / c-completed | SCR-04#permission | pass | [캡처](independent-walk/latest-approved-c-completed.png) |
| latest-approved / b-no-admin-menu | SCR-07#permission | pass | [캡처](independent-walk/latest-approved-b-no-admin-menu.png) |
| latest-approved / b-download-v2 | SCR-05#normal | pass | [캡처](independent-walk/latest-approved-b-download-v2.png) |
| latest-approved / b-download-v1 | SCR-05#normal | pass | [캡처](independent-walk/latest-approved-b-download-v1.png) |
| latest-approved / b-chat-empty | SCR-06#empty | pass | [캡처](independent-walk/latest-approved-b-chat-empty.png) |
| latest-approved / b-update | SCR-06#stale | pass | [캡처](independent-walk/latest-approved-b-update.png) |
| latest-approved / b-update-read | SCR-05#stale | pass | [캡처](independent-walk/latest-approved-b-update-read.png) |
| latest-approved / b-out-of-scope | SCR-06#normal | pass | [캡처](independent-walk/latest-approved-b-out-of-scope.png) |
| latest-approved / b-live-provider-failure | SCR-06#error | pass | [캡처](independent-walk/latest-approved-b-live-provider-failure.png) |
| latest-collection / collection-lock | SCR-01#permission | pass | [캡처](independent-walk/latest-collection-lock.png) |
| latest-collection / collection-normal | SCR-01#normal | pass | [캡처](independent-walk/latest-collection-normal.png) |
| latest-draft-edit / a-direct-conflict | SCR-02#normal | pass | [캡처](independent-walk/latest-draft-edit-a-direct-conflict.png) |
| latest-draft-edit / candidate-expanded | SCR-02#normal | pass | [캡처](independent-walk/latest-draft-edit-candidate-expanded.png) |
| latest-empty / a-empty | SCR-01#empty | pass | [캡처](independent-walk/latest-empty-a-empty.png) |
| latest-empty / a-no-draft | SCR-02#empty | pass | [캡처](independent-walk/latest-empty-a-no-draft.png) |
| latest-empty / c-no-review | SCR-03#empty | pass | [캡처](independent-walk/latest-empty-c-no-review.png) |
| latest-empty / c-no-inquiry | SCR-04#empty | pass | [캡처](independent-walk/latest-empty-c-no-inquiry.png) |
| latest-empty / c-no-version | SCR-07#empty | pass | [캡처](independent-walk/latest-empty-c-no-version.png) |
| latest-empty / b-no-handover | SCR-05#empty | pass | [캡처](independent-walk/latest-empty-b-no-handover.png) |
| latest-empty / b-no-chat | SCR-06#permission | pass | [캡처](independent-walk/latest-empty-b-no-chat.png) |
| latest-empty / upload-format | SCR-01#error | pass | [캡처](independent-walk/latest-empty-upload-format.png) |
| latest-empty / collection-no-key | SCR-01#error | pass | [캡처](independent-walk/latest-empty-collection-no-key.png) |
| latest-file-failure / file-parse-failed | SCR-01#error | pass | [캡처](independent-walk/latest-file-failure-file-parse-failed.png) |
| latest-file-failure / file-retry | SCR-01#error | pass | [캡처](independent-walk/latest-file-failure-file-retry.png) |
| latest-inquiry / blank-answer | SCR-04#error | pass | [캡처](independent-walk/latest-inquiry-blank-answer.png) |
| latest-inquiry / new-row | SCR-04#normal | pass | [캡처](independent-walk/latest-inquiry-new-row.png) |
| latest-inquiry2 / blank-answer | SCR-04#error | pass | [캡처](independent-walk/latest-inquiry2-blank-answer.png) |
| latest-inquiry2 / new-row | SCR-04#normal | pass | [캡처](independent-walk/latest-inquiry2-new-row.png) |
| latest-inquiry2 / answered-stale | SCR-04#stale | pass | [캡처](independent-walk/latest-inquiry2-answered-stale.png) |
| latest-loading / SCR-03 | SCR-03#loading | pass | [캡처](independent-walk/latest-loading-SCR-03.png) |
| latest-loading / SCR-04 | SCR-04#loading | pass | [캡처](independent-walk/latest-loading-SCR-04.png) |
| latest-loading / SCR-05 | SCR-05#loading | pass | [캡처](independent-walk/latest-loading-SCR-05.png) |
| latest-loading / alpha | SCR-02#loading | pass | [캡처](independent-walk/latest-loading-alpha.png) |
| latest-network / SCR-01-network-error | SCR-01#error | pass | [캡처](independent-walk/latest-network-SCR-01-network-error.png) |
| latest-network / SCR-01-network-recover | SCR-01#normal | pass | [캡처](independent-walk/latest-network-SCR-01-network-recover.png) |
| latest-network / SCR-02-network-error | SCR-02#error | pass | [캡처](independent-walk/latest-network-SCR-02-network-error.png) |
| latest-network / SCR-02-network-recover | SCR-02#normal | pass | [캡처](independent-walk/latest-network-SCR-02-network-recover.png) |
| latest-network / SCR-03-network-error | SCR-03#error | pass | [캡처](independent-walk/latest-network-SCR-03-network-error.png) |
| latest-network / SCR-03-network-recover | SCR-03#normal | pass | [캡처](independent-walk/latest-network-SCR-03-network-recover.png) |
| latest-network / SCR-04-network-error | SCR-04#error | pass | [캡처](independent-walk/latest-network-SCR-04-network-error.png) |
| latest-network / SCR-04-network-recover | SCR-04#normal | pass | [캡처](independent-walk/latest-network-SCR-04-network-recover.png) |
| latest-network / SCR-07-network-error | SCR-07#error | pass | [캡처](independent-walk/latest-network-SCR-07-network-error.png) |
| latest-network / SCR-07-network-recover | SCR-07#normal | pass | [캡처](independent-walk/latest-network-SCR-07-network-recover.png) |
| latest-network / SCR-05-network-error | SCR-05#error | pass | [캡처](independent-walk/latest-network-SCR-05-network-error.png) |
| latest-network / SCR-05-network-recover | SCR-05#normal | pass | [캡처](independent-walk/latest-network-SCR-05-network-recover.png) |
| latest-network / SCR-06-network-error | SCR-06#error | pass | [캡처](independent-walk/latest-network-SCR-06-network-error.png) |
| latest-network / SCR-06-network-recover | SCR-06#normal | pass | [캡처](independent-walk/latest-network-SCR-06-network-recover.png) |
| latest-package / actual-build-failed | SCR-07#error | pass | [캡처](independent-walk/latest-package-actual-build-failed.png) |
| latest-package / actual-build-recovered | SCR-07#stale | pass | [캡처](independent-walk/latest-package-actual-build-recovered.png) |
| latest-provider / failed | SCR-06#error | pass | [캡처](independent-walk/latest-provider-failed.png) |
| latest-provider / loading | SCR-06#loading | pass | [캡처](independent-walk/latest-provider-loading.png) |
| latest-provider / retry-ok | SCR-06#normal | pass | [캡처](independent-walk/latest-provider-retry-ok.png) |
| latest-provider / narrow | SCR-06#normal | pass | [캡처](independent-walk/latest-provider-narrow.png) |
| latest-retry / c-v2-failed | SCR-07#error | pass | [캡처](independent-walk/latest-retry-c-v2-failed.png) |
| latest-retry / b-package-unready | SCR-05#permission | pass | [캡처](independent-walk/latest-retry-b-package-unready.png) |
| latest-retry / b-fallback-v1 | SCR-06#stale | pass | [캡처](independent-walk/latest-retry-b-fallback-v1.png) |
| latest-retry / b-failed-index-fallback-answer | SCR-06#stale | pass | [캡처](independent-walk/latest-retry-b-failed-index-fallback-answer.png) |
| latest-retry / b-v1-a-source | SCR-06#normal | pass | [캡처](independent-walk/latest-retry-b-v1-a-source.png) |
| latest-retry / b-decline-inquiry | SCR-06#normal | pass | [캡처](independent-walk/latest-retry-b-decline-inquiry.png) |
| latest-retry / c-package-retry | SCR-07#loading | pass | [캡처](independent-walk/latest-retry-c-package-retry.png) |
| latest-retry / c-index-retry | SCR-07#loading | pass | [캡처](independent-walk/latest-retry-c-index-retry.png) |
| latest-retry / c-retry-ready | SCR-07#stale | pass | [캡처](independent-walk/latest-retry-c-retry-ready.png) |
| latest-retry / b-ready-v2 | SCR-06#stale | pass | [캡처](independent-walk/latest-retry-b-ready-v2.png) |
| latest-review-stale / blank-reject | SCR-03#error | pass | [캡처](independent-walk/latest-review-stale-blank-reject.png) |
| latest-review-stale / old-review-stale | SCR-03#stale | pass | [캡처](independent-walk/latest-review-stale-old-review-stale.png) |
| latest-review / a-pending-lock | SCR-02#permission | pass | [캡처](independent-walk/latest-review-a-pending-lock.png) |
| latest-review / c-reject-modal | SCR-03#normal | pass | [캡처](independent-walk/latest-review-c-reject-modal.png) |
| latest-review / c-reject-escape | SCR-03#normal | pass | [캡처](independent-walk/latest-review-c-reject-escape.png) |
| latest-review / c-rejected | SCR-03#normal | pass | [캡처](independent-walk/latest-review-c-rejected.png) |
| latest-review / a-reject-visible | SCR-02#stale | pass | [캡처](independent-walk/latest-review-a-reject-visible.png) |
| latest-review / a-resubmitted | SCR-02#permission | pass | [캡처](independent-walk/latest-review-a-resubmitted.png) |
| latest-review / c-approved-after-reject | SCR-03#normal | pass | [캡처](independent-walk/latest-review-c-approved-after-reject.png) |
| latest-review / c-keyless-index | SCR-07#loading | pass | [캡처](independent-walk/latest-review-c-keyless-index.png) |
| latest-review / b-initial-index-failed | SCR-06#permission | pass | [캡처](independent-walk/latest-review-b-initial-index-failed.png) |
| latest-upload / unsupported | SCR-01#error | pass | [캡처](independent-walk/latest-upload-unsupported.png) |
| latest-upload / upload-after-reject | SCR-01#normal | pass | [캡처](independent-walk/latest-upload-upload-after-reject.png) |

실제 pinned 흐름 캡처: [01-processed](latest-live/01-processed.png), [01-processing](latest-live/01-processing.png), [01-upload-selected](latest-live/01-upload-selected.png), [01-uploaded](latest-live/01-uploaded.png), [02-answered](latest-live/02-answered.png), [02-draft](latest-live/02-draft.png), [03-approved](latest-live/03-approved.png), [03-review](latest-live/03-review.png), [04-answer](latest-live/04-answer.png), [05-c-answer](latest-live/05-c-answer.png), [05-inquired](latest-live/05-inquired.png), [05-stale](latest-live/05-stale.png), [05-unknown](latest-live/05-unknown.png), [05-v2](latest-live/05-v2.png), [06-package-download](latest-live/06-package-download.png), [06-package-ready](latest-live/06-package-ready.png), [07-versions](latest-live/07-versions.png).

## 실제 일치하지 않은 named 오류 예시(20개)

상태 슬롯 11개 외에 같은 상태의 포괄 예시 코드도 분리했다.

| API#응답 | named example / 코드 | 미일치 사유 |
| --- | --- | --- |
| API-01#403 | normal / FORBIDDEN_ROLE | A/B/C 모두 허용. 승인 전 B의 실제 코드는 NOT_APPROVED(해당 시). |
| API-01#404 | normal / NOT_FOUND | 건 ID 없는 health 고정 경로/저장 장애에도 200. |
| API-01#default | normal / INTERNAL_ERROR | 건 ID 없는 health 고정 경로/저장 장애에도 200. |
| API-02#403 | normal / FORBIDDEN_ROLE | A/B/C 모두 허용. 승인 전 B의 실제 코드는 NOT_APPROVED(해당 시). |
| API-03#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-03#409 | locked / LOCKED | 수집 종료/승인 이후 실제 COLLECTION_CLOSED, LOCKED 도달 분기 별도 미확인. |
| API-05#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-07#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-09#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-10#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-14#403 | normal / FORBIDDEN_ROLE | A/B/C 모두 허용. 승인 전 B의 실제 코드는 NOT_APPROVED(해당 시). |
| API-15#403 | normal / FORBIDDEN_ROLE | A/B/C 모두 허용. 승인 전 B의 실제 코드는 NOT_APPROVED(해당 시). |
| API-16#409 | normal / INVALID_STATE | api.md에 해당 409 상태 없음; 위 blocked 슬롯과 동일. |
| API-17#409 | normal / INVALID_STATE | api.md에 해당 409 상태 없음; 위 blocked 슬롯과 동일. |
| API-19#409 | normal / INVALID_STATE | api.md에 해당 409 상태 없음; 위 blocked 슬롯과 동일. |
| API-22#409 | normal / INVALID_STATE | api.md에 해당 409 상태 없음; 위 blocked 슬롯과 동일. |
| API-25#503 | normal / AI_UNAVAILABLE | 키 없는 실패 작업의 실제 retry 200, 로컬 독립 작업. |
| API-27#503 | normal / AI_UNAVAILABLE | 키 없는 실패 작업의 실제 retry 200, 로컬 독립 작업. |
| API-20#409 | normal / INVALID_STATE | 계약상 다른 구체 코드로 실제 반환; 이 generic code가 나오는 업무 선행 조건 없음. |
| API-23#409 | normal / INVALID_STATE | api.md에 해당 409 상태 없음; 위 blocked 슬롯과 동일. |

56개 success named 예시는 결정적 mock/client conformance 검사에 포함했다. 실제는 27개의 200 슬롯과 위 명시한 업무 분기를 검증했고 예시마다 실서버 값이 동일하다는 별도 주장은 하지 않는다.

특정 alpha timeout 초기 준비 시도에서 이미 open인 질문 때문에 검색이 재실행되지 않아 적격 timeout이 없었다([초기 기록](latest-alpha-targeted-first-attempt.json)); 질문 미생성 선행 상태만 준비해 실제 검색/timeout/open 질문을 재실행 확인했다([재실행](latest-alpha-targeted-timeout.json)). 이 차이를 숨기지 않는다.
