# TASK-S10 · PJ-018 백엔드 실제 검증 기록

- 검증일: 2026-12-10 KST. 백엔드 `dev/server-wip` 구현, 실제 로컬 rootless Docker 테스트 서비스와 독립 W07 통합 서비스.
- 실제 Qwen 3.7 Plus 및 `@autorag/librarian@2.16.4` AutoRAG Agent, KURE 희소+BM25, LangGraph.js, SQLite 사용. 컨테이너는 호스트 사용량 프록시에 전용 Unix 소켓 릴레이로 연결. 별도 대체 검색을 사용하지 않음.
- 재현용 서버 실행·환경 변수·검증 명령: [server/README.md](../../server/README.md). 원시 자료·키·인증 헤더는 이 기록에 넣지 않음. 브라우저 통합 검증은 W07 담당 기록과 구분.

## SPEC-16 핵심 6개

| 검증 | 실제 결과 및 확인한 증거 |
| --- | --- |
| 1. 수집 → 초안 (SPEC-01~05, 19~23) | PJ-018 지원 파일 19건(xlsx 9, docx 4, pdf 2, eml 2, hwpx 1, pptx 1) 파싱·마스킹·색인·Qwen 추출 성공. 작업본 색인 75,109ms, 파일 19/19 `extracted/done`, 원본 파일 0개. 최초 처리 trace `5b3f366f-3875-442e-9acd-3673a9957516` (232.4초, 일부 보완 질문 검색 시간 초과); 재시도에서 부분 성공 보존. 최종 재시도 `2ef8b0ee-a4cb-478f-8a07-441c17a02157` (57.2초) `botStatus=ok`. quantity=6, 이전 값=5, 결정일 2026-04-05, 실제 출처 PJ-018_변경회의록_최종.docx 문단 6. PO= PJ-018-PO, 질문 resolved; 다음 점검·유지보수·남은 이슈 open 확인. A가 다음 점검을 작성·유지보수 모름·남은 이슈 없음을 답해 필수 8/8. 별도 W07 실제 재시도 97.697초로 초안 ok 확인. |
| 2. 승인 경계 (SPEC-06~09, 18) | API-11 빈 필수 항목 422 및 최상위 items, B 승인 전 9개 조회·질문·문의·다운로드 요청 403, pending 수정 409, 공백 반려 사유 400, 반려→재요청→오래된 reviewId 409, 최신 승인·중복 재전송 모두 v1 하나. 승인 직후 B 공개, 초기 색인 building 질문은 `failed(index_building)`, trace `2e1e5348-a0b3-4894-bc86-ded033f7d1c3`; v1 색인 9문서, 11,292ms 후 ready. 공개 DTO에서 작업본 candidates/fileValue 제거. |
| 3. 정상 질문 (SPEC-10, 25~28) | 동일 질문 ‘장비 수량은?’ 실제 답 `ok / 장비 수량은 6대입니다.`, file 출처·quantity 근거 1개·v1, trace `ec3c5b1e-b05a-428c-90a1-e0f85cc99b4e` (25.683초; Agent 18.957초, Qwen 6.646초). 독립 W07 trace `697a3730-dede-4004-8103-dcad14b90c48`: 6, v1, Agent 34.736초, Qwen 4.123초, 출처·이전 값 5 표시. A 작성 점검 질문도 실제 답 `2027-01-15 정기 점검, 담당 C`, sourceKind=A, trace `780751b2-2dc5-4e46-985d-59743b6d978e` (27.969초; Agent 23.218초, Qwen 4.676초). 정상 수량/점검 표본 **3건**(독립 W07 포함). |
| 4. 업무 외·모름·실패 (SPEC-10/14/29) | 날씨 질문 `out_of_scope`, Agent 미호출, trace `c68fbc38-cd21-49bc-96bc-472151e06a7e` (1.105초). v1 유지보수 계약 체결 여부 `unknown` 및 evidence=[], trace `49260618-1825-4e09-8acc-9fa2176770ed` (22.855초; Agent 21.343초, 실제 toolCalls=3, 검색 후보 hits=2이나 유효 유지보수 근거 없음). W07 실제 Qwen HTTP400에서 API-16은 200 `failed(error)`, trace `b6dda65a-1d02-49f9-8052-2da2bb9e19e1`, 수정 후 정상 답 재검증. 초기 no-ready 실패 및 timeout/오류 주입 테스트에서도 문의 불가 확인. |
| 5. 문의 → 새 버전 (SPEC-11/12/15/30) | unknown 답에 대한 실제 Qwen 문의 초안 `open`, trace `6b558863-a295-46ab-9756-c6bd5281ada1` (1.754초), 동일 answerId 재전송 동일 문의. C 기존 항목 변경 이유 누락 400, 답변 완료 trace `de91896a-0eb9-4c37-9c2f-552e884c2fa8`로 v2 building 즉시 공개, 동일 요청 재전송 v2 하나, 알림 1개. v2 생성 중 같은 질문 trace `958076d1-b430-4a16-b130-95c3b51e59a1`: 실제 `version=1/latestVersion=2, unknown` (42.206초, Agent 40.276초), 요청 도중 v2 ready여도 v1 고정. v2 색인 10문서, 12,564ms; ready 후 같은 질문 `ok / 유지보수 계약 체결됨`, sourceKind=C, version=2/latestVersion=2, trace `5638ef5f-19af-47f3-a286-26b4ab659f44` (25.307초; Agent 19.239초, Qwen 6.041초). B 알림 읽기 및 감사 기록 확인. v2 실패 시 v1 답은 회귀 테스트에서 별도로 확인. |
| 6. 패키지 (SPEC-13/17/18) | 실제 v1/v2 각각 packageStatus ready(시도 1), ZIP 정해진 7개 파일, 각각의 `인수인계서.md`가 해당 버전 별도 MD 응답과 바이트 단위 일치. 감사 5종, 총 9행. 패키지 실패→C 재시도→동일 버전 ready 및 Linux install.sh 동작은 자동 테스트의 실패 주입/임시 프로젝트에서 실행 확인. Windows install.ps1 정적 검사 통과, Windows에서 실제 실행은 미확인. |

### 최신 코드 전체 수집 1회 재검증

`c305039`, 새 빈 Docker 데이터 디렉터리, trace `c16a947f-0745-464d-90f2-602650cc35d7`: 전체 PJ-018 20파일 업로드 → 지원 19개·미지원 PNG 1개 거절 → 별도 재시도 없이 **201.9초에 botStatus=ok**, File 19/19 done·실패 0·원본 0. 작업본 색인 75,986ms, alpha Agent 질문 4개/최대 병렬 3, 검색 구간 61.474초(4/4 실제 성공). Qwen 직접 호출 24건, 입력 30,608·출력 7,043 토큰(Agent 내부 LLM 토큰은 별도 측정). quantity=6, previous=5, date=2026-04-05, spec 및 발주 번호 채움, PO resolved, 다음 점검·유지보수·남은 이슈 open. 필수 미충족은 open_issues 하나로 A 확인 대기. 완료 시각 16:12 KST.

## 수정 및 재검증

| ID | 관측한 실패/원인 | 수정·재검증 |
| --- | --- | --- |
| BUG-BE-001 | 첫 실제 19개 수집에서 4개 추출 응답의 스프레드시트 출처 검증이 너무 엄격하여 실패. | `982971a` 이후 실제 행 위치·값 확인, 문서의 명시 결정 날짜·사양 구분 개선. 후속 19/19 추출 성공, 수량 6·이전 5·매입 단가 확인. |
| BUG-BE-002 | 실제 alpha 검색 6개, 병렬 3, 78.274초 중 2개 45초 timeout(trace `bd281bcb-4dcf-48c3-bf3d-eeeff4badb60`); 기존 구현은 성공 보완 질문도 폐기. | `624762d`: 질문별 Qwen 결과/부분 성공 저장, 미완료 키만 재시도, 승인된 alpha 빈칸 시간 한도→A 확인 질문 규칙(실제 timeout은 추적 유지). 최종 retry `2ef8b0ee...` ok, 유지보수 open. 회귀 테스트 실제 graph 6노드 및 A 값 보존. |
| BUG-BE-003 | W07 API-16 scope 분류 HTTP400. 128/512 maxTokens 모두 재현. JSON 호환 모드에서 메시지에 JSON 지시가 없었음. | `d0f636e`: 모든 구조화 요청에 JSON 지시 추가. 같은 128 maxTokens 실제 Qwen 성공 trace `0c359f0d-977d-42ee-853b-c65d6c0039e7` (1.457초, 195 입력/6 출력 토큰), 회귀 테스트 및 이후 실제 B 정상 답 확인. |
| BUG-BE-004 | d0f636e의 엄격한 원문 포함 검사가 실제 Agent의 래핑된 근거 조각 전체를 버림. 독립 trace `dc90111c-a173-4a32-b494-4a8ea44863ec`: ready 9문서, 실제 searched=1/results=1, 수량 출처 매핑 성공, Agent 답에 6 포함, excerpt 303자/원본 216자. | `b3aebbd`: 실제 Agent 출처 매핑은 유지하며 래핑된 근거에서 일치하는 원문 행만 반환. 하네스와 서비스는 동일 `searchDocuments(q,{routeOverride:'local',scope:absoluteDocRoot,topK})`; 서비스 topK 6, 독립 승인본 디렉터리 사용. 실제 같은 수량 질문 `ec3c5b1e...` 및 W07 `697a3730...` ok. 래핑/위조값 회귀 테스트. |
| BUG-BE-005 | 이전 코드로 생성된 v1 DB snapshot에 작업본 후보 속성이 남아 공개 DTO로 노출. | `b3aebbd`: 기존 불변 snapshot은 건드리지 않고 모든 Version DTO에서 candidates/fileValue 제거. 회귀 fixture와 W07 기존 v1 실제 후보 0개 확인. |
| BUG-BE-006 | A 작성 점검 날짜·담당에 대한 Qwen의 자연스러운 표현을 전체 문자열 일치 검사에서 제외. | `c305039`: 실제 Agent 근거 ID·선택된 승인 행·숫자 검증을 통과한 직접 항목 질문에서만 정확한 승인 값을 표시하도록 정규화. 회귀 테스트 및 실제 A 근거 trace `780751b2...` ok. |

## 계약·코드 검증과 측정

- OpenAPI 27개 operation, 모든 named example 자료형 **204개** 검증. 실제 로컬 HTTP API 테스트에 동일 응답 스키마 검사를 적용; 성공, 권한, 상태, 유효하지 않은 입력, 503 시작 전 설정 누락, 공통 default 오류, 멱등성 및 버전 고정 확인. OpenAPI에 공통으로 적힌 모든 409/503 분기가 실제 상태로 정의된 것은 아님(M13 등); 의미 없는 상태를 임의로 만들지 않음.
- TypeScript typecheck PASS, Node 24/Python 3 전체 테스트 **18/18 PASS** (실행 26.156초), 27개 operation 공통 오류 매트릭스 102요청(400 54건, 금지 역할 403 22건, 다른 건 404 26건). 실제 그래프 export 재생성 후 diff 없음: [alpha.mmd](../10-wbs/graphs/alpha.mmd) 6노드/10간선, [beta.mmd](../10-wbs/graphs/beta.mmd) 6노드/12간선. 사용자 동작에 따른 A 답 반영·B 문의 선택은 별도 graph invocation.
- 실제 live4 누적 SQLite 측정(초기·실패·재시도 포함): Qwen 직접 호출 기록 44건(입력 36,255·출력 9,575 토큰); Agent 호출 기록 19건(12 ok, 1 limit, 6 timeout). Agent 내부 LLM 토큰은 ai_calls에서 미제공(null)로 유지하며 프록시 로그와 별도로 집계. 테스트 답변 12행(3 ok, 7 unknown, 1 out_of_scope, 1 failed; 수정 전 실패·모름도 포함)이므로 이를 최종 모델 정확도로 사용하지 않음.
- 명시적 도구 실행 0회라도 실제 Agent prefetch가 근거를 찾을 수 있음. 관측된 수량 답의 toolCalls=0을 그대로 유지; 유지보수 미확인 질문에서 실제 toolCalls=3 확인. 임의로 toolCalls를 늘리지 않음.
- Qwen과 Agent 모델 요청에 동일 `X-Request-Trace-Id` 전달; 키 없는 테스트 환경에서 직접 HTTP 헤더·429 재시도 두 개의 ai_calls·모델 옵션을 확인. **실제** 별도 loopback HTTP 관측 릴레이(기존 18765 프록시로 그대로 전달, 헤더 값/본문 로그 없음) trace `26818a27-f99b-4d84-a767-4792c0c31fb1`: Qwen 직접 요청 1/1, 실제 Agent 내부 Qwen HTTP 요청 6/6, 총 7/7 ID 일치. Qwen 직접 1.778초/110 입력·1 출력 토큰, Agent 19.132초/hits 1. 16:13 KST 공유 사용량 로그 18,132행 확인 시 trace 필드가 아직 활성화되지 않아 기존 실제 요청의 공유 통합 로그↔API ID 연계는 미확인, 코디네이터에게 보고. LangSmith는 기본 OFF, 기존 S02/S04 기록은 보조 자료만.
- `docker compose config --quiet`, `git diff --check`, `.env` ignore 확인. 코드/브랜치 diff에 실제 Qwen 및 LangSmith 키 값 포함 여부를 값 출력 없이 확인(둘 다 없음).

## 남은 검증

- 실제 Windows 설치 스크립트 실행(정적 검사까지만 완료).
- 공유 사용량 프록시의 trace 필드 활성화 후 실제 직접 Qwen/Agent 내부 요청의 연계 재검증.
- 브라우저 UI 조작 및 제출 영상은 W07·발표 담당의 독립 검증 범위.
