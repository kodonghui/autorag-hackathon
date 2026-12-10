# PJ-018 프론트엔드

정적 HTML/CSS/ES 모듈. 별도 프론트 빌드나 AI 키가 필요하지 않다. 통합 서버에서 `web/`을 루트에 정적 제공하고 아래 7개 경로는 모두 `web/index.html`로 응답한다. API는 같은 origin의 `/api`로 보내며 `X-Role: A|C|B`와 계약에 맞는 JSON·multipart·blob만 사용한다.

## 실행

- 통합 서버: `/?mock=0` 으로 접속하면 실제 API에 연결한다. 실서버 상태가 실패해도 mock으로 자동 전환하지 않는다.
- 프론트 단독 확인: 저장소 루트에서 `python3 web/preview.py 8765` 실행 후 `http://127.0.0.1:8765/?mock=1`. 화면 상단 '모의 응답' 표시. 모의 상태는 탭의 JS 메모리에 있고 페이지를 새로 로드하면 수집부터 다시 시작한다.
- 모드 전환은 이 query parameter 하나로 한다. 탭 내 역할·경로 전환 중에는 현재 모드를 유지한다.

| 역할 | 경로 |
| --- | --- |
| A 전임자 | `/` 자료 수집, `/draft` 인수인계 작성 |
| C 상급자 | `/review` 검토, `/inquiries` 문의함, `/versions` 버전 관리 |
| B 후임자 | `/handover` 승인본, `/chat` 베타봇 |

## 계약 및 검사

기준: `docs/04-functional-spec/spec.md`, `docs/05-wireframe/SCR-01~07.md`, `docs/06-api/openapi.json`, `docs/10-wbs/wbs.md`. 고해상도 목업/토큰 단계는 WBS에서 생략되어 와이어프레임의 영역·동작·상태를 적용했다.

`python3 web/generate-fixtures.py`는 OpenAPI의 named examples를 `web/fixtures.js`에 동기화한다. `mock.js`는 이 예시를 기초로 API와 동일한 형식의 메모리 상태 전환을 제공한다. 모의 답의 시간과 추적 ID는 예시 응답이며 실제 Qwen·AutoRAG·LangSmith 실행 증거가 아니다.

```sh
cd web
npm test
```

Python Playwright와 Chromium이 준비된 환경에서 서버 기동 후:

```sh
python3 web/test/browser_walk.py --base http://127.0.0.1:8765 --output /tmp/autorag-web-walk
python3 web/test/browser_states.py --base http://127.0.0.1:8765 --output /tmp/autorag-web-states
```

- `client.test.js`: 27개 API의 요청 방식, 역할 헤더·경로·본문, 모든 named JSON 응답과 ZIP/MD 응답을 검증한다.
- `contract.test.js`: 수집·실패 재처리·A 수정/승인 요청·C 반려/승인·B 조회/답변·문의·v2 생성/갱신·색인/패키지 재시도를 검증한다.
- `browser_walk.py`: 1920×1080 실제 Chromium 렌더 및 A→C→B→C→B 모의 흐름, 네 가지 답변 상태, 버전 실패/갱신, ZIP CRC/파일명 및 선택 버전 MD를 확인한다.
- `browser_states.py`: 실제 client 경로에 named 예시를 테스트용 fetch stub으로 공급해 화면별 조회/오류/권한/빈 상태, stale 및 역할 전환 경쟁 조건, 390/768 reflow와 키보드/hover를 확인한다. 실제 서버 연결 검증은 아니다.

실제 API/AI/데이터 처리 검증은 TASK-I01 통합 후 TASK-W07에서 별도로 수행한다.

## PJ-018 시연 흐름

실제 자료 폴더: `/home/orca/data/bootcamp-dummynator-scale/documents/PJ-018`. 지원 형식 XLSX·DOCX·PDF·EML·HWPX·PPTX 자료를 선택하며 `PJ-018_장비라벨_최종.png`는 미지원 형식 분기 확인에 사용한다. 자료/키는 프론트에 포함하지 않는다.

1. A: 자료 수집 → 처리/알파봇 생성 완료 → 수량 최신 후보 5→6 확인, 발주 번호 근거 확인, 정기 점검 날짜·담당 답변, 유지보수 계약 체결 여부 '모름', 진행 이슈 '없음' → 승인 요청.
2. C: 고정 검토 ID와 문서/근거를 확인해 승인. B: 승인본과 색인 준비 상태를 확인하고 발주 번호/유지보수 계약 체결 여부 질문.
3. B: 모름 답에서 문의 등록. C: 문의함에서 기존 항목 또는 새 항목 선택, 답과 변경 이유 입력 후 완료.
4. B: v2 지식 갱신 표시 및 v1 사용 중 표시를 확인, 색인 ready 후 같은 질문을 재전송해 C 답변 근거와 v2를 확인. 승인본에서 ZIP과 MD 내려받기.
5. C: 버전 관리에서 색인·패키지 상태/실패·재시도, 감사 기록 확인.

현재 실제 AI 호출 여부는 베타봇 응답의 `trace.autorag.called`, `trace.qwen.called`, 검색어·근거·소요 시간·요청 ID로 확인한다. 기본 실행·토큰 근거는 서비스 요청 ID와 연결한 사용량 프록시 로그이며 LangSmith 실행 ID는 제공될 때만 표시한다(1bd6801). 호출되지 않은 경로를 성공한 Agent 검색으로 시연하지 않는다.

## 알려진 한계

- W01~W06/W08의 모의 및 client 계약 검사는 실제 서버·AI 호출을 검증하지 않는다. W07에서 통합 서버의 각 응답과 실제 저장·색인·호출을 확인해야 한다.
- 독립 검토 M8(역할 전환 뒤 답 유지)은 완료된 B 대화를 탭 메모리에 유지하고 진행 중 요청만 폐기하는 방식으로 구현했다. 실제 서버의 이전 답 목록 API는 계약에 없어 새 탭/새로고침 이후 대화 복원은 하지 않는다.
- M5(버전 관리 위치)는 SCR-07, M14(동일 검토 ID 재전송)는 mock 계약 테스트, L4(경험 시간과 실측 구분)는 숫자 없는 검색 중 문구 및 서버 trace 실측 표시로 적용했다. 서버 저장·검색 기준·추적 및 문서 자체의 나머지 검토 사항은 범위 밖이며 별도 통합 확인 대상이다.
