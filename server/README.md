# 백엔드 실행 및 검증

서버는 Node.js 24 + SQLite, LangGraph.js, `@autorag/librarian@2.16.4`, Qwen 3.7 Plus를 사용합니다. 파일 파싱과 ZIP 생성은 Python 3 및 Poppler를 사용합니다. 작업본 색인과 버전별 승인본 색인은 서로 다른 디렉터리입니다.

## 시작

서버는 Qwen 호환 사용량 프록시 `http://127.0.0.1:18765/service/compatible-mode/v1`에 요청합니다. 서울 서버 rootless Docker에서는 컨테이너의 loopback과 호스트 loopback이 분리되므로, 로컬 전용 Unix 소켓으로 연결합니다. 프록시는 미리 실행되어 있어야 합니다.

첫 터미널에서 호스트 relay를 실행합니다(이미 실행 중이면 중복 실행하지 않습니다).

```sh
mkdir -p "$HOME/.cache/handoff-proxy"
chmod 700 "$HOME/.cache/handoff-proxy"
python3 server/scripts/proxy-relay.py host "$HOME/.cache/handoff-proxy/relay.sock"
```

두 번째 터미널에서 승인된 환경 변수 파일의 값을 출력하지 않고 불러옵니다. 키를 저장소, 빌드 이미지, 프런트엔드 파일에 넣지 않습니다.

```sh
set +x
set -a
. "$HOME/.config/qwen-hackathon.env"
set +a
export QWEN_BASE_URL=http://127.0.0.1:18765/service/compatible-mode/v1
export LANGSMITH_TRACING=false
docker compose -f compose.dev.yaml up --build
```

기본 브라우저 주소는 `http://127.0.0.1:8080`입니다. 다음 API로 서버 기동과 초기 상태를 확인할 수 있습니다.

```sh
curl -fsS -H 'X-Role: A' http://127.0.0.1:8080/api/health
curl -fsS -H 'X-Role: A' http://127.0.0.1:8080/api/cases/case-1
```

`health.ok`는 HTTP 서버 생존 여부, `qwen`/ `autorag`는 현재 프로세스에서 관측된 호출 결과입니다. 실행 직후 실제 호출 전에는 `failed`로 보수적으로 표시하며, 정상 동작 후 `ok`로 바뀝니다. `QWEN_API_KEY`가 없으면 모델이 필요한 작업 시작은 `503 AI_UNAVAILABLE`로 거절하고 나머지 API는 동작합니다.

## 데이터 및 설정

| 설정 | 기본값 |
| --- | --- |
| `HANDOFF_PORT` | 8080 |
| `QWEN_BASE_URL` | 사용량 프록시 호환 URL |
| `RAG_RETRIEVAL_METHOD` | `sparse_bm25` (`bm25_only`로 변경 가능) |
| `RAG_SPARSE_MODEL` | `native:nlpai-lab/KURE-Sparse-nano` |
| `RAG_TOP_K` | 6 |
| `RAG_AGENT_MAX_TOKENS` | 2048 |
| `RAG_MAX_TOOL_CALLS` | 3 |
| `RAG_AGENT_TIMEOUT_MS` | 45000 |
| `QWEN_TIMEOUT_MS` | 30000 |
| `INDEX_TIMEOUT_MS` | 120000 |
| `AI_MAX_RETRIES` | 1 |
| `LANGSMITH_TRACING` | false |

추가 인증 키 `LANGSMITH_API_KEY`는 선택이며, 기본 추적은 사용량 프록시와 DB `ai_calls`/ `answers.trace_json`입니다. Qwen과 Agent의 LLM 모델 요청에는 `X-Request-Trace-Id` 헤더가 전달됩니다. 선택 reranker는 비활성화 상태입니다.

시연에 사용하는 파일은 `/home/orca/data/bootcamp-dummynator-scale/documents/PJ-018`에 있습니다. 지원 확장자 19개(xlsx 9, docx 4, pdf 2, eml 2, hwpx 1, pptx 1)를 올리고 PNG 파일은 거절되는지 확인합니다. 다른 건 자료는 색인에 포함하지 않습니다. 수량 변경 및 매입 단가를 비교할 고정 지식 표는 `/home/orca/work/qwen-prep/kt-bootcamp-v2/rows.pj018.jsonl`입니다.

개발 컨테이너의 `/data`는 Compose의 `handoff-data` 볼륨으로 보존됩니다. 원본은 해당 파일의 가린 텍스트 색인 성공 뒤 제거되며, 가린 자료·DB·색인은 유지됩니다. 실패 재처리는 원본이 남으면 재파싱·가리기, 이미 원본이 제거되었으면 보존된 가린 텍스트를 다시 가리기부터 시작합니다.

## 코드 검사

Node.js 24 및 Python 3가 있는 개발 환경에서:

```sh
cd server
npm ci
npm run typecheck
npm test
node scripts/export-graphs.ts
```

API 테스트는 실제 로컬 HTTP 서버를 시작하고 OpenAPI 응답 스키마를 검증합니다. 일반 테스트는 모델 키를 요구하지 않고 명시적인 테스트 어댑터를 사용하며, 실제 프로덕션 서버는 테스트 어댑터를 선택하지 않습니다. Qwen/AutoRAG 실호출은 별도 검증입니다.

- 전체 API 계약: `docs/06-api/openapi.json`
- 실제 그래프 export: `docs/10-wbs/graphs/alpha.mmd`, `docs/10-wbs/graphs/beta.mmd`
- 실제 연결 검증: 키와 로컬 proxy/MinSync 준비 후 `node scripts/live-smoke.ts`
- 실제 추출 검증: PJ-018 자료와 고정 표 경로 준비 후 `node scripts/extraction-smoke.ts`

## 알려진 한계

- 지원 형식의 텍스트 파싱을 수행하며 이미지 OCR은 하지 않습니다. 정규식 마스킹은 이름·주소 등 모든 개인정보를 발견하지 못할 수 있습니다.
- 실제 Agent prefetch와 명시적 Pi 도구 실행은 구분됩니다. 도구 실행 카운터가 0이어도 실제 Agent의 prefetch 검색은 수행될 수 있습니다. 도구 상한은 실제 명시적 실행을 기준으로 설정합니다.
- 근거가 불충분하면 승인된 값을 추측하지 않습니다. Qwen/Agent 오류 및 시간 초과는 별도 상태로 남습니다. 숫자 threshold는 별도 실험 확정 전이며 출처·선택된 승인 행·값의 유효성 검사를 사용합니다.
- 패키지 Windows 설치 스크립트는 정적 검증만 완료했고 실제 Windows 실행은 미확인입니다. Linux 설치 스크립트는 실행 검증했습니다.
