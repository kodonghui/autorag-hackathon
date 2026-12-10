# Frontend W01–W08 작업 검증

기준: main `1bd6801`(12/10 KST 사용량 추적 방식 변경, API 스키마 변화 없음), OpenAPI named example 동기화 포함. UI 경로 및 영역은 `docs/05-wireframe/`의 SCR-01~07, 동작은 `docs/04-functional-spec/spec.md`(SPEC-01~30). WBS에서 고해상도 목업/토큰 단계는 생략했다.

## 결과

| 작업 | 구현·검증 증거 | 결과 |
| --- | --- | --- |
| W01 | `5fe4e79` · role 경로/헤더, mock 단일 switch, 계약 fixture 일치, 지연된 A 응답의 B 화면 적용 방지 | 통과(모의/client) |
| W02 | `786ca8a` · 실제 Chromium의 혼합 업로드, 파일별 실패·마스킹부터 재처리, polling, 수집 종료 잠금 | 통과(모의) |
| W03 | `3a3b352` · 5→6 후보, A 작성과 자료 값, 422 필수값, optional 모름, botStatus running/failed, pending 잠금 | 통과(모의/client) |
| W04 | `ac89d7c` · 검토 반려·재제출·stale 409, 동일 검토 멱등, 문의 완료 멱등, v1 스냅샷 보존, 감사 기록 | 통과(모의/client) |
| W05 | `a146f24` · A→C→B→C→B, 4종 답변, A/C·자료 근거와 trace, 모름 문의, v1→v2 갱신, A 입력 유실 경쟁 수정 | 통과(모의/client) |
| W06 | `7d6c430` · v2 색인 실패 시 v1 사용, C 색인/패키지 재시도, 준비 전 409·권한 403, ZIP 7개/CRC, 선택 v1 MD | 통과(모의/client) |
| W08 | 아래 전체 브라우저 재실행, 요청/응답 검사와 상태 sweep | 통과(모의/client) |
| W07 | I01 실제 통합 서버, Qwen/Agent 호출과 데이터·승인본 저장 검증 | 통합 전 미실행 |

### 자동 검사

- Node 22: `node --test web/test/*.test.js` → 8/8 테스트 통과. 27개 API와 named JSON 응답/바이너리 응답 204개 케이스의 요청 메서드·경로·역할·본문 및 오류/응답 전달 확인. DB나 실제 Qwen 호출 증거는 아님.
- Chromium 1920×1080: `browser_walk.py` → 7경로 루프 통과, 4종 답변 상태·A/C 근거, stale v1→v2 ready, v2 색인 실패→v1 검색, C 두 작업 재시도, ZIP CRC 및 7개 파일 이름·v1 MD 내용, JS pageerror 0. 캡처·다운로드: `/tmp/autorag-web-w08/`.
- Chromium: `browser_states.py` → 49개 상태·reflow 검사 통과. 7경로 loading/error/recovery/permission/empty, 역할 변경 응답 지연, 검토 409 재조회·반려/문의 polling, bot running/failed, 390·768에서 7경로 가로 넘침 없음, 키보드/hover. 1920×1080 및 Korean `word-break: keep-all`은 walk에서도 확인. 모의 계약 응답을 fetch stub으로 넣은 검사로 실제 서버가 아님. 캡처: `/tmp/autorag-web-states-all/`.
- Orca 내장 브라우저가 이 서버에서 `browser_unavailable`이므로 기존 설치된 로컬 Chromium/Playwright로 실제 렌더 확인. 캡처를 직접 열어 대조했다.

### 화면 상태 매핑

| 화면 | normal | loading | empty | error | permission | stale |
| --- | --- | --- | --- | --- | --- | --- |
| SCR-01 | 수집 자료 표 | 파일 처리·초안 생성 | 파일 없음 | 미지원·실패 재시도/네트워크 | 수집 닫힌 뒤 업로드 잠금 | API-04 polling |
| SCR-02 | 후보·필수 항목·보완 | bot running | 초안 없음 | 422·bot failed/네트워크 | pending/approved·역할 잠금 | 반려 polling |
| SCR-03 | 검토 ID·고정 문서·감사 | 초기 조회·승인 처리 | 대기 없음 | 네트워크·반려 빈값 | 역할 제한/처리된 검토 잠금 | 409 최신 ID 재조회 |
| SCR-04 | 열린 문의·상급자 답변 | 초기 조회·답변 쓰기 | 열린/완료 없음 | 이유·답 검증/네트워크 | 완료 문의 읽기 전용 | 열린 문의→완료 polling |
| SCR-05 | 선택 버전 문서·MD/ZIP | 조회·패키지 준비 | 승인본 없음 | 네트워크·패키지 실패/준비 전 409 | 승인 전·미준비 ZIP 잠금 | 버전/알림 갱신 |
| SCR-06 | 답변/근거/trace | 조회·검색 중 | 대화 없음 | failed/문의 초안 실패/네트워크 | 승인 전·최초 색인 준비 | 최신 v2 building/failed 중 v1, ready 후 v2 |
| SCR-07 | 버전별 생성 상태 | building/polling | 승인본 없음 | 색인·패키지 실패 및 C 재시도 | 다른 역할 진입 제한 | building→ready polling |

모든 화면 상태의 구현은 포함했다. 개별 외부 호출 503 및 장애의 실제 결과, 업로드한 실문서 처리, 원본 삭제 여부, 실제 LangGraph·Qwen·Agent·사용량 프록시 실행, 실제 ZIP 내용과 서비스의 모든 API 응답은 W07/S10 통합 검증 전으로 구분한다. 모의 결과를 본선 영상의 실제 호출 근거로 쓰지 않는다.
