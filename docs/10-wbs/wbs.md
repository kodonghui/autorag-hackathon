# 09 WBS — 서버·화면 병렬 개발

> 상태: 초안 · 체크포인트 대기 (2026-12-10, KST)

입력: [08 통합 명세](../04-functional-spec/spec.md)(SPEC-01~30, 08 초안 커밋 `7cd28b2`) · [07 API](../06-api/api.md) 및 [OpenAPI 및 named mock 응답](../06-api/openapi.json) · [05 와이어프레임](../05-wireframe/README.md) · [04 사용자 흐름](../03-user-flow/flows.md) · [06 ERD](../05-erd/erd.md). 별도 고해상도 목업/디자인 토큰 단계는 이 프로젝트 변형 순서에서 생략되어 05 골격을 화면 기준으로 쓴다.

## 개발 운영

- 08, 09 체크포인트는 동희님 승인 대기. 승인된 동일 커밋을 양 트랙의 기반으로 삼고, API-01~27 및 SCR-01~07을 개발 시작 시 대조한다. 경계·응답·예시 변경은 08에서 먼저 승인, 이후 07(OpenAPI 포함)·화면·테스트를 함께 갱신하고 양 트랙에 같은 커밋을 알린다.
- 백엔드 1명(코디네이터가 발주하는 Codex gpt-6.2-sol high, fast mode), 프론트엔드 1명(Codex gpt-6.2-sol high, fast mode). 각각 자기 작업 브랜치/워크트리에서 개발·테스트·커밋하며 상대 트랙 파일을 수정하지 않는다. 기존 WIP는 선별 적용하며 그대로 병합하지 않는다.
- 서버는 Node/TypeScript + SQLite, LangGraph.js, AutoRAG Agent + Qwen. 프론트는 화면 코드와 API 클라이언트, 상태 모의 데이터만 담당. 공용 API 계약 변경과 통합은 코디네이터가 관리한다.
- 15:30~16:50 개발 타임박스 80분/트랙(총 160인분 추정), 16:50~17:10 통합·QA 20분. 직렬 의존 내에서 독립 파일 작업은 조정 가능하되, 기능 추가나 필수 범위 제거는 승인 없이 하지 않는다. 계획 시간은 추정이지 측정값이 아니다.
- 비밀값은 서버의 환경 변수 전달만 허용, 저장소/화면/README/로그/영상에 쓰지 않는다. Qwen SDK 및 서비스 그래프 안 Agent의 Qwen 호출은 `QWEN_BASE_URL=http://127.0.0.1:18765/service/compatible-mode/v1`로 사용량 프록시를 경유한다. 독립 실행 Agent의 base URL은 `http://127.0.0.1:18765/agent/compatible-mode/v1`로 구분한다. 근거: 서울 서버 `/home/orca/work/qwen-usage/README.md`, 14:54 KST healthz HTTP 200 확인(과금 호출 없음). WIP의 직접 URL은 바꾼다. 프록시는 loopback 전용이므로 Docker Linux 호스트 네트워크(승인된 설정)에서 접근, 브리지 컨테이너의 localhost를 호스트로 오인하지 않는다. 프록시를 외부에 노출하지 않는다. 비밀값 없이 개발 가능하도록 mock 계약 유지. LangSmith는 서버 환경 변수로 전달하며 project=autorag-hackathon, 가린 텍스트만 전송한다.

## 만나는 지점과 시간표

| 시각(KST) | 접점 | 통과 조건 / 담당 |
| --- | --- | --- |
| 15:25~15:30 | 개발 전 계약 체크포인트 | 코디네이터: 08·09 승인 및 API docs/OpenAPI 차이 정리, 양 트랙 같은 커밋. 질문별 tool-call cap/시간 설정 및 검색 방법 스위치 변경 가능. 프록시 base URL·Docker 연결 방식 확인 |
| 15:30~15:43 | 개발 초기에 모델·Agent 연결 확인(M1) | 서버: 프록시를 경유한 Qwen 1회와 실제 AutoRAG Agent 검색 1회(SPEC-14). 모델/Agent 구분 및 사용량, 소요 시간, LangSmith 추적 확인. 실패하면 원인/재현/남은 시간 명시. 화면: mock로 요청/응답 계약 검사, 독립 개발 시작 |
| 15:55 | API 체크(M2) | 서버: 역할·건·상태 검증과 01~11 응답 준비 정도 공유(준비되지 않은 항목 표시). 화면: 동일 API mock fixture와 네트워크 오류·상태 갱신 확인 |
| 16:25 | 버전 계약 체크(M3) | 서버: 승인 경계/ready 버전 선택/베타봇 경로·trace, 화면: v1/v2/unknown/stale/failed mock 전환. 스키마 변경 요청이 있으면 우선 08과 양쪽 계약 갱신 |
| 16:50 | 기능 고정/통합 시작(M4) | 각 트랙 마지막 커밋 ID, typecheck/테스트 결과, 미통과 API·SCR 목록 전달. 이 시점부터 새로운 기능 추가 금지, 통합 버그만 |
| 16:50~16:55 | 통합 | 코디네이터: 승인 후 각 브랜치 결과 결합, `docker compose -f compose.dev.yaml` 기동, API 연결, mock 비활성 확인 |
| 16:55~17:10 | QA / 6개 핵심 동작 | 서버: API 응답·상태·AI trace·파일 결과, 화면: 실제 브라우저 A→C→B→C→B 순으로 SCR 7개와 오류 상태 검증. 코디네이터: 통과/미통과 판정, 버그 기록·재검증 |
| 17:10~17:30 | 영상·발표 | 발표 담당: PJ-018 실제 흐름 녹화, 답변 근거/버전, Qwen·Agent·LangGraph export 및 측정 근거 반영. README 실행 방법 검증 |
| 17:30~17:40 | 최종 점검 및 제출 | 코디네이터: 영상·저장소 링크·README·실제 사용 기술 확인, 공개/제출은 사용자 승인 후. 17:40 마감 |

## 백엔드 트랙 (owner: backend)

TASK-S01~S10 기존 ID 유지. 새 추적·그래프 산출물은 S11·S12로 분리. 아래 작업에서 접하는 API의 모든 문서화된 응답 및 named example의 자료형을 대상으로 계약 테스트를 작성하고, 성공뿐 아니라 오류/중복/권한 케이스를 검사한다.

| ID | 작업·SPEC | 접점(API·TBL·SCR) | 선행 TASK | 담당 | 작업 시간/추정 | 완료 조건 |
| --- | --- | --- | --- | --- | --- | --- |
| TASK-S01 | 서버 뼈대, SQLite schema/마이그레이션, case-1, 역할/건 검사, 공통 오류, Docker (SPEC-08, SPEC-09, SPEC-14) | API-01, API-02; TBL-01~TBL-13, TBL-04b; SCR 공통 | 없음 | backend | 15:30~15:36 / 6분 | 빈 볼륨에서 schema 생성; node 실행·compose.dev.yaml로 server, 데이터 볼륨, web 경로 환경 설정; API-02 역할/다른 건 400/403/404 테스트. WIP의 실제 서버 엔트리 없음 보완 |
| TASK-S02 | Qwen/AutoRAG 어댑터, 사용량 프록시, retrieval 설정·상한·시간 제한 (SPEC-02, SPEC-14, SPEC-19, SPEC-26) | API-01, API-05, API-16; TBL-11, TBL-13 | TASK-S01 | backend | 15:36~15:43 / 7분 | 실제 Qwen+Agent 각각 호출·경로 확인(M1), Agent 내부 tool-call 3 및 45초 기본, sparse+BM25/bm25_only 및 선택 reranker off 설정; 마스킹·실패 분류 검사. 실제 실패는 숨기지 않음 |
| TASK-S03 | 파일 처리·작업본 색인·개인정보·A 재시도 (SPEC-01, SPEC-02) | API-03, API-04, API-05, API-26; TBL-02, TBL-11; SCR-01 | TASK-S01, TASK-S02 | backend | 15:43~15:51 / 8분 | 지원 형식 파싱 처리, 미지원/닫힘 거절, 파일 진행 조회, 마스킹 후 색인, 성공 원본만 삭제, 실패 파일 재처리 및 동일 행 |
| TASK-S04 | Qwen 추출·결정 날짜 및 지식 표 (SPEC-03) | API-05, API-06; TBL-03; SCR-02 | TASK-S03 | backend | 15:51~15:56 / 5분 | PJ-018 수량 5→6, 출처·이전 값·매입 단가 확인; 날짜 충돌은 후보 임의 결정 안 함 |
| TASK-S05 | LangGraph.js alpha 6노드, 초안·A 답·수정 (SPEC-04, SPEC-05, SPEC-06, SPEC-19~24) | API-05, API-07, API-08, API-09, API-10; TBL-03~TBL-05, TBL-10, TBL-11 | TASK-S04 | backend | 15:56~16:07 / 11분 | work 색인 실제 검색→발주 번호·점검 보완 질문, A 답·출처·확인 후보 기록, 실패 재시도 후 A 작성 값 보존; 6개 노드 각각 단위 테스트; 알파봇 빈칸 Agent 검색 동시 최대 3개, 실제 전체 소요 시간 완료 기록 |
| TASK-S06 | 검토 스냅샷·승인/반려 트랜잭션, 공개 경계와 버전별 색인 (SPEC-07, SPEC-08, SPEC-09, SPEC-14) | API-11, API-12, API-13, API-14, API-15, API-27; TBL-01, TBL-04, TBL-04b, TBL-06, TBL-11 | TASK-S05 | backend | 16:07~16:17 / 10분 | 422·잠금·반려 사유/old review 409·403, 승인 멱등, 즉시 v1 공개, 색인 building→ready/failed와 C 재시도, work/approved 분리 |
| TASK-S07 | LangGraph.js beta 5노드의 질문/근거/모름 분기 (SPEC-10, SPEC-25~29) | API-16; TBL-03, TBL-06, TBL-07, TBL-11, TBL-13; SCR-06 | TASK-S02, TASK-S06 | backend | 16:17~16:27 / 10분 | 4종 Answer 상태·근거 ID·실제 버전/최신 버전·trace; v2 building→v1(최초 no ready→failed), 버전 고정·상한·early unknown 검증; 미확인 모름 항목 색인 제외/compose 전 근거 폐기 및 회귀 ‘유지보수 계약 체결 여부’ → status unknown |
| TASK-S08 | beta 문의 초안 6번째 노드, C 답변 완료·새 버전·갱신 (SPEC-11, SPEC-12, SPEC-15, SPEC-30) | API-17, API-18, API-19, API-21, API-22; TBL-03, TBL-06, TBL-08, TBL-09, TBL-11, TBL-12; SCR-04, SCR-06 | TASK-S06, TASK-S07 | backend | 16:27~16:36 / 9분 | 모름 answerId만 한 문의, 실패 없음/중복 없음, 완료 동시 요청 v2 하나, 기존 값 변경 이력 또는 C 답변 행, 갱신 표시 |
| TASK-S09 | 패키지·md·감사 기록 (SPEC-13, SPEC-17, SPEC-18) | API-20, API-23, API-24, API-25; TBL-06, TBL-10, TBL-12 | TASK-S06, TASK-S08 | backend | 16:36~16:43 / 7분 | 버전별 zip 7개, agent.md→CLAUDE.md 설치 스크립트, 민감 데이터 제외, 실패 재시도/다운로드 차단; md 해당 버전/감사 5종 검증 |
| TASK-S11 | LangSmith 추적 공통 연결 (SPEC-02, SPEC-10, SPEC-14, SPEC-19~30) | API-01, API-16; TBL-13 | TASK-S02, TASK-S05, TASK-S07, TASK-S08 | backend | 16:43~16:46 / 3분 | S02부터 삽입한 공통 추적을 마지막 대조: alpha/beta 각 노드, Qwen 추출, 토큰/시간/결과·trace ID, 가린 텍스트만. 사용량 프록시 실측과 누락 표시 |
| TASK-S12 | 실제 LangGraph 정의에서 장표 5·6용 export/최종 계약 테스트 (SPEC-14, SPEC-16, SPEC-19~30) | API-01~27, SCR-02, SCR-06 | TASK-S01~09, TASK-S11 | backend | 16:46~16:50 / 4분 | alpha 6·beta 6도구 및 분기 graph export(Mermaid 또는 SVG), 실제 정의와 일치 확인; 테스트 결과와 commit 전달. 발표 담당에게 산출물 경로 전달 |
| TASK-S10 | 통합 백엔드 QA 및 README 실행 증거 (SPEC-16) | API-01~27; TBL-01~13, TBL-04b | TASK-S12, TASK-I01 | backend | 16:55~17:10 / 15분 | 핵심 6개 API/저장·호출 체크, 실패별 BUG 및 재검증, 측정값/표본 수/실제 기술 명시 |

## 프론트엔드 트랙 (owner: frontend)

05 와이어프레임([SCR-01~07](../05-wireframe/README.md), 공통 헤더와 본문 영역) 기준. 각 화면의 normal/loading/empty/error/permission/stale(해당하지 않는 상태는 이유 기록)을 named mock 및 오류 응답으로 검사한다. 07 OpenAPI의 자료형을 사용하고, 성공만 맞춰 화면을 완성했다고 판단하지 않는다.

| ID | 작업·SPEC(REQ·FL·SCR 매핑은 08 해당 행) | 경로·API | 선행 TASK | 담당 | 작업 시간/추정 | 완료 조건 |
| --- | --- | --- | --- | --- | --- | --- |
| TASK-W01 | 공통 shell·역할 전환·API client·mock adapter (SPEC-08, SPEC-09, SPEC-14) | SCR-01~07; API-01, API-02 · OpenAPI | 없음 | frontend | 15:30~15:41 / 11분 | 상단 PJ-018/역할 버튼, 올바른 역할 경로, X-Role 전송, 이전 역할 응답 폐기, 상태 오류 UI; mock/real 단일 스위치. 응답 examples의 fixture 일치 M1 |
| TASK-W02 | 자료 업로드·수집·진행·재시도 (SPEC-01, SPEC-02) | SCR-01 /; API-03, API-04, API-05, API-26 | TASK-W01 | frontend | 15:41~15:52 / 11분 | 파일 accepted/rejected 분리, 닫힌 후 잠금, polling 상태·실패 재시도, 오류 후 유지. / 화면 실제 렌더 확인 |
| TASK-W03 | 초안·지식 표·알파봇 보완과 승인 요청 (SPEC-03~07, SPEC-19~24) | SCR-02 /draft; API-06~11 | TASK-W01, TASK-W02 | frontend | 15:52~16:10 / 18분 | 양식 항목 값·출처/이전 후보 5→6·A 작성 대조, 발주 번호 근거 및 점검 질문 입력, '없음' 확인, 422 빈 항목, 대기 잠금/재시도. 화면 상태 6개 |
| TASK-W04 | C 검토·반려, 문의함/답변 완료 (SPEC-08, SPEC-11, SPEC-12, SPEC-18, SPEC-30) | SCR-03 /review, SCR-04 /inquiries; API-08, API-12, API-13, API-18, API-19, API-24 | TASK-W01, TASK-W03 | frontend | 16:10~16:23 / 13분 | 검토 ID와 고정 문서·사유 입력, stale 시 재조회, 감사 기록 조회, 문의 기존 항목/새 질문 및 변경 이유, 중복 방지·완료 버전 표시 |
| TASK-W05 | B 승인본·베타봇·문의·갱신 (SPEC-09~12, SPEC-15, SPEC-25~30) | SCR-05 /handover, SCR-06 /chat; API-14, API-16, API-17, API-18, API-21, API-22 | TASK-W01 | frontend | 16:23~16:37 / 14분 | 승인 전 잠금, 근거·실제 답 버전/최신 버전 및 trace, 4상태 구분, 모름만 문의하기, loading/중복 방지 및 B 재시도. v2 building 중 v1, ready v2 갱신 예시 |
| TASK-W06 | 버전 관리·다운로드·색인/패키지 재시도 (SPEC-13, SPEC-14, SPEC-17) | SCR-05 /handover, SCR-07 /versions; API-15, API-20, API-23, API-25, API-27 | TASK-W04, TASK-W05 | frontend | 16:37~16:46 / 9분 | C 버전별 색인/패키지 상태·실패 이유·재시도, B zip 준비 시 다운로드 및 별도 md; 준비 전 409, wrong role 403, stale polling. zip/md mock/real blob 동작 |
| TASK-W08 | 7경로 mock 시연·렌더 검증 및 통합 전달 (SPEC-16, SPEC-09) | SCR-01~07; API-01~27 | TASK-W02~W06 | frontend | 16:46~16:50 / 4분 | 실제 렌더에서 7경로 이동, 적어도 기본 및 대표 오류 상태 확인; hover/click·가림/한글 줄바꿈, 키보드 접근·상태 텍스트, mock이 실사용 응답인지 구분, 커밋/결과 전달 |
| TASK-W07 | 실제 통합 QA·시연 리허설 (SPEC-16) | SCR-01~07; API-01~27 | TASK-W08, TASK-I01 | frontend | 16:55~17:10 / 15분 | mock 해제 실제 서버에 A→C→B→C→B, 정상·모름·실패·권한·갱신·다운로드, BUG/재현/수정 증거 전달 |

## 통합 및 제출

| ID | 작업 | SPEC·접점 | 선행 TASK | 담당 | 작업 시간 | 완료 조건 |
| --- | --- | --- | --- | --- | --- | --- |
| TASK-I01 | 승인된 계약으로 양 트랙 통합 실행 | SPEC-01~30 · API-01~27, SCR-01~07 | TASK-S12, TASK-W08 | coordinator | 16:50~16:55 | 양 브랜치 커밋 확인, 권한 승인 후 결합. compose.dev.yaml 기동, 실제 서버/화면 연결과 health 확인 |
| TASK-I02 | 핵심 6개 검증·결과 확인 및 범위 고정 | SPEC-16, FL-01 | TASK-S10, TASK-W07 | coordinator | 17:10 결과 확인(16:55부터 병행 모니터) | 증거를 테스트 결과·BUG에 연결, 미통과는 숨기지 않음. 통합 통과 상태 확인 전 출시/공개하지 않음 |
| TASK-I03 | 발표·영상·README (장표 그래프 포함) | SPEC-16, SPEC-19~30 | TASK-I02 | presentation | 17:10~17:30 | 실제 PJ-018 녹화·그래프·근거·모델·실행 방법 정리, 하지 않은 기술 명시하지 않음 |
| TASK-I04 | 제출물 검토·제출 | SPEC-16 | TASK-I03 | coordinator | 17:30~17:40 | 마감 전 제출, 사용자 공개/제출 승인 확인 |

## Mock–실서버 접점

- 계약 파일 `docs/06-api/openapi.json`: 각 operationId와 x-corthex API ID, request body, 응답 status/schema/examples. 프론트 mock adapter는 이 파일의 named example을 직접 읽거나 해당 commit과 동기화된 fixture로 사용한다. 정적 example만으로 연결된 시연 상태를 재현할 수 없으므로 in-memory 상태 전환 fixture(수집 → 초안 → pending → approved v1 → 문의 → v2 building → ready)를 W01~06에서 구성한다. 시험 전송에 키 불필요.
- API 응답 상태: 오류 400/403/404/409/422/503/default 및 도메인 `Answer.status` 4가지, 파일 단계/상태, draft status, version indexStatus/packageStatus, inquiry status. 모의/실 API 응답 형식·오류 코드 동일. 화면 오류 상태를 모의 데이터로만 본 것과 실제 서버로 검증한 것을 분리해 기록한다.
- 프론트 클라이언트는 상대 경로 /api 및 X-Role, JSON/multipart, zip/md blob만 쓴다. 서버/AI 프록시 주소나 키를 브라우저에 넣지 않는다. 개발 초기 WIP 정적 코드와 07 계약 간 차이는 08의 열린 질문 확인 후 양 트랙에 같은 수정 commit을 제공한다.
- 통합 시 mock 비활성화 상태 확인, Docker 내 환경 변수 주입·볼륨·포트·호스트 설정 확인, 실 Qwen/Agent 경로의 실패를 mock 성공으로 대체하지 않는다. 기존 예시의 20초 등 숫자는 실제 측정과 별도이며 시연에서 측정값이라고 내보내지 않는다.

## WIP 재사용 판단

아래는 커밋 트리와 공개 코드 구조를 검토한 결과이며 빌드/테스트 통과 판정은 아니다. 기반은 최신 09 승인 커밋, 각 WIP에서는 코드만 선별해서 가져온다(이전 문서로 덮지 않음).

| WIP | 재사용할 파일·TASK | 달라진 계약/필수 보완 |
| --- | --- | --- |
| dev/server-wip (`9e89b6b`) | TASK-S01 뼈대: Dockerfile.dev, compose.dev.yaml, .dockerignore, server/package.json·lock·tsconfig, errors.ts, settings.ts | 엔트리·라우팅·SQLite 데이터 구현 없음. compose 기동·volume·health 실제 검증, @langchain/langgraph 및 tracing 의존성 추가 |
| dev/server-wip (`9e89b6b`) | TASK-S02/S03 도우미: server/src/qwen.ts(JSON 검증·timeout/cache), privacy.ts, autorag.ts(색인 생성/검색, scope), agent-guard.js, scripts/minsync.sh | 기존 직접 Qwen URL → 환경 설정 사용량 프록시 base URL; 기존 12-call burst guard와 180초 refresh는 08 기본값 적용, 실제 내부 카운터·45초 전체 제한, 버전별 승인본/작업본 격리, retrieval config switch 및 LangSmith 마스킹. 캐시는 case/버전과 actual-called trace 경계 검증. 1,062건 전체 색인/다른 건 검색을 시연 건과 섞지 않음 |
| dev/server-wip (`9e89b6b`) | TASK-S04~S12 | 재사용할 완성 기능 없음; 어댑터 위에 그래프·추출·트랜잭션·API·패키지·추적·검증 구현 |
| dev/web-wip (`a682f62`) | TASK-W01: web/api.js(역할 헤더, 오류 처리, multipart, blob), web/index.html(shell·live-region·dialog) | 실제 역할별 UI/CSS/라우트 동작 구현 없음. reject에 reviewId 추가, answerInquiry reason 추가, API-26/27 등 추가, 모의 fixture·새 응답 types/approval 및 stale 표시. 7 SCR 전체 연결 |
| dev/web-wip (`a682f62`) | TASK-W02~W08 | API client 메서드는 선별 재사용; 실제 화면/상태/QA는 미구현 |

## 늦어지는 경우 우선순위와 검증

- 필수 요구사항과 핵심 6개는 유지한다. REQ-030은 이미 보류(DEC-013). 장식/애니메이션, 고급 스타일, 선택 reranker는 당일 후순위. 필수 기능/지원 형식을 빼야 한다면 코디네이터가 동희님과 항목별 결정하고 08 및 두 트랙에 반영해야 하며 자동 생략하지 않는다.
- 08 검색 상한 3회/Agent 45초/early unknown 제안 및 검색 방식 스위치로 개발하며 최종 실험 결정을 설정에 반영한다. 프록시 주소는 확인되었고 Docker 안 실제 연결 및 과금 호출 확인이 M1 선행 조건이다. 연결 전에도 mock 계약·UI·DB·라우팅 개발은 진행 가능하다.
- 명세 30개 모두 서버/화면/QA TASK에 매핑; 모든 API-01~27 트랙에 배치. 의존 순환 없음. 80분씩 개발, 15분씩 실제 통합 검증은 계획값이며 완료 상태가 아니다. 코드/브라우저/실제 호출 결과는 10·11에서 확인한다.
