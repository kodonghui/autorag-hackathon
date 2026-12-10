# API 계약 (오늘 범위)

상태: 초안(2026-12-10). 서버·화면 작업자가 같이 맞추는 기준. 바꿀 때는 이 문서를 먼저 고치고 두 작업자에게 알림. 근거: [기능 명세](../04-functional-spec/spec.md).

## 공통

- 기준 주소 `/api`, JSON(UTF-8). 내려받기만 zip.
- 역할: 모든 요청에 `X-Role: A | C | B` 헤더. 빠지면 400, 허용되지 않은 역할이면 403.
- 오류 형식: `{"error": {"code": "LOCKED", "message": "승인 대기 중에는 고칠 수 없습니다"}}`
- 오류 코드: `BAD_REQUEST`(400), `FORBIDDEN_ROLE`(403), `NOT_FOUND`(404), `LOCKED`·`INVALID_STATE`(409), `UNSUPPORTED_TYPE`(415), `MISSING_ITEMS`(422).
- 외부 호출 결과 `status`: `ok`(근거 있음) · `unknown`(근거 없음) · `failed`(시간 초과·호출 오류, `reason` 포함).
- 시연 건 ID는 서버가 시작할 때 하나 만듦: `case-1`.

## 목록

| ID | 메서드·경로 | 역할 | 요청 | 응답(200) | 오류 | SPEC |
| --- | --- | --- | --- | --- | --- | --- |
| API-01 | `GET /api/health` | 모두 | - | `{ok, qwen: "ok"\|"failed", autorag: "ok"\|"failed"}` | - | SPEC-14 |
| API-02 | `GET /api/cases/:caseId` | 모두 | - | `Case` | 404 | 공통 |
| API-03 | `POST /api/cases/:caseId/files` | A | multipart `files[]` | `{accepted: File[], rejected: [{name, reason}]}` | 409 `LOCKED` | SPEC-01 |
| API-04 | `GET /api/cases/:caseId/files` | A·C | - | `File[]` | - | SPEC-01 |
| API-05 | `POST /api/cases/:caseId/extract` | A | - | `{status: "ok"\|"failed", done, failed, knowledge: KnowledgeItem[]}` (가리기 → 추출 → 최신 후보) | 409 | SPEC-02, SPEC-03 |
| API-06 | `GET /api/cases/:caseId/knowledge?version=work\|N` | A·C(work), 모두(N) | - | `KnowledgeItem[]` | 404 | SPEC-03, SPEC-09 |
| API-07 | `POST /api/cases/:caseId/draft` | A | - | `Draft` (알파봇 초안 + 보완 질문 생성) | 409 | SPEC-04, SPEC-05 |
| API-08 | `GET /api/cases/:caseId/draft` | A·C | - | `Draft` | 404 | SPEC-04 |
| API-09 | `PATCH /api/cases/:caseId/draft/items/:key` | A | `{value}` | `Draft` (출처 'A 작성') | 409 `LOCKED` | SPEC-06 |
| API-10 | `POST /api/cases/:caseId/questions/:questionId/answer` | A | `{answer}` 또는 `{unknown: true}` | `Draft` | 404, 409 | SPEC-05 |
| API-11 | `POST /api/cases/:caseId/submit` | A | - | `Draft` (`status: "pending"`) | 422 `MISSING_ITEMS` + `items: [key]`, 409 | SPEC-07 |
| API-12 | `POST /api/cases/:caseId/approve` | C | - | `Version` | 403, 409 | SPEC-08 |
| API-13 | `POST /api/cases/:caseId/reject` | C | `{reason}` | `Draft` (`status: "draft"`, `rejectReason`) | 400, 403, 409 | SPEC-08 |
| API-14 | `GET /api/cases/:caseId/versions/latest` | 모두 | - | `Version` | 404 | SPEC-09 |
| API-15 | `GET /api/cases/:caseId/versions` | 모두 | - | `[{version, approvedAt, cause}]` | - | SPEC-09 |
| API-16 | `POST /api/cases/:caseId/ask` | B | `{question}` | `Answer` | 404(승인본 없음) | SPEC-10, SPEC-14 |
| API-17 | `POST /api/cases/:caseId/inquiries` | B | `{question, answerId}` | `Inquiry` (같은 질문의 `open` 문의가 있으면 그것) | 400 | SPEC-11 |
| API-18 | `GET /api/cases/:caseId/inquiries?status=open\|answered` | C·B | - | `Inquiry[]` | - | SPEC-11 |
| API-19 | `POST /api/cases/:caseId/inquiries/:inquiryId/answer` | C | `{answer, itemKey?}` | `{inquiry: Inquiry, version: Version}` (답변 완료 = 승인, 새 버전) | 400, 403, 409 | SPEC-12 |
| API-20 | `GET /api/cases/:caseId/package?version=N` | B·C | - | zip (`handover-v{N}.zip`, 7개 파일) | 404 | SPEC-13 |
| API-21 | `GET /api/cases/:caseId/notifications` | B | - | `[{id, type: "knowledge_updated", version, read}]` | - | SPEC-15 |
| API-22 | `POST /api/cases/:caseId/notifications/:id/read` | B | - | `{ok: true}` | 404 | SPEC-15 |

## 자료형

```ts
type Role = "A" | "C" | "B";
type Case = { id: string; title: string; status: "draft" | "pending" | "approved"; latestVersion: number | null; members: { A: string; C: string; B: string } };
type File = { id: string; name: string; type: string; status: "queued" | "processing" | "done" | "failed"; error?: string };
type KnowledgeItem = {
  key: string;            // 고정 양식 키(customer, po_number, spec, quantity, delivery_date, delivery_site, unit_cost, open_issues) 또는 C 답변으로 추가된 키
  label: string;
  value: string | null;
  date: string | null;    // YYYY-MM-DD
  source: { kind: "file" | "A" | "C"; file?: string; locator?: string };
  previousValue: string | null;
  reason: string | null;  // 변경 이유
  isLatest: boolean;      // 최신 후보
};
type DraftItem = { key: string; label: string; value: string | null; source: KnowledgeItem["source"] | null; state: "filled" | "empty" | "needs_check" };
type Question = { id: string; itemKey: string; text: string; state: "open" | "answered" | "unknown" };
type Draft = { status: "draft" | "pending" | "approved"; items: DraftItem[]; markdown: string; questions: Question[]; rejectReason?: string; basedOnVersion: number | null };
type Version = { version: number; approvedAt: string; cause: "approval" | "inquiry"; markdown: string; items: DraftItem[]; packageUrl: string };
type Evidence = { itemKey?: string; file?: string; locator?: string; snippet: string };
type Answer = {
  id: string;
  status: "ok" | "unknown" | "failed";
  text: string | null;
  evidence: Evidence[];
  version: number;
  reason?: "timeout" | "error";
  trace: { autorag: { called: true; query: string; ms: number; hits: number }; qwen: { called: boolean; model: string; ms: number } };
};
type Inquiry = { id: string; question: string; answerId: string; status: "open" | "answered"; answer?: string; answeredAt?: string; version?: number };
```

- `Answer.trace`는 시연 화면에서 AutoRAG Agent 호출과 Qwen 호출을 보여 주는 데 씀. `autorag.query`에는 실제 AutoRAG Agent에 전달한 검색어를 넣고, `evidence`에는 답변에 연결한 실제 근거를 넣음(화면에서 질문을 검색어로 추정하지 않음). 키·프롬프트 원문은 넣지 않음.
