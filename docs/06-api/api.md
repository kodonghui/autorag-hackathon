# API 계약 (오늘 범위)

> 상태: 초안(체크포인트 전)

상태: 초안(2026-12-10). 서버·화면 작업자가 같이 맞추는 기준. 바꿀 때는 이 문서를 먼저 고치고 두 작업자에게 알림. 입력: [ERD](../05-erd/erd.md), [화면](../05-wireframe/README.md), [흐름](../03-user-flow/flows.md). SPEC 번호는 참고 초안이며 08에서 확정.

## 공통

- 기준 주소 `/api`, JSON(UTF-8). 내려받기만 zip.
- 역할: 모든 요청에 `X-Role: A | C | B` 헤더. 빠지면 400, 허용되지 않은 역할이면 403.
- 오류 형식: `{"error": {"code": "LOCKED", "message": "승인 대기 중에는 고칠 수 없습니다"}}`
- 오류 코드: `BAD_REQUEST`(400), `FORBIDDEN_ROLE`(403), `NOT_FOUND`(404), `NOT_APPROVED`(403), `LOCKED`·`INVALID_STATE`·`COLLECTION_CLOSED`·`PACKAGE_NOT_READY`(409), `UNSUPPORTED_TYPE`(415), `MISSING_ITEMS`(422), `AI_UNAVAILABLE`(503: 시작 전 설정 누락), `INTERNAL_ERROR`(default).
- 외부 호출 결과 `status`: `ok`(근거 있음) · `unknown`(근거 없음) · `out_of_scope`(업무 외 질문) · `failed`(시간 초과·호출 오류, `reason` 포함).
- 승인본이 없을 때 B의 열람·질문·내려받기는 403 `NOT_APPROVED`.
- 시연 건 ID는 서버가 시작할 때 하나 만듦: `case-1`.

## 목록

| ID | 메서드·경로 | 역할 | 요청 | 응답(200) | 오류 | SPEC |
| --- | --- | --- | --- | --- | --- | --- |
| API-01 | `GET /api/health` | 모두 | - | `{ok, qwen: "ok"\|"failed", autorag: "ok"\|"failed"}` | - | SPEC-14 |
| API-02 | `GET /api/cases/:caseId` | 모두 | - | `Case` | 404 | 공통 |
| API-03 | `POST /api/cases/:caseId/files` | A | multipart `files[]` | `{accepted: File[], rejected: [{name, reason: "unsupported_type"}]}` | 409 `COLLECTION_CLOSED`·`LOCKED` | SPEC-01 |
| API-04 | `GET /api/cases/:caseId/files` | A·C | - | `File[]` | - | SPEC-01 |
| API-05 | `POST /api/cases/:caseId/collect/close` | A | - | `{status: "processing", files: File[]}` 즉시 반환(knowledge/draft 없음). 백그라운드 처리, API-04 polling 후 API-08 조회 | 409 `COLLECTION_CLOSED` | SPEC-01~05 |
| API-06 | `GET /api/cases/:caseId/knowledge?version=work\|N` | A·C(work), 모두(N) | - | `KnowledgeItem[]` | 404, 403 `NOT_APPROVED`(B 승인 전 version=N) | SPEC-03, SPEC-09 |
| API-07 | `POST /api/cases/:caseId/draft` | A | - | `Draft` (알파봇 초안·보완 질문 다시 만들기, 실패 뒤 다시 하기용; botStatus=running 동안 만드는 중) | 409 | SPEC-04, SPEC-05, SPEC-14 |
| API-08 | `GET /api/cases/:caseId/draft` | A·C | - | `Draft` (botStatus, botReason?) | 404(초안 미생성) | SPEC-04 |
| API-09 | `PATCH /api/cases/:caseId/draft/items/:key` | A | `{value}`(직접 고침, 출처 'A 작성') 또는 `{candidateId}`(최신 후보 확인, 출처는 그 자료) | `Draft` | 409 `LOCKED` | SPEC-06 |
| API-10 | `POST /api/cases/:caseId/questions/:questionId/answer` | A | `{answer}` 또는 `{unknown: true}` | `Draft` | 404, 409 | SPEC-05 |
| API-11 | `POST /api/cases/:caseId/submit` | A | - | `Draft` (`status: "pending"`) | 422 `MISSING_ITEMS` + 최상위 `items: string[]`, 409 | SPEC-07 |
| API-12 | `POST /api/cases/:caseId/approve` | C | `{reviewId}` | `Version` (최초 승인: indexStatus/packageStatus=building, 동일 승인된 reviewId 재전송: 기존 Version 그대로 HTTP 200) | 403, 409(다른/오래된 reviewId 또는 승인 가능한 pending 아님) | SPEC-08 |
| API-13 | `POST /api/cases/:caseId/reject` | C | `{reviewId, reason}` | `Draft` (`status: "draft"`, `rejectReason`) | 400, 403, 409 | SPEC-08 |
| API-14 | `GET /api/cases/:caseId/versions/latest` | 모두 | - | `Version` | 403 `NOT_APPROVED`(B), 404 | SPEC-09 |
| API-15 | `GET /api/cases/:caseId/versions` | 모두 | - | `Version[]` (각 Version의 packageError?, indexError?, indexBuildMs? 포함; 오류는 키·원문 없는 요약, 시간은 측정된 경우만) | 403 `NOT_APPROVED`(B) | SPEC-09, SPEC-13 |
| API-16 | `POST /api/cases/:caseId/ask` | B | `{question}` | `Answer` (시작 후 장애는 status=failed + trace) | 403 `NOT_APPROVED`, 503(시작 전 설정 누락) | SPEC-10, SPEC-14 |
| API-17 | `POST /api/cases/:caseId/inquiries` | B | `{answerId}` | `Inquiry \| InquiryFailure` (Qwen 문의 초안 성공 또는 기존 문의; 시작 후 실패는 200 및 미등록) | 400(`unknown` 답이 아님), 503(시작 전 설정 누락) | SPEC-11 |
| API-18 | `GET /api/cases/:caseId/inquiries?status=open\|answered` | C·B | - | `Inquiry[]` | 403 `NOT_APPROVED`(B 승인 전) | SPEC-11 |
| API-19 | `POST /api/cases/:caseId/inquiries/:inquiryId/answer` | C | `{answer, itemKey?, reason?}` | `{inquiry: Inquiry, version: Version}` (답변 완료 = 승인, 새 버전. 이미 답변된 문의면 같은 결과를 다시 돌려줌) | 400, 403 | SPEC-12 |
| API-20 | `GET /api/cases/:caseId/package?version=N` | B·C | - | zip (`handover-v{N}.zip`, 7개 파일) | 403 `NOT_APPROVED`, 409 `PACKAGE_NOT_READY` | SPEC-13 |
| API-21 | `GET /api/cases/:caseId/notifications` | B | - | `[{id, type: "knowledge_updated", version, read}]` | 403 `NOT_APPROVED`(B 승인 전) | SPEC-15 |
| API-22 | `POST /api/cases/:caseId/notifications/:id/read` | B | - | `{ok: true}` | 404 | SPEC-15 |
| API-23 | `GET /api/cases/:caseId/handover.md?version=N` | B·C | - | 마크다운 파일 | 403 `NOT_APPROVED` | SPEC-17 |
| API-24 | `GET /api/cases/:caseId/audit` | C | - | `[{at, role, action: "edit_item"\|"submit"\|"approve"\|"reject"\|"answer_inquiry", targetId}]` | 403 | SPEC-18 |
| API-25 | `POST /api/cases/:caseId/versions/:version/package/retry` | C | - | `Version` (`indexStatus: "building" | "ready" | "failed"; packageStatus: "building"`). 승인본·승인 상태는 그대로 | 403(C가 아님), 404, 409 `INVALID_STATE`(`packageStatus`가 `failed`가 아님) | SPEC-13 |

| API-26 | `POST /api/cases/:caseId/files/:fileId/retry` | A | - | `File` | 409 | SPEC-01 |
| API-27 | `POST /api/cases/:caseId/versions/:version/index/retry` | C | - | `Version` | 409 | SPEC-14 |

## 검색 경계와 병렬 개발 계약

- 승인본 및 C 답변 완료는 즉시 버전을 만들고 색인·패키지는 독립 처리한다. 새 색인 준비 중/실패 시 직전 ready 버전만 검색하고 Answer.version(실제)과 latestVersion(최신)을 표시한다. 초기 ready 색인이 없으면 failed(index_building/index_failed), 문의 불가.
- 검색 도구 호출 상한은 초안 3회/질문(재시도 포함), 근거 없음 확인 시 즉시 unknown. 범위 밖은 검색 생략. 상한까지 근거가 없으면 unknown, 통신/시간 오류는 failed. API와 08 SPEC에서 같은 수치 사용. 제안 시간 제한: Qwen 30초, Agent 전체 45초, 색인 120초, 일시적 오류 재시도 1회(상한 내). 
- A 자료/초안, B 질문/문의 초안, C 승인본 색인/패키지 실패에 각각 다시 하기. 동일 승인된 reviewId 재전송은 HTTP 200 및 그 reviewId의 기존 Version 반환, 다른/오래된 reviewId는 409. 문의 완료 재전송은 첫 결과 반환. 문의는 unknown answerId에 한해 하나만 등록. 문의 초안 실패 시 등록하지 않는다.
- API-05는 수집 종료·처리 등록 후 즉시 processing 및 File[]를 반환한다. API-04로 queued/processing이 끝날 때까지 polling하고 API-08을 조회한다. File.status=failed는 error 표시/API-26 재시도, Draft.botStatus=failed는 botReason 표시/API-07 재시도, running은 만드는 중. 실패 파일이 남으면 완료 처리하지 않고 오류와 재시도를 제공한다. 초안 생성 작업 중 미생성 404는 생성 대기로 재조회.
- 외부 호출을 시작한 뒤 실패하면 HTTP 200으로 실패 결과를 반환하고 답·trace를 보존한다(API-16 Answer.status=failed, API-17 InquiryFailure.status=failed 및 문의 미등록; 비동기 자료·초안·색인·패키지는 해당 작업 상태에 실패 표시). 503 AI_UNAVAILABLE은 시작 전 필수 설정 누락만, API-19에는 503 없음.
- 승인 전 B의 API-06(version=N), API-15, API-18, API-21은 403 NOT_APPROVED.
- API-11의 422 본문은 `{error: {code: "MISSING_ITEMS", message: string}, items: string[]}`이다.
- OpenAPI: [openapi.json](openapi.json). 응답 examples를 화면 mock으로 사용한다. 버전 표시와 오류 분기 동일. 

## 자료형

```ts
type Role = "A" | "C" | "B";
type Case = { id: string; title: string; status: "collecting" | "processing" | "draft" | "pending" | "approved"; collectionClosed: boolean; latestVersion: number | null; searchableVersion: number | null; members: { A: string; C: string; B: string } };
type File = { id: string; name: string; type: string; stage: "uploaded" | "masked" | "indexed" | "extracted"; status: "queued" | "processing" | "done" | "failed"; error?: string };
type KnowledgeItem = {
  key: string;            // 고정 양식 키(customer, po_number, spec, quantity, delivery_date, delivery_site, unit_cost, open_issues) 또는 C 답변으로 추가된 키
  label: string;
  value: string | null;
  date: string | null;    // YYYY-MM-DD
  source: { kind: "file" | "A" | "C"; file?: string; locator?: string };
  previousValue: string | null;
  reason: string | null;  // 변경 이유
  id: string;
  isLatest: boolean;      // 최신 후보
  confirmedByA: boolean;  // A가 최신본으로 확인함
};
type DraftItem = { key: string; label: string; value: string | null; source: KnowledgeItem["source"] | null; state: "filled" | "empty" | "unknown"; fileValue?: string | null; candidates?: KnowledgeItem[] };  // fileValue: A 값과 다른 자료 값, candidates: 최신 후보 확인용
type Question = { id: string; itemKey: string; text: string; state: "resolved" | "open" | "answered" | "unknown" };
type Draft = { botStatus: "ok" | "failed" | "running"; botReason?: "timeout" | "error"; status: "draft" | "pending" | "approved"; reviewId: string | null; items: DraftItem[]; markdown: string; questions: Question[]; rejectReason?: string; basedOnVersion: number | null; canSubmit: boolean; missingItems: string[] };
type Version = { version: number; approvedAt: string; cause: "approval" | "inquiry"; markdown: string; items: DraftItem[]; indexStatus: "building" | "ready" | "failed"; packageStatus: "building" | "ready" | "failed"; packageError?: string; indexError?: string; indexBuildMs?: number; packageUrl: string | null };
type Evidence = { id: string; date?: string; sourceKind: "file" | "A" | "C"; itemKey?: string; file?: string; locator?: string; snippet: string };
type Answer = {
  id: string;
  status: "ok" | "unknown" | "out_of_scope" | "failed";
  text: string | null;
  evidence: Evidence[];
  version: number;
  latestVersion: number;
  reason?: "timeout" | "error" | "index_building" | "index_failed";
  trace: { requestTraceId: string; langsmithRunId?: string; autorag: { called: boolean; ok: boolean; query: string; ms: number; hits: number; toolCalls: number; evidenceIds: string[] }; qwen: { called: boolean; model: string; ms: number }; fallback?: string };  // fallback: Agent 대신 다른 검색을 썼을 때 그 경로 이름
};
type Inquiry = { id: string; question: string; draft: string; answerId: string; status: "open" | "answered"; answer?: string; answeredAt?: string; version?: number };  // draft: Qwen이 채운 문의 초안
type InquiryFailure = { status: "failed"; reason: "timeout" | "error"; trace: Answer["trace"] };
```

- `Answer.trace`는 시연 화면에서 AutoRAG Agent 호출과 Qwen 호출을 보여 주는 데 씀. `autorag.query`에는 실제 AutoRAG Agent에 전달한 검색어를 넣고, `evidence`에는 답변에 연결한 실제 근거를 넣음(화면에서 질문을 검색어로 추정하지 않음). 키·프롬프트 원문은 넣지 않음. requestTraceId는 TBL-13과 동일, langsmithRunId는 없으면 생략. TBL-07 trace_json에 가린 검색어만 저장한다.

- CN-03b: Evidence.sourceKind는 KnowledgeItem.source.kind와 동일한 실제 출처 종류를 반환한다(file/A/C). A가 작성한 정기 점검 답변은 승인본 v1에서 B의 답 근거로 ‘A 작성’ 라벨을 표시하며 C 답변과 구분한다.
