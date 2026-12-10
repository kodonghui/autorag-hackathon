# R2-in — 300문항 확대 평가

**dev 100문항·test 200문항을 모두 실행했습니다.** 2026-12-10 15:30:40 KST 설정 고정 후 test200을 실행했습니다. R2-in은 AutoRAG Agent의 `rerank` 옵션에서 `qwen3-rerank`를 사용하고, 요청·응답 형식 차이만 로컬 어댑터에서 변환합니다. 직접 연결 404 및 어댑터 연결 200의 1문항 확인, S30 평가와 검색 전용 참고값은 [R2 초기 보고서](../../R2/REPORT.md)에 보존했습니다.

## 결과

| 표본 | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용(정가 추정) | 걸린 시간 |
|---|---|---:|---|---|---|---|---|---|---|
| dev100 | 검색·리랭크·근거 병합·답 생성 모두 Agent 안 | 100 | 43/85 | 71/85 | 56/100 (partial 33) | 30.7005초 | qwen3.7-plus 3,747,796; qwen3-rerank 245,789; qwen3.8-max 23,762 | US$1.655833 / 신규 70문항 | 21.61분 |
| test200 | 검색·리랭크·근거 병합·답 생성 모두 Agent 안 | 200 | 78/170 | 144/170 | 126/200 (partial 43) | 35.470초 | qwen3.7-plus 4,991,451; qwen3-rerank 703,883; qwen3.8-max 75,076 | US$2.422296 / 200문항 | 18.32분 |

출처: [`dev.summary.json`](dev.summary.json), [`test.summary.json`](test.summary.json), [`extension.usage.json`](extension.usage.json), [`dev.stats.json`](dev.stats.json), [`test.stats.json`](test.stats.json). 원본 `/home/orca/work/qwen-exp/results/ALL300/R2/{dev,test}.agent.jsonl` 및 `{dev,test}.judged.jsonl`. dev는 기존 S30 성공 30문항을 재사용하고 70문항을 추가했습니다. 표의 dev 토큰·비용·시간은 추가 실행·dev 채점에 한정하며 기존 S30·스모크·검색 비교 비용은 포함하지 않습니다. test는 새 200문항 전체를 실행했습니다.

| 표본 | 정답률(Wilson 95%) | G2 기준 정답률 차이 | paired n | 양측 exact McNemar p | 문항당 정가 추정 비용 | Agent 실패 | 채점 실패 | LangSmith 미등록 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| dev100 | 56.0% (46.23–65.33%) | -10.0%p | 100 | 0.0413895 | US$0.023655 (신규 70문항) | 2 | 0 | 578 |
| test200 | 63.0% (56.12–69.39%) | +9.5%p | 200 | 0.000546113 | US$0.012111 | 1 | 0 | 1,479 |

정답률 비교 기준은 같은 질문 ID의 `/home/orca/work/qwen-exp/results/ALL300/G2/{dev,test}.judged.jsonl`입니다. paired 차이와 exact McNemar p값은 동일 문항의 정답 여부를 비교하며 다중 비교 보정은 하지 않았습니다. 검색 지표의 Wilson 구간과 A/R0-lite 기준 paired 결과는 각각의 `*.stats.json`에 기록했습니다. 예를 들어 test200의 근거 있는 170문항에서 hit_any 차이는 +18.82%p, exact McNemar p=1.9412×10⁻⁸입니다(동일 170문항, `test.stats.json`). dev와 test는 합쳐서 통계 추론하지 않았습니다.

비용은 [Alibaba Cloud Model Studio 국제 가격표](https://www.alibabacloud.com/help/en/model-studio/model-pricing)를 2026-12-10 14:15:25 KST에 확인한 공용 `prices.json`을 근거로 실제 반환 토큰의 정가 구간을 적용한 추정입니다. 컨텍스트 캐시 할인·할증이나 실제 청구액을 반영한 값은 아닙니다. usage 미반환 호출은 dev 2건·test 2건이며 가격 합계에서 제외했습니다. 15:19 사용자 결정으로 비용 한도를 폐지하고 provider 할당/결제 소진 시 중지하도록 운용했습니다.

## 실행 및 검증

| 표본 | 시작–종료 KST | 동시 실행 수 | 새 첫 시도/재시도 후 최종 실패 | 실행 전 RAM available / 디스크 avail |
|---|---|---|---|---|
| dev100 | 15:08:45–15:30:21.751(채점 종료) | 8→4→8→4→8→16→8→4→8→16 | 신규 70, 재시도 4, 실패 2 | 67GiB / 37G |
| test200 | 15:32:29–15:50:48.235(채점 종료) | 8→16→8→16→32→32→32→32→32 | 신규 200, 재시도 2, 실패 1 | 51GiB / 44G |

출처: `dev.start-kst.txt`, `dev.end-kst.txt`, `dev.judge.timing.json`, `test.start-kst.txt`, `test.end-kst.txt`, `test.judge.timing.json`, `*.summary.json`의 실제 병렬 wave와 오류 기록, [`dev.resources.txt`](dev.resources.txt), [`test.resources.txt`](test.resources.txt). `free -g`·`df -h` 원문을 보존했습니다. 오류 후 최대 1회 재시도했고 최종 오류는 검색/정답 성공으로 계산하지 않았습니다. 실패 ID는 dev `DEV-023`(tool-call-burst/no-final-answer), `DEV-061`(QUESTION_TIMEOUT), test `TEST-011`(QUESTION_TIMEOUT)입니다. 300문항의 ID·유형·근거·topK·문서 경로·hit 계산 검증 문제가 없고, 300개 평가 기록 모두 채점 단계까지 처리했습니다(실패 3문항은 별도 실패 표기).

`topN:25`, 모델과 후보 검색 설정은 기존 R2-in 그대로 유지했습니다. 실제 어댑터 요청 281회(캐시 재생 8회 포함)에서 후보 8개 276회, 20개 3회, 30개 2회였습니다. 어댑터 HTTP 200 281/281회, dev·test 최종 실행 기록의 `rerank-failed` 진단 0건. 원본 `adapter-calls.jsonl`, `qwen-calls.jsonl`, `dev.agent.jsonl`, `test.agent.jsonl` 기준이며 후보 수를 인위적으로 맞추지 않았습니다.

R1·R2의 네 표본을 기존 `summarize.py`로 다시 집계해 n·근거 분모·hit_all·hit_any가 모두 일치하는지 확인했습니다. 설정 해시 일치와 완료 여부, 생성된 텍스트·캐시 파일 230,848개에서 자격 증명 값 일치 0건, 담당 프로세스 종료도 함께 기록했습니다([`verification.json`](verification.json)).

[`freeze.json`](freeze.json)에 runtime config 해시를 기록하고 test 시작 전 실제 파일 해시가 같은지 검증했습니다. dev 완료 후 어댑터는 동일 loopback 포트 43891에서 재시작했고 Agent·리랭커 설정은 그대로입니다. 공용 실행기 `7170dd2`의 적응형 병렬·재시도와 `558fc56`의 URL 독립 캐시 식별자 설정을 사용했습니다. dev Agent는 기존 직접 주소, test는 공용 사용량 relay로 전송하되 `AGENT_CACHE_BASE_URL`을 기존 주소로 유지했습니다. test 데이터로 설정을 변경하거나 재측정하지 않았습니다.

## 사용량·추적·캐시

| 구간 | 실제 Qwen 호출 | 캐시 적중 | 반환된 모델별 토큰 |
|---|---:|---:|---|
| dev 추가 실행·채점 | 651 | 195 | qwen3.7-plus 3,747,796; qwen3-rerank 245,789; qwen3.8-max 23,762 |
| test200·채점 | 1,479 | 214 | qwen3.7-plus 4,991,451; qwen3-rerank 703,883; qwen3.8-max 75,076 |
| 확대 평가 합계 | 2,130 | 409 | qwen3.7-plus 8,739,247; qwen3-rerank 949,672; qwen3.8-max 98,838 |

출처: `extension.usage.json`, `dev.usage.snapshot.json`, 원본 `agent-calls.jsonl`, `qwen-calls.jsonl`, `qwen.calls.jsonl`. 초기 스모크·S30·검색 참고값 301회/2,266,232토큰은 별도로 보존했으며 합계 실제 호출 2,431회, 캐시 적중 445회, 반환 토큰 12,053,989개입니다. 수신 중단 또는 미완료 호출 3건(DEV-023, TEST-011, TEST-150)은 재생 가능한 캐시 본문이 없어 호출 기록만 보존했습니다; 나머지 캐시 경로·리랭크·채점 응답을 확인했습니다([`extension.cache.validation.json`](extension.cache.validation.json)).

LangSmith 한도 초과 확인 뒤 전송 실패는 실험 중단으로 처리하지 않았고 신규 test/채점 trace 전송을 끄고 로컬 마스킹된 메타데이터·사용량을 남겼습니다. 확대 평가 실제 호출 2,130건 중 등록 73건, 미등록 2,057건(dev 578, test 1,479)입니다. 원문은 추적에 전송하지 않았습니다.

## 실행 명령

R0 색인 복사본 `/home/orca/work/qwen-exp/ws/R2`, `R2-2`를 사용했습니다. 키는 환경 변수에서만 읽습니다.

```sh
D=/home/orca/work/qwen-exp/results/ALL300/R2
export AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1
# 별도 프로세스: 형식 변환 어댑터, dev 완료 후에도 같은 포트 사용
node experiments/lib/r2_adapter.mjs "$D" experiments/configs/R2-in.direct.json
# 기존 S30 성공 30개를 dev.agent.jsonl에 보존 후 누락 문항 실행
node experiments/lib/agent_eval.mjs --config "$D/R2-in.json" --ws /home/orca/work/qwen-exp/ws/R2 --ws2 /home/orca/work/qwen-exp/ws/R2-2 --golden /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl --sample all --out "$D/dev.agent.jsonl"
python3 experiments/lib/r12_all300.py R2 judge --split dev --workers 8
python3 experiments/lib/r12_all300.py R2 freeze
node experiments/lib/agent_eval.mjs --config "$D/R2-in.json" --ws /home/orca/work/qwen-exp/ws/R2 --ws2 /home/orca/work/qwen-exp/ws/R2-2 --golden /home/orca/data/bootcamp-dummynator-scale/golden-test.jsonl --sample all --out "$D/test.agent.jsonl"
python3 experiments/lib/r12_all300.py R2 judge --split test --workers 8
python3 experiments/lib/r12_all300.py R2 stats --split test
python3 experiments/lib/r12_all300.py R2 cache-audit
```

## 명세 차이 및 제한

- 직접 리랭커 연결 실패는 명세에서 허용한 로컬 어댑터 경로(R2-in)로 해결했으며 R2-post를 사용하지 않았습니다. `topN:25`는 유지했고 실제 후보 수는 위에 기록한 분포입니다.
- 사용자 승인에 따라 300문항·적응형 병렬·최대 1회 재시도로 확대했습니다. 초기 S30·참고 검색은 그대로 보존했으며 확대 평가의 검색 전용 칸은 별도 리드 담당입니다. dev의 S30 캐시와 Qwen 응답 재사용을 포함하므로 지연은 최초 호출만으로 측정한 값이 아닙니다.
- LangSmith 미등록 2,057건과 수신 중단/미완료로 캐시 본문이 없는 호출 3건을 별도 기록했습니다. 비용은 정가 추정이며 실제 청구 내역·누락 토큰은 확인하지 못했습니다. R2 test200 미실행 문항은 없습니다.
