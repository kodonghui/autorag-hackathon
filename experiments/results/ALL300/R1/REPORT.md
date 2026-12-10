# R1 — 300문항 확대 평가

**dev 100문항·test 200문항을 모두 실행했습니다.** 2026-12-10 15:19:57 KST에 설정을 고정한 뒤 test200을 실행했습니다. R1은 MinSync 밀집 임베딩(`openai:text-embedding-v4`, 1024차원)·SPLADE·BM25와 AutoRAG Agent를 그대로 사용합니다. 초기 재색인·연결·S30 부분 실행의 근거는 [R1 초기 보고서](../../R1/REPORT.md)에 보존했습니다.

## 결과

| 표본 | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용(정가 추정) | 걸린 시간 |
|---|---|---:|---|---|---|---|---|---|---|
| dev100 | 전부 Agent 안 | 100 | 27/85 | 55/85 | 48/100 (partial 30) | 26.707초 | qwen3.7-plus 5,962,611; text-embedding-v4 531; qwen3.8-max 27,310 | US$2.544196 / 신규 74문항 | 11.26분 |
| test200 | 전부 Agent 안 | 200 | 66/170 | 126/170 | 119/200 (partial 52) | 33.5915초 | qwen3.7-plus 12,816,434; text-embedding-v4 2,635; qwen3.8-max 85,446 | US$5.570224 / 200문항 | 22.49분 |

출처: [`dev.summary.json`](dev.summary.json), [`test.summary.json`](test.summary.json), [`extension.usage.json`](extension.usage.json), [`dev.stats.json`](dev.stats.json), [`test.stats.json`](test.stats.json). 원본은 `/home/orca/work/qwen-exp/results/ALL300/R1/{dev,test}.agent.jsonl` 및 `{dev,test}.judged.jsonl`입니다. dev는 기존 S30 성공 26문항을 재사용하고 74문항을 추가 실행했습니다. 표의 dev 토큰·비용·시간은 추가 실행과 dev 채점에 한정하며, 재사용한 과거 응답의 비용과 초기 재색인은 포함하지 않습니다. test는 새 200문항 전체에 대한 측정입니다.

| 표본 | 정답률(Wilson 95%) | G2 기준 정답률 차이 | paired n | 양측 exact McNemar p | 문항당 정가 추정 비용 | Agent 실패 | 채점 실패 | LangSmith 미등록 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| dev100 | 48.0% (38.46–57.68%) | -18.0%p | 100 | 0.0021024 | US$0.034381 (신규 74문항) | 4 | 0 | 670 |
| test200 | 59.5% (52.58–66.06%) | +6.0%p | 200 | 0.0884295 | US$0.027851 | 1 | 0 | 2,017 |

G2 기준은 같은 질문 ID의 `/home/orca/work/qwen-exp/results/ALL300/G2/{dev,test}.judged.jsonl`입니다. paired 차이·exact McNemar p값은 동일 ID에서 양쪽 정답 여부를 비교한 값이며 다중 비교 보정은 하지 않았습니다. 검색 지표의 Wilson 구간과 A/R0-lite 기준 paired 결과는 각각의 `*.stats.json`에 기록했습니다. dev와 test는 합쳐서 통계 추론하지 않았습니다.

비용은 [Alibaba Cloud Model Studio 국제 가격표](https://www.alibabacloud.com/help/en/model-studio/model-pricing)를 2026-12-10 14:15:25 KST에 확인한 공용 `prices.json`을 근거로, 실제 반환 토큰마다 정가 구간을 적용했습니다. 컨텍스트 캐시 할인·할증을 반영하지 않은 추정으로 실제 청구액과는 다릅니다. usage 미반환 호출은 dev 1건·test 3건으로 가격 합계에서 제외했습니다. 전체 비용 한도는 15:19 사용자 결정으로 폐지되었고 provider 할당/결제 소진 시 중지하도록 운용했습니다.

## 실행 및 검증

| 표본 | 시작–종료 KST | 동시 실행 수 | 새 첫 시도/재시도 후 최종 실패 | 실행 전 RAM available / 디스크 avail |
|---|---|---|---|---|
| dev100 | 15:08:31–15:19:46.575(채점 종료) | 8→8→16→16→32 | 신규 74, 재시도 4, 실패 4 | 67GiB / 37G |
| test200 | 15:21:30–15:43:59.487(채점 종료) | 8→16→16→32→32→32→32→16→32 | 신규 200, 재시도 2, 실패 1 | 65GiB / 47G |

출처: `dev.start-kst.txt`, `dev.end-kst.txt`, `dev.judge.timing.json`, `test.start-kst.txt`, `test.end-kst.txt`, `test.judge.timing.json`, 각 `*.summary.json`의 실제 병렬 wave와 오류 기록, [`dev.resources.txt`](dev.resources.txt), [`test.resources.txt`](test.resources.txt). `free -g` 및 `df -h` 원문도 남겼습니다. 각 문항은 독립 세션을 사용했고 오류 후 재시도는 최대 1회입니다. 최종 오류는 정답/검색 성공으로 세지 않았습니다. 실패 ID는 dev `DEV-008`, `DEV-021`, `DEV-023`, `DEV-084`; test `TEST-010`입니다. 300문항의 ID·유형·근거·topK·문서 경로·hit 계산 검증에서 문제가 없고, 300개 평가 기록 모두 채점 단계까지 처리했습니다(실패 5문항은 채점 API에 다시 보내지 않고 실패로 표기).

[`freeze.json`](freeze.json)의 R1 설정 SHA-256은 `c04ccbd10d005e97184889c1e663f8f2b5124e9a8e0dc3ff1865e84f108db078`입니다. dev 종료 뒤 검색·생성 설정을 변경하지 않았고, test는 최초 실행했습니다. 공용 실행기 `7170dd2`의 적응형 병렬·오류 재시도와 `558fc56`의 URL 독립 캐시 전송 설정을 사용했습니다. dev Agent 요청은 기존 직접 주소, test Agent 요청은 공용 사용량 relay로 전송했으나 `AGENT_CACHE_BASE_URL`을 기존 주소로 유지하여 캐시 키를 바꾸지 않았습니다. 임베딩 relay는 동일 포트·모델·차원으로 재시작했습니다.

## 사용량·추적·캐시

| 구간 | 실제 Qwen 호출 | 캐시 적중 | 반환된 모델별 토큰 |
|---|---:|---:|---|
| dev 추가 실행·채점 | 788 | 268 | qwen3.7-plus 5,962,611; text-embedding-v4 531; qwen3.8-max 27,310 |
| test200·채점 | 2,017 | 381 | qwen3.7-plus 12,816,434; text-embedding-v4 2,635; qwen3.8-max 85,446 |
| 확대 평가 합계 | 2,805 | 649 | qwen3.7-plus 18,779,045; text-embedding-v4 3,166; qwen3.8-max 112,756 |

출처: `extension.usage.json`, `dev.usage.snapshot.json`, 원본 `agent-calls.jsonl`, `embedding-calls.jsonl`, `qwen.calls.jsonl`. 초기 재색인 및 S30의 489회/2,937,673토큰은 별도 역사적 사용량으로 보존했으며 합쳐 계산하면 실제 호출 3,294회, 캐시 적중 714회, 반환 토큰 21,832,640개입니다. 수신이 중단된 SSE 응답 4건(DEV-091, TEST-057, TEST-062, TEST-156)은 재생 가능한 캐시 본문이 없으며 호출 기록만 보존했습니다; 나머지 캐시 경로와 임베딩·채점 응답은 확인했습니다([`extension.cache.validation.json`](extension.cache.validation.json)).

LangSmith 한도 초과(15:16 사용자 확인) 이후 새 trace 전송을 중지했습니다. 확대 평가의 실제 호출 2,805건 중 등록 118건, 미등록 2,687건(dev 670, test 2,017)이며 로컬 마스킹된 호출 메타데이터·사용량 기록을 보존했습니다. 원문은 추적에 전송하지 않았습니다.

## 실행 명령

기존 MinSync 색인 `/home/orca/work/qwen-exp/ws/R1`과 복사본 `R1-2`에서 실행했습니다. 공용 실행기는 독립적인 추가 작업 공간을 생성합니다. 키는 환경 변수에서만 읽고 내용은 기록하지 않습니다.

```sh
D=/home/orca/work/qwen-exp/results/ALL300/R1
export AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1
# dev: 기존 S30 성공 26개를 dev.agent.jsonl에 보존 후, 누락 문항 실행
node experiments/lib/agent_eval.mjs --config experiments/configs/R1.json --ws /home/orca/work/qwen-exp/ws/R1 --ws2 /home/orca/work/qwen-exp/ws/R1-2 --golden /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl --sample all --out "$D/dev.agent.jsonl"
python3 experiments/lib/r12_all300.py R1 judge --split dev --workers 8
python3 experiments/lib/r12_all300.py R1 freeze
# test: 동일 인덱스·설정, 캐시 식별자 유지한 사용량 relay 전송
node experiments/lib/agent_eval.mjs --config experiments/configs/R1.json --ws /home/orca/work/qwen-exp/ws/R1 --ws2 /home/orca/work/qwen-exp/ws/R1-2 --golden /home/orca/data/bootcamp-dummynator-scale/golden-test.jsonl --sample all --out "$D/test.agent.jsonl"
python3 experiments/lib/r12_all300.py R1 judge --split test --workers 8
python3 experiments/lib/r12_all300.py R1 stats --split test
python3 experiments/lib/r12_all300.py R1 cache-audit
```

## 명세 차이 및 제한

- 초기 R1은 300만 토큰 제한으로 S30 부분 결과였지만 15:08 이후 사용자 승인으로 300만 제한을 폐지하고 dev100을 완료했습니다. 초기 결과는 덮어쓰지 않았습니다. 원격 임베더 지원이 확인되었으므로 R1-ext는 사용하지 않았습니다.
- 사용자 승인에 따라 초기 규칙 대신 질문 단위 적응형 병렬과 최대 1회 재시도를 사용했습니다. 공용 실행기는 일반 실패가 있는 wave에서도 다음 병렬 단계 증가를 보류하며, 실제 wave 이력은 요약 파일에 있습니다. 오류를 성공으로 계산하지 않았습니다.
- LangSmith 한도 이후 미등록 trace와 수신 중단으로 캐시 본문이 없는 4건을 별도 기록했습니다. 비용은 공식 정가 추정이며 실제 청구 내역·누락 토큰은 확인하지 못했습니다. 나머지 R1 test200 미실행 문항은 없습니다.
