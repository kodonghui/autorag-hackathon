# 데이터 (오늘 범위)

상태: 초안(2026-12-10). 저장 방식(SQLite 또는 JSON 파일)은 서버 작업자가 정함. 표 구조와 이름만 맞춤. 근거: [API 계약](../06-api/api.md).

| ID | 테이블 | 주요 열 | 메모 |
| --- | --- | --- | --- |
| TBL-01 | cases | id, title, status(draft·pending·approved), latest_version, member_a, member_c, member_b | 시연 건 `case-1` 하나 |
| TBL-02 | files | id, case_id, name, type, status(queued·processing·done·failed), error, masked_text_path | 원문 대신 가린 텍스트 경로를 둠 |
| TBL-03 | knowledge_items | id, case_id, version(작업본 0, 승인본 N), key, label, value, date, source_kind(file·A·C), source_file, source_locator, previous_value, reason, is_latest | 승인 때 version 0 행을 N으로 복사 |
| TBL-04 | drafts | case_id, status, items_json, markdown, reject_reason, based_on_version, updated_at | 작업본, 건당 1행 |
| TBL-05 | questions | id, case_id, item_key, text, state(open·answered·unknown), answer | 알파봇 보완 질문 |
| TBL-06 | versions | case_id, version, cause(approval·inquiry), approved_at, items_json, markdown, package_path | 승인본, 고친 적 없음 |
| TBL-07 | answers | id, case_id, version, question, status(ok·unknown·failed), text, evidence_json, trace_json, created_at | 베타봇 답 기록 |
| TBL-08 | inquiries | id, case_id, answer_id, question, status(open·answered), answer, answered_at, version | 받는 사람은 언제나 C |
| TBL-09 | notifications | id, case_id, role(B), type(knowledge_updated), version, read | 앱 안 알림 |

```mermaid
erDiagram
  cases ||--o{ files : has
  cases ||--o{ knowledge_items : has
  cases ||--|| drafts : has
  cases ||--o{ questions : has
  cases ||--o{ versions : has
  cases ||--o{ answers : has
  answers ||--o| inquiries : raises
  versions ||--o{ notifications : announces
```

- 규칙: versions는 추가만 함(고치거나 지우지 않음). B의 조회·검색은 versions의 최신 행과 knowledge_items의 같은 version만 씀.
- AutoRAG Agent 색인: 승인본이 생길 때마다 그 버전의 인수인계서·지식 표·가린 자료 텍스트로 색인을 새로 만들거나 갱신함(색인 위치는 서버 작업자가 정함).
