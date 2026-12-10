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
