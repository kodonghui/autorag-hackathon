# TASK-I01 / TASK-W07 실제 서비스 통합 검증 — 2026-12-10 KST

## 범위와 환경

- 1920×1080 Chromium, 실제 HTTP client (`?mock=0`), Docker (`compose.dev.yaml`), PJ-018 자료 20개 중 지원 19개 처리 / PNG 1개 명시적 거절.
- Qwen 실제 호출, AutoRAG Librarian Agent 2.16.4 실제 검색, KURE+BM25; Qwen usage proxy는 Unix relay 경유. 키는 환경 변수 통과만 사용. LangSmith 선택 설정 OFF. 모든 시연 단계에서 mock badge 없음.
- 통합 이력: 초기 서버 93871b1 → 624762d (알파 부분 성공/실패 질문 재시도) → d0f636e (Qwen JSON mode) → b3aebbd (Agent wrapper 근거 투영, 공개 version DTO). 화면 6a7d73b. 동일 Docker 데이터 볼륨을 보존하고 실패 단계부터 재검증했다. 처음부터 단일 무중단 실행으로 통과했다고 주장하지 않는다.
- 재현: `web/test/real_walk.py --base http://127.0.0.1:18080 --output <local-path> [--resume-v1 | --resume-v2]`, 승인 완료 사례는 `web/test/real_readonly.py`. Playwright 설치 환경에서 실행하며 원본 영상·스크린샷·ZIP·trace 로그는 로컬에만 보관. 녹화 도구 `record_trace.py`, `compose_demo.py`는 실제 자료에서만 편집한다.

## 실제 결과

| 검증 | 결과 | 관측 |
|---|---|---|
| B 승인 전 접근 차단 | PASS | API 7건 403; 올바르지 않은/누락 X-Role 400과 구분 |
| A 파일 업로드/수집 완료 | PASS | 19/19 완료, PNG 1개 지원 불가; 파일 처리 완료까지 수집 종료 후 132.93초 |
| 개인정보 가리기/원본 제거 | PASS | 19개 마스킹 파일 재마스킹 결과 동일, 작업 색인 성공 후 raw 원본 0개 |
| 실제 초안 생성 | PASS (수정 후 재시도) | 97.697초; botStatus ok; Qwen 초안 및 3개 보완 질문 실제 호출, Agent 검색 5건; trace a0d1ddd3-e6b3-48d1-a88b-8e64105f51c3 |
| A 변경 확인/미확인 처리 | PASS | A가 v2 변경 메일에서 수량 5→6/결정일 2026-04-05 확인, 최종 견적의 사양 확인; 다음 점검 답변, 유지보수 모름, 남은 이슈 없음. 필수 8/8 및 PJ-018-PO 확인 |
| A 제출 / C 승인 / B v1 | PASS | v1 승인 후 index/package building→ready, v1 index 9문서 / 9.918초. 승인 후 A 수정 잠금 |
| B 수량 질문 | PASS | status ok, 6, 파일 근거 v2 변경 메일. trace 697a3730-dede-4004-8103-dcad14b90c48; 총 39.122초 |
| 미확인 유지보수 H7 | PASS | status unknown, 답변 근거 0건, Agent 검색 결과 2건은 답변 근거와 구분. trace 1c006a81-c8ec-4f71-af08-d845018d2e78; 총 40.303초 |
| B 문의 / C 답변 / v2 | PASS | 열린 문의 1건이 C 답변으로 종료, v2 생성; 유지보수 값 갱신. v2 색인 10문서 / 12.251초 |
| v2 준비 중 v1 사용 | PASS | 질의 시작 시 v1 고정, 답 반환 시 latestVersion=2; v1 unknown, trace 60f7dda6-c313-4cba-a1d8-d17896687e23; 47.303초 |
| B 동일 질문 v2 | PASS | status ok, v2, C 답변 근거 1, “유지보수 계약 체결됨”. trace 424f4dbb-38ec-49fa-9d9a-fd7a0bbf16c6; 23.16초 |
| v1/v2 다운로드 | PASS | v1 MD 원본 일치 및 ZIP CRC/MD 일치; v2 ZIP CRC 및 7종 구성. agent.md, role.md, reference.md, skill.md, 인수인계서.md, install.sh, install.ps1 |
| 실서비스 화면 및 접근 경계 | PASS | 역할별 7개 경로, JS page error 0, 경계 400/403, 가로 overflow 없음, 승인본 draft 후보 배열 0, audit approve/edit_item/submit/answer_inquiry 확인 |

### 실제 beta trace

| 질문/버전 | Agent called/ok | 검색 도구 회수 | 검색 결과 | Qwen 모델 | Agent 시간 | Qwen 시간 |
|---|---|---:|---:|---|---:|---:|
| 수량/v1 | true/true | 0 (prefetch) | 1 | qwen3.7-plus | 34.736초 | 4.123초 |
| 유지보수/v1 | true/true | 3 | 2 | qwen3.7-plus | 38.150초 | 1.924초 |
| 유지보수/v1 (v2 생성 중) | true/true | 3 | 0 | qwen3.7-plus | 44.874초 | 2.176초 |
| 유지보수/v2 | true/true | 0 (prefetch) | 1 | qwen3.7-plus | 18.674초 | 4.251초 |

`toolCalls=0`은 실제 Agent 미호출이 아니라 prefetch로 반환된 검색 결과; 수치를 늘려 쓰지 않았다. 초기 녹화 화면의 trace 카드 '근거 N건'은 검색 hit 수이며, 화면 6a7d73b에서 '검색 결과 N건'으로 고쳐 답변 근거와 명확히 구분했다. 배경 처리 대기는 영상에서 잘라 냈다.

## 실패 및 수정

- 첫 초안은 수집 시작 후 약 212초에 timeout, 88.466초 재시도도 timeout. 624762d에서 빈칸별 부분 결과 보존/재시도 및 45초 제한 시 A 확인 질문으로 전환하여 위 실제 초안 통과.
- 첫 수량 질문은 Qwen JSON mode HTTP400 (0.564초, Agent 미호출). d0f636e에서 JSON 지시 자동 추가. 다음 실제 Agent 반환은 wrapper excerpt의 엄격한 일치 검증으로 근거가 제거되어 unknown; b3aebbd에서 승인 출처의 실제 행으로 투영 후 위 v1 정상 답 성공.
- 첫 v2 준비 완료 질의는 relay 프로세스 종료로 Agent 오류 (46.031초), 후속 classifier 오류. 지속 Orca terminal의 Unix relay로 정상 연결 확인 후 위 동일 v2 질문/다운로드 통과. 실패 화면은 시연 MP4에 포함하지 않았다.
- 공개 v1 기존 snapshot의 후보 배열 노출은 b3aebbd의 응답 투영 수정 후 실제 GET/versions 및 브라우저 재검증에서 0개.

## 남은 범위

- 실제 1회 PJ-018 핵심 흐름 검증이며 전체 파일 형식/모든 TC의 실제 모델 회귀가 아니다. 실제 index 강제 실패, 실제 네트워크 장애 주입 및 장시간 재시도, 실제 A 작성 근거 질문은 본 화면 E2E에서는 재현하지 않았으며 mock/서버 QA와 구분한다.
- 실제 모델 latency는 실행 시점별로 변동하며 녹화 48초와 같지 않다. 실제 로그 ID와 관측 시간으로 위에 명시했다.
- W01~W06/W08 브라우저 mock/상태/접근성 QA와 API fixture 검증: [QA.md](QA.md).
