# 독립 localhost QA 재현 절차

- 먼저 검증 대상 revision을 고정하고 test-plan의 TC 및 계약 원본을 읽는다. 최신 revision이 바뀌면 이전 실행을 새 revision 결과처럼 합산하지 않는다.
- 개발/테스트 전용으로만 실행. 기존 통합 compose project, 18080, 다른 작업자의 볼륨/relay 사용 금지.
- 이 실행은 별도 DB volume과 워커 전용 relay socket을 만들었다. 실제 AI는 PJ-018 승인된 시연 질문·재시도 범위에만 쓰고, 범용 계약 시험은 keyless 환경에서 실행한다.

## 시작 및 확인

예시(사용할 port/project가 비어 있음을 확인한 후):

```sh
mkdir -m 700 -p /tmp/qa-independent-1610-proxy
python3 server/scripts/proxy-relay.py host /tmp/qa-independent-1610-proxy/relay.sock
```

relay는 위 명령을 QA 소유 별도 프로세스로 실행한다. 다른 세션에서:

```sh
set -a; . ~/.config/qwen-hackathon.env; set +a
export HANDOFF_PORT=18100
export HANDOFF_PROXY_DIR=/tmp/qa-independent-1610-proxy
export LANGSMITH_TRACING=false ENABLE_LIVE_SMOKE=0
docker compose -p autorag-qa-independent-latest-1610 -f compose.dev.yaml up -d --build
curl -s -H 'X-Role: A' http://127.0.0.1:18100/api/cases/case-1
```

처음 상태 collecting, latestVersion=null, searchableVersion=null 확인. 실제 키 값을 출력하거나 compose config 전체를 기록하지 않는다. QA 계약 project 18101은 QWEN_API_KEY 및 LANGSMITH_API_KEY를 빈 환경 변수로 지정하고 relay 없는 디렉터리로 별도 실행한다. 기존 DB를 재사용하지 않는다.

## 테스트

- Python QA 스크립트를 사용하기 위해 별도 가상환경에 requests, jsonschema, schemathesis, playwright 설치; 현재 공식 Chromium 실행 binary 경로와 라이브러리 확인(서버 환경에 따라 QA용 임시 라이브러리).
- OpenAPI 실제 27 operation 검사: QA_TARGET=latest python docs/12-qa/runs/schemathesis-explicit.py . 출력은 latest-schemathesis-explicit.json.
- 실제 전후 사례: QA_BASE=http://127.0.0.1:18100 QA_LOG=latest-api-responses.jsonl python docs/12-qa/runs/api-responses.py pre (처리 시작 전), post(승인 완료 후); 상태에 맞는 서브 사례는 기록의 명시 요청 및 증거 참고.
- 500 경로 전용 default-responses/default-followup 스크립트는 이름이 고정된 **QA only** keyless 18101의 독립 DB에서만 사용한다. 이외 프로젝트에서 실행하지 않으며 매 그룹의 테스트 의존성을 finally로 복원한다.
- 실제 전체 흐름: web/test/real_walk.py --base http://127.0.0.1:18100 --output /tmp/qa1610-latest-live; 지원되는 Playwright Chromium 경로를 지정할 수 있는 환경을 준비한다.
- 실제 화면 상태: independent-walk.py 및 별도 분기 스크립트, QA_PREFIX=latest- 지정. 상태 준비 fixture는 이 워커의 생성 데이터만 복제하고 각 포트의 건 상태를 확인한다.
- 시험 완료 후 build-verdicts.py, make-plan.py로 실제 검증 revision의 증거와 TC 연결한다. 실패/미실행은 BUG 및 보고서에 남기고 mock-only 별도.

## 종료

해당 QA project의 컨테이너와 워커가 직접 만든 relay만 정지한다. 다른 project/port는 건드리지 않는다. 데이터 볼륨은 재현용으로 유지하며, 저장 DB/원본/실제 다운로드 파일/영상/키를 Git에 넣지 않는다.
