# 데이터 (오늘 범위)

> 상태: 초안(체크포인트 전)

상태: 초안(2026-12-10). 저장 방식(SQLite 또는 JSON 파일)은 서버 작업자가 정함. 표 구조와 이름만 맞춤. 근거: [API 계약](../06-api/api.md).

| ID | 테이블 | 주요 열 | 메모 |
| --- | --- | --- | --- |
| TBL-01 | cases | id, title, status(collecting·processing·draft·pending·approved), collection_closed, latest_version, member_a, member_c, member_b | 시연 건 `case-1` 하나 |
| TBL-02 | files | id, case_id, name, type, stage(uploaded·masked·indexed·extracted), status(queued·processing·done·failed), error, masked_text_path | 색인 성공 뒤 원본 삭제, 가린 텍스트만 둠 |
| TBL-03 | knowledge_items | id, case_id, version(작업본 0, 승인본 N), key, label, value, date, source_kind(file·A·C), source_file, source_locator, previous_value, reason, is_latest, confirmed_by_a | 승인 때 version 0 행을 N으로 복사 |
| TBL-04 | drafts | case_id, status, items_json, markdown, reject_reason, based_on_version, updated_at | 작업본, 건당 1행 |
| TBL-04b | reviews | id, case_id, items_json, markdown, requested_at, result(pending·approved·rejected), reason | 승인 요청 때 고정한 검토 버전. 가장 최근 것만 승인 가능 |
| TBL-05 | questions | id, case_id, item_key, text, state(open·answered·unknown), answer | 알파봇 보완 질문 |
| TBL-06 | versions | case_id, version, cause(approval·inquiry), source_id(review 또는 inquiry ID, 중복 방지 키), approved_at, items_json, markdown, package_status(building·ready·failed), package_path | 승인본. 추가만 함 |
| TBL-07 | answers | id, case_id, version, question, status(ok·unknown·failed), text, evidence_json, trace_json, created_at | 베타봇 답 기록 |
| TBL-08 | inquiries | id, case_id, answer_id, question, draft, status(open·answered), answer, answered_at, version | 받는 사람은 언제나 C |
| TBL-09 | notifications | id, case_id, role(B), type(knowledge_updated), version, read | 앱 안 알림 |
| TBL-10 | audit_logs | id, case_id, at, role, action(edit_item·submit·approve·reject·answer_inquiry), target_id | 본문·답 내용·키는 넣지 않음 |

```mermaid
erDiagram
  cases ||--o{ files : has
  cases ||--o{ knowledge_items : has
  cases ||--|| drafts : has
  cases ||--o{ reviews : has
  reviews ||--o| versions : becomes
  cases ||--o{ audit_logs : has
  cases ||--o{ questions : has
  cases ||--o{ versions : has
  cases ||--o{ answers : has
  answers ||--o| inquiries : raises
  versions ||--o{ notifications : announces
```

- 규칙: versions는 추가만 함(고치거나 지우지 않음). source_id가 같은 행은 두 번 만들지 않음(승인·답변 완료 중복 방지). B의 조회·검색은 versions의 최신 행과 knowledge_items의 같은 version만 씀.
- AutoRAG Agent 색인: 승인본이 생길 때마다 그 버전의 인수인계서·지식 표·가린 자료 텍스트로 색인을 새로 만들거나 갱신함(색인 위치는 서버 작업자가 정함).
