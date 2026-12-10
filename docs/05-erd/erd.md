# ERD (오늘 범위)

> 상태: 초안(체크포인트 전)

상태: 초안 2판(2026-12-10 14:5x KST). 1판(같은 날, TBL-01~10)을 LangGraph 변경([DEC-009](../decisions.md)·[DEC-014](../decisions.md)·[DEC-015](../decisions.md)·[DEC-017](../decisions.md)·[DEC-018](../decisions.md))에 맞춰 고침. 이 저장소 순서로는 새 06 ERD임([단계 순서](../ORDER.md)). 입력: [요구사항](../02-prd/requirements.md) REQ-001~032, [도메인](../01-domain/domain.md) CTX·TERM(스텝 4~9는 다른 작업자가 그리는 중이라 애그리거트 규칙은 2판 기준), [기능 명세 초안](../04-functional-spec/spec.md) SPEC-01~18, [변경 기록](../changes/2026-12-10-langgraph.md). API: [API 계약](../06-api/api.md).

- 저장소: SQLite 파일 하나(서버 컨테이너 볼륨). 아래 DDL은 SQLite 문법. 서버 작업자가 JSON 파일로 바꾸더라도 테이블·열 이름과 규칙은 이 문서를 따름.
- 모든 테이블에 `case_id`를 둠(REQ-028). 시연 건은 `case-1` 하나(PJ-018, [DEC-003](../decisions.md)).
- 시각은 ISO 8601 문자열(`2026-12-10T14:50:00+09:00`), 날짜는 `YYYY-MM-DD`.
- 키·프롬프트 원문·가리기 전 원문은 어느 테이블에도 넣지 않음(POL-DEV-06, REQ-005·027).
- LangGraph 그래프 상태는 요청마다 메모리에서 쓰고 체크포인터를 저장하지 않음. 그래서 그래프 상태 테이블은 없음. 저장하기로 바뀌면 이 단계를 다시 엶.

## 1판에서 바뀐 것

| ID | 바뀐 것 | 이유 |
| --- | --- | --- |
| TBL-03 knowledge_items | `author_role`(A·C·system) 추가, `version` 뜻 그대로(작업본 0, 승인본 N) | 지식 표 행에 작성자 열 요청. REQ-009·020 |
| TBL-05 questions | `state`에 `resolved`(알파봇이 자료에서 근거 찾음) 추가, `evidence_json` 추가 | [DEC-006](../decisions.md) '근거 찾음'과 'A에게 넘겨짐'을 나눔. 알파봇도 AutoRAG Agent를 씀([DEC-017](../decisions.md)) |
| TBL-06 versions | `package_status`·`package_path`를 TBL-12로 옮김. `index_id` 추가 | 패키지 다시 만들기 횟수·실패 사유를 따로 남김. 승인본 버전마다 색인([DEC-018](../decisions.md)) |
| TBL-07 answers | 추적 열 추가: `graph_path_json`, `langsmith_run_id`, `index_id`, `fallback`, `reason`, 상태에 `out_of_scope` | REQ-026·031·032 |
| TBL-11 rag_indexes | 새 테이블 | 작업본 색인(알파봇)과 승인본 버전별 색인(베타봇)을 나눔([DEC-017](../decisions.md)·[DEC-018](../decisions.md)) |
| TBL-12 packages | 새 테이블 | 승인본 버전별 패키지와 다시 만들기(SPEC-13) |
| TBL-13 ai_calls | 새 테이블 | Qwen·AutoRAG Agent 호출 기록(모델, 토큰, 시간, 결과, LangSmith 실행 ID). REQ-026·032 |

## 테이블 목록

| ID | 테이블 | 컨텍스트 | 용어 | 주요 열 | SPEC |
| --- | --- | --- | --- | --- | --- |
| TBL-01 | cases | 공통 | TERM-001 | id, title, status, collection_closed, latest_version, work_index_id, member_a·c·b | 공통 |
| TBL-02 | files | CTX-004 | TERM-002, TERM-003 | id, case_id, name, type, stage, status, error, masked_text_path | SPEC-01, SPEC-02 |
| TBL-03 | knowledge_items | CTX-005 | TERM-004, TERM-005, TERM-006, TERM-026 | id, case_id, version, key, label, value, decided_date, source_kind, source_file, source_locator, previous_value, reason, author_role, is_latest, confirmed_by_a | SPEC-03, SPEC-06, SPEC-09, SPEC-12 |
| TBL-04 | drafts | CTX-003 | TERM-008, TERM-011 | case_id, status, items_json, markdown, reject_reason, based_on_version, review_id, updated_at | SPEC-04, SPEC-06, SPEC-07 |
| TBL-04b | reviews | CTX-003 | TERM-013, TERM-014, TERM-023 | id, case_id, items_json, markdown, requested_at, result, reason | SPEC-07, SPEC-08 |
| TBL-05 | questions | CTX-003 | TERM-009, TERM-010 | id, case_id, item_key, text, state, answer, evidence_json | SPEC-05 |
| TBL-06 | versions | CTX-005 | TERM-012 | case_id, version, cause, source_id, approved_at, items_json, markdown, index_id | SPEC-08, SPEC-09, SPEC-12 |
| TBL-07 | answers | CTX-006 | TERM-015, TERM-016, TERM-017, TERM-024 | id, case_id, version, index_id, question, status, reason, text, evidence_json, graph_path_json, trace_json, langsmith_run_id, fallback | SPEC-10, SPEC-14 |
| TBL-08 | inquiries | CTX-006 | TERM-018, TERM-019 | id, case_id, answer_id, question, draft, status, answer, item_key, answered_at, version | SPEC-11, SPEC-12 |
| TBL-09 | notifications | CTX-008 | TERM-021 | id, case_id, role, type, version, read | SPEC-15 |
| TBL-10 | audit_logs | 공통([DEC-004](../decisions.md)) | TERM-025 | id, case_id, at, role, action, target_id | SPEC-18 |
| TBL-11 | rag_indexes | CTX-004, CTX-005 | terms: none | id, case_id, scope, version, status, agent_index_ref, build_ms, error | SPEC-01, SPEC-05, SPEC-10, SPEC-12 |
| TBL-12 | packages | CTX-005 | TERM-020 | id, case_id, version, status, path, error, attempt, updated_at | SPEC-08, SPEC-12, SPEC-13 |
| TBL-13 | ai_calls | 공통 | terms: none | id, case_id, graph, node, provider, model, tokens, ms, result, langsmith_run_id, answer_id | SPEC-10, SPEC-14 |

- 테이블이 없는 용어: TERM-007 고정 양식(서버 코드의 상수 8개 키, CTX-002), TERM-022 역할 전환(화면 상태 + `X-Role` 헤더).

```mermaid
erDiagram
  cases ||--o{ files : has
  cases ||--o{ knowledge_items : has
  cases ||--|| drafts : has
  cases ||--o{ reviews : has
  cases ||--o{ questions : has
  cases ||--o{ versions : has
  cases ||--o{ rag_indexes : has
  cases ||--o| rag_indexes : "work_index_id"
  reviews ||--o| versions : "source_id (approval)"
  inquiries ||--o| versions : "source_id (inquiry)"
  versions ||--|| rag_indexes : "index_id"
  versions ||--o{ packages : "attempts"
  versions ||--o{ knowledge_items : "same version"
  versions ||--o{ notifications : announces
  versions ||--o{ answers : "answered from"
  answers ||--o| inquiries : raises
  answers ||--o{ ai_calls : traces
  cases ||--o{ audit_logs : has
```

## 규칙

| 규칙 | 어디서 지킴 | 근거 |
| --- | --- | --- |
| 승인본(versions)은 추가만 함. 고치거나 지우지 않음 | 서버 코드 + `UNIQUE(case_id, version)` | SPEC-09, REQ-012 |
| `source_id`(review ID 또는 inquiry ID)가 같은 승인본은 두 번 만들지 않음. API-12는 동일 승인된 reviewId/건의 cause=approval Version을 먼저 조회해 200으로 기존 Version 반환. 매칭되지 않는 다른/오래된 reviewId는 409. 문의 답변 완료 재전송도 기존 Version 반환 | `UNIQUE(case_id, source_id)` + 승인 트랜잭션에서 기존 버전 조회 후 최신 pending 검증 | REQ-021, REQ-025, SPEC-08 |
| 지식 표 작업본은 `version = 0`, 승인본은 승인 때 작업본 행을 `version = N`으로 복사함. 승인본 행은 고치지 않음 | 서버 코드 | SPEC-09 |
| 베타봇은 최신 ready 승인본의 `index_id`(scope=`approved`)만 검색. 작업본 색인(scope=`work`)은 알파봇만 씀 | 서버 코드 + `CHECK(scope …)` | REQ-028, [DEC-017](../decisions.md) |
| 승인본 버전 하나에 색인 하나. 색인을 새로 만드는 데 걸린 시간을 `build_ms`에 남김 | `UNIQUE(case_id, scope, version)` | [DEC-018](../decisions.md) |
| 승인과 승인본 생성·B 공개는 한 트랜잭션. 색인·패키지는 그 뒤 따로, 실패해도 승인 유지 | 서버 코드 | REQ-012, 도메인 5절 |
| 패키지 다시 만들기는 같은 `(case_id, version)` 행의 `attempt`를 올림. `failed`일 때만 | 서버 코드 + `UNIQUE(case_id, version)` | SPEC-13 |
| 문의는 답 하나에 하나 | 유니크 인덱스 | SPEC-11 |
| 감사 기록에는 역할·시각·동작·대상 ID만. 본문·답 내용·키 없음 | 열이 없음 | REQ-027, SPEC-18 |
| AI 호출 기록에는 가린 텍스트도 넣지 않고 숫자·이름·ID만 | 열이 없음 | POL-DEV-06 |

### 승인본이 쓰는 색인 상태

승인본이 생긴 직후 그 버전 색인은 `building`임. 이때 B가 질문하면 베타봇은 직전 `ready` 승인본 색인을 쓰고 실제 버전과 최신 승인본 버전을 함께 반환함. 이전 ready 색인이 없으면 `failed`(reason `index_building` 또는 `index_failed`)로 응답하며 문의는 권하지 않음. 승인본의 열람·인수인계서 내려받기는 색인과 상관없이 바로 됨.

## 화면과 데이터 연결

| SCR | TBL |
| --- | --- |
| SCR-01 | TBL-01,02,11 |
| SCR-02 | TBL-03,04,05,10 |
| SCR-03 | TBL-04b,06,10 |
| SCR-04 | TBL-08,06,03,10 |
| SCR-05 | TBL-06,09,12 |
| SCR-06 | TBL-07,08,11,13 |
| SCR-07 | TBL-06,11,12 |

모든 조회와 외래 키 참조는 서버에서 case_id 일치를 검사한다. 승인/답변 완료는 건 단위 트랜잭션으로 버전·스냅샷·알림·색인/패키지 대기 행을 함께 만든다. 재시도는 A(자료/작업본), B(질문/문의), C(승인본 색인/패키지)가 수행한다.

## DDL

```sql
-- TBL-01 cases (공통) ← 공통, SPEC-01, SPEC-08 | terms: TERM-001
CREATE TABLE cases (
  id                TEXT PRIMARY KEY,                 -- 'case-1'
  title             TEXT NOT NULL,                    -- 'PJ-018 도래온 연구정보 업무 서버 18차 구축'
  status            TEXT NOT NULL DEFAULT 'collecting'
                    CHECK (status IN ('collecting','processing','draft','pending','approved')),
  collection_closed INTEGER NOT NULL DEFAULT 0 CHECK (collection_closed IN (0,1)),
  latest_version    INTEGER,                          -- 최신 승인본 번호, 없으면 NULL
  work_index_id     TEXT REFERENCES rag_indexes (id) ON DELETE SET NULL,  -- 알파봇용 작업본 색인
  member_a          TEXT NOT NULL,
  member_c          TEXT NOT NULL,
  member_b          TEXT NOT NULL,
  created_at        TEXT NOT NULL
);

-- TBL-02 files (CTX-004) ← SPEC-01, SPEC-02 | terms: TERM-002, TERM-003
CREATE TABLE files (
  id               TEXT PRIMARY KEY,
  case_id          TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  name             TEXT NOT NULL,
  type             TEXT NOT NULL CHECK (type IN ('xlsx','docx','pdf','eml','hwpx','pptx')),
  stage            TEXT NOT NULL DEFAULT 'uploaded'
                   CHECK (stage IN ('uploaded','masked','indexed','extracted')),
  status           TEXT NOT NULL DEFAULT 'queued'
                   CHECK (status IN ('queued','processing','done','failed')),
  error            TEXT,                              -- 실패 사유 한 줄. 원문 없음
  masked_text_path TEXT,                              -- 가린 텍스트 파일. 원본은 색인 성공 뒤 삭제(REQ-006)
  uploaded_at      TEXT NOT NULL
);
CREATE INDEX files_case ON files (case_id);

-- TBL-03 knowledge_items (CTX-005) ← SPEC-03, SPEC-06, SPEC-09, SPEC-12 | terms: TERM-004, TERM-005, TERM-006, TERM-026
CREATE TABLE knowledge_items (
  id             TEXT PRIMARY KEY,
  case_id        TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  version        INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0),  -- 0 = 작업본, N = 승인본 vN
  key            TEXT NOT NULL,                       -- 고정 양식 키 8개 또는 C 답변으로 더한 키(extra_*)
  label          TEXT NOT NULL,
  value          TEXT,
  decided_date   TEXT,                                -- 결정 날짜 YYYY-MM-DD. 업로드 시각·업무 날짜 아님(TERM-026)
  source_kind    TEXT NOT NULL CHECK (source_kind IN ('file','A','C')),
  source_file    TEXT,                                -- source_kind='file'일 때 파일 이름
  source_locator TEXT,                                -- 시트·쪽·문단 위치
  previous_value TEXT,
  reason         TEXT,                                -- 변경 이유
  author_role    TEXT NOT NULL CHECK (author_role IN ('system','A','C')),  -- system = 추출(Qwen)
  is_latest      INTEGER NOT NULL DEFAULT 0 CHECK (is_latest IN (0,1)),     -- 최신본 후보
  confirmed_by_a INTEGER NOT NULL DEFAULT 0 CHECK (confirmed_by_a IN (0,1)),
  created_at     TEXT NOT NULL,
  CHECK (source_kind <> 'file' OR source_file IS NOT NULL)
);
CREATE INDEX knowledge_case_version ON knowledge_items (case_id, version, key);

-- TBL-04 drafts (CTX-003) ← SPEC-04, SPEC-06, SPEC-07 | terms: TERM-008, TERM-011
CREATE TABLE drafts (
  case_id          TEXT PRIMARY KEY REFERENCES cases (id) ON DELETE CASCADE,  -- 건당 1행
  status           TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','pending','approved')),
  items_json       TEXT NOT NULL,                     -- DraftItem[]
  markdown         TEXT NOT NULL,
  reject_reason    TEXT,
  based_on_version INTEGER,
  review_id        TEXT REFERENCES reviews (id),      -- pending일 때 가장 최근 검토 버전
  bot_status       TEXT NOT NULL DEFAULT 'ok' CHECK (bot_status IN ('ok','failed','running')),  -- 알파봇 그래프 결과
  bot_reason       TEXT CHECK (bot_reason IN ('timeout','error')),
  updated_at       TEXT NOT NULL
);

-- TBL-04b reviews (CTX-003) ← SPEC-07, SPEC-08 | terms: TERM-013, TERM-014, TERM-023
CREATE TABLE reviews (
  id           TEXT PRIMARY KEY,
  case_id      TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  items_json   TEXT NOT NULL,                         -- 승인 요청 때 고정
  markdown     TEXT NOT NULL,
  requested_at TEXT NOT NULL,
  result       TEXT NOT NULL DEFAULT 'pending' CHECK (result IN ('pending','approved','rejected')),
  reason       TEXT,                                  -- 반려 사유
  decided_at   TEXT,
  CHECK (result <> 'rejected' OR reason IS NOT NULL)
);
CREATE INDEX reviews_case ON reviews (case_id, requested_at);

-- TBL-05 questions (CTX-003) ← SPEC-05 | terms: TERM-009, TERM-010
CREATE TABLE questions (
  id            TEXT PRIMARY KEY,
  case_id       TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  item_key      TEXT NOT NULL,
  text          TEXT NOT NULL,
  state         TEXT NOT NULL DEFAULT 'open'
                CHECK (state IN ('resolved','open','answered','unknown')),  -- resolved = 알파봇이 근거 찾음, open = A에게 넘겨짐
  evidence_json TEXT,                                 -- resolved일 때 찾은 근거(Evidence[])
  answer        TEXT,
  created_at    TEXT NOT NULL,
  answered_at   TEXT
);
CREATE INDEX questions_case ON questions (case_id, state);

-- TBL-06 versions (CTX-005) ← SPEC-08, SPEC-09, SPEC-12 | terms: TERM-012
CREATE TABLE versions (
  case_id     TEXT NOT NULL REFERENCES cases (id) ON DELETE RESTRICT,
  version     INTEGER NOT NULL CHECK (version >= 1),
  cause       TEXT NOT NULL CHECK (cause IN ('approval','inquiry')),
  source_id   TEXT NOT NULL,                          -- review ID 또는 inquiry ID(중복 방지 키)
  approved_at TEXT NOT NULL,
  approved_by TEXT NOT NULL DEFAULT 'C' CHECK (approved_by = 'C'),
  items_json  TEXT NOT NULL,
  markdown    TEXT NOT NULL,
  index_id    TEXT REFERENCES rag_indexes (id),       -- 이 버전 전용 승인본 색인
  PRIMARY KEY (case_id, version),
  UNIQUE (case_id, source_id)                         -- 같은 승인·답변 완료로 두 번 만들지 않음(REQ-021)
);

-- TBL-07 answers (CTX-006) ← SPEC-10, SPEC-14 | terms: TERM-015, TERM-016, TERM-017, TERM-024
CREATE TABLE answers (
  id               TEXT PRIMARY KEY,
  case_id          TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  version          INTEGER NOT NULL,                  -- 답에 쓴 승인본 버전
  latest_version   INTEGER NOT NULL,                  -- 요청 당시 최신 승인본
  index_id         TEXT REFERENCES rag_indexes (id),  -- 검색한 색인
  question         TEXT NOT NULL,                     -- 가린 질문
  status           TEXT NOT NULL CHECK (status IN ('ok','unknown','out_of_scope','failed')),
  reason           TEXT CHECK (reason IN ('timeout','error','index_building','index_failed')),  -- failed일 때만
  text             TEXT,
  evidence_json    TEXT NOT NULL DEFAULT '[]',        -- Evidence[]
  graph_path_json  TEXT NOT NULL DEFAULT '[]',        -- 지난 LangGraph 노드 이름 순서
  trace_json       TEXT,                             -- Answer.trace JSON: 가린 검색어, 호출 결과·소요 시간·ID만; 키·원문 없음
  langsmith_run_id TEXT,                              -- 추적이 꺼져 있으면 NULL
  fallback         TEXT,                              -- Agent 대신 다른 검색을 쓴 경로 이름(REQ-026)
  created_at       TEXT NOT NULL,
  FOREIGN KEY (case_id, version) REFERENCES versions (case_id, version),
  CHECK (status <> 'failed' OR reason IS NOT NULL)
);
CREATE INDEX answers_case ON answers (case_id, created_at);

-- TBL-08 inquiries (CTX-006) ← SPEC-11, SPEC-12 | terms: TERM-018, TERM-019
CREATE TABLE inquiries (
  id          TEXT PRIMARY KEY,
  case_id     TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  answer_id   TEXT NOT NULL REFERENCES answers (id),  -- status='unknown'인 답만(DEC-012, 서버 검사)
  question    TEXT NOT NULL,
  draft       TEXT NOT NULL,                          -- Qwen이 채운 문의 초안
  recipient   TEXT NOT NULL DEFAULT 'C' CHECK (recipient = 'C'),  -- REQ-019
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered')),
  answer      TEXT,
  item_key    TEXT,                                   -- 기존 항목을 바꾸면 그 키, 새 질문이면 NULL
  answered_at TEXT,
  version     INTEGER,                                -- 답변 완료로 생긴 승인본
  created_at  TEXT NOT NULL,
  CHECK (status <> 'answered' OR (answer IS NOT NULL AND version IS NOT NULL))
);
CREATE UNIQUE INDEX inquiries_one_open ON inquiries (answer_id);

-- TBL-09 notifications (CTX-008) ← SPEC-15 | terms: TERM-021
CREATE TABLE notifications (
  id         TEXT PRIMARY KEY,
  case_id    TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  role       TEXT NOT NULL DEFAULT 'B' CHECK (role = 'B'),
  type       TEXT NOT NULL DEFAULT 'knowledge_updated' CHECK (type = 'knowledge_updated'),
  version    INTEGER NOT NULL,
  read       INTEGER NOT NULL DEFAULT 0 CHECK (read IN (0,1)),
  created_at TEXT NOT NULL,
  UNIQUE (case_id, version)                           -- 버전마다 표시 하나
);

-- TBL-10 audit_logs (공통, DEC-004) ← SPEC-18 | terms: TERM-025
CREATE TABLE audit_logs (
  id        TEXT PRIMARY KEY,
  case_id   TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  at        TEXT NOT NULL,
  role      TEXT NOT NULL CHECK (role IN ('A','C','B')),
  action    TEXT NOT NULL CHECK (action IN ('edit_item','submit','approve','reject','answer_inquiry','retry_package')),
  target_id TEXT NOT NULL                             -- 항목 키, review ID, inquiry ID, 버전 번호. 본문 없음
);
CREATE INDEX audit_case ON audit_logs (case_id, at);

-- TBL-11 rag_indexes (CTX-004, CTX-005) ← SPEC-01, SPEC-05, SPEC-10, SPEC-12 | terms: none
CREATE TABLE rag_indexes (
  id              TEXT PRIMARY KEY,                   -- 'case-1:work', 'case-1:v1'
  case_id         TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  scope           TEXT NOT NULL CHECK (scope IN ('work','approved')),  -- work = 알파봇, approved = 베타봇
  version         INTEGER NOT NULL DEFAULT 0,         -- work는 0, approved는 승인본 번호
  status          TEXT NOT NULL DEFAULT 'building' CHECK (status IN ('building','ready','failed')),
  agent_index_ref TEXT NOT NULL,                      -- AutoRAG Agent 쪽 색인 이름·폴더(키 아님)
  doc_count       INTEGER,
  attempt         INTEGER NOT NULL DEFAULT 1,
  build_ms        INTEGER,                            -- 만드는 데 걸린 시간(DEC-018 측정)
  error           TEXT,
  created_at      TEXT NOT NULL,
  ready_at        TEXT,
  UNIQUE (case_id, scope, version),
  CHECK ((scope = 'work' AND version = 0) OR (scope = 'approved' AND version >= 1))
);

-- TBL-12 packages (CTX-005) ← SPEC-08, SPEC-12, SPEC-13 | terms: TERM-020
CREATE TABLE packages (
  id         TEXT PRIMARY KEY,                        -- 'case-1:v1'
  case_id    TEXT NOT NULL,
  version    INTEGER NOT NULL,
  status     TEXT NOT NULL DEFAULT 'building' CHECK (status IN ('building','ready','failed')),
  path       TEXT,                                    -- handover-v{N}.zip, ready일 때만
  error      TEXT,                                    -- 실패 사유 한 줄 요약. 키·원문 없음
  attempt    INTEGER NOT NULL DEFAULT 1 CHECK (attempt >= 1),  -- 다시 만들기마다 +1
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (case_id, version) REFERENCES versions (case_id, version),
  UNIQUE (case_id, version),
  CHECK (status <> 'ready' OR path IS NOT NULL)
);

-- TBL-13 ai_calls (공통) ← SPEC-10, SPEC-14 | terms: none
CREATE TABLE ai_calls (
  id               TEXT PRIMARY KEY,
  case_id          TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
  request_trace_id TEXT NOT NULL,                     -- 응답 trace.requestTraceId와 같음
  graph            TEXT NOT NULL CHECK (graph IN ('alpha','beta','extract','inquiry_draft')),
  node             TEXT NOT NULL,                     -- LangGraph 노드 이름
  provider         TEXT NOT NULL CHECK (provider IN ('qwen','autorag_agent')),
  model            TEXT,                              -- 'qwen3.7-plus' 등
  prompt_version   TEXT,
  tool_name        TEXT,                              -- 도구 호출이면 도구 이름
  input_tokens     INTEGER,
  output_tokens    INTEGER,
  cached_tokens    INTEGER,
  ms_first_token   INTEGER,
  ms_total         INTEGER NOT NULL,
  result           TEXT NOT NULL CHECK (result IN ('ok','timeout','error','limit')),
  stop_reason      TEXT,
  retry            INTEGER NOT NULL DEFAULT 0 CHECK (retry IN (0,1)),  -- 재시도 1회(SPEC-14)
  answer_id        TEXT REFERENCES answers (id),
  langsmith_run_id TEXT,
  created_at       TEXT NOT NULL
);
CREATE INDEX ai_calls_case ON ai_calls (case_id, created_at);
```

## 시연 건 PJ-018 예시 행(mock 공통)

API의 mock 예시는 아래 값으로 맞춤.

| 테이블 | 예시 |
| --- | --- |
| cases | `case-1`, 'PJ-018 도래온 연구정보 업무 서버 18차 구축', `approved`, latest_version 2 |
| knowledge_items | quantity, v0·v1: value '6', decided_date 2026-04-05, source file '변경협의_v1.docx', previous_value '5', reason '고객의 추가 업무 노드 요청으로 장비 한 식 증설', author_role `system` |
| knowledge_items | extra_next_inspection, v0·v1(및 v2 보존): value '2027-01-15 정기 점검, 담당 C', source_kind `A`, author_role `A` (A의 답변) |
| knowledge_items | extra_maintenance_contract, v1: value '모름'(추가 정보, 미확인), source_kind `A`; v2: C가 확인한 계약 체결 여부, source_kind `C`, author_role `C`, previous_value '모름' |
| questions | extra_next_inspection `open` → `answered`(A가 정기 점검 날짜·담당 답변), extra_maintenance_contract `open` → `unknown`(A 모름), po_number `resolved`(발주서 PJ-018-PO) |
| answers | answer-2, v1: question '유지보수 계약 체결 여부', status `unknown`; v2 재질문: status `ok`, C 답변 근거 |
| inquiries | inquiry-1, answer_id answer-2, question '유지보수 계약 체결 여부', recipient C, `open` → `answered`, version 2 |
| versions | v1 cause=approval source_id=review-1, v2 cause=inquiry source_id=inquiry-1; API-12의 review-1 재전송은 v1 반환 |
| rag_indexes | `case-1:work`(work, 0, ready), `case-1:v1`(approved, 1, ready, build_ms 미측정), `case-1:v2` |
| packages | `case-1:v1` ready, `case-1:v2` failed → 다시 만들기 뒤 attempt 2 |

- `build_ms`·응답 시간 같은 숫자는 실제 측정 전이라 mock에서는 예시 값임. 측정값으로 쓰지 않음.

## 확인

| 확인 | 결과 |
| --- | --- |
| DDL이 빈 SQLite에서 만들어지는지 | 아래 커밋에서 `sqlite3 :memory:`로 실행해 확인(결과는 커밋 메시지·보고에 적음) |
| SPEC-01~18의 데이터가 테이블·열로 이어지는지 | 테이블 목록 SPEC 열. SPEC-16(검증)·SPEC-17(인수인계서 내려받기, TBL-06 markdown)은 새 테이블 없음 |
| ERD 도구와 맞추기 | 이 프로젝트의 06 ERD 사람 보기는 GitHub 문서(`truth: source`). ERD 도구 내보내기 없음 |
