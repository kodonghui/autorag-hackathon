# R0 · R4 · R4-X · R4-K Agent 300문항 평가
집계 시각: 2026-12-10T15:49:33+09:00 (KST). 원본 1,062문서; dev 100, test 200. R4-X/K는 동일 글 미러 976개 기준입니다.
설정: [공통 동결 기록](FREEZE.md), 각 arm의 test.freeze.json. 기존 정상 S30 문항만 dev에 재사용했고 오류 문항은 성공으로 집계하지 않습니다.
정확도는 Wilson 95% 신뢰구간, 기준 대비 차이·p값은 동일 ID의 정답 여부에 대한 양측 exact McNemar(다중비교 보정 없음)입니다. 비용은 공식 Singapore International 정가 기준 확인된 토큰만 환산한 추정값(제공자 컨텍스트 캐시 할인·실제 청구 미확인)입니다.

## dev 결과
| arm | n / 근거 있는 n | hit_all | hit_any | correct (95% CI) | partial | 실패 | G2 대비 Δ·p | 알려진 US$/문항 | 최대 동시 실행 | Mem 전체/가용 | 디스크 전체/가용 |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|---|
| [R0](R0/dev.agent.result.json) | 100/85 | 40/85 | 67/85 | 57/100 (57.0%; 47.2–66.3%) | 28/100 | 3 | -9.0pp; p=0.136; n=100 | 0.02649 | 32 | 94/65GiB | 225G/38G |
| [R4](R4/dev.agent.result.json) | 100/85 | 41/85 | 70/85 | 60/100 (60.0%; 50.2–69.1%) | 28/100 | 1 | -6.0pp; p=0.2632; n=100 | 0.02614 | 32 | 94/66GiB | 225G/37G |
| [R4-X](R4-X/dev.agent.result.json) | 100/85 | 43/85 | 73/85 | 66/100 (66.0%; 56.3–74.5%) | 23/100 | 0 | +0.0pp; p=1; n=100 | 0.02613 | 32 | 94/64GiB | 225G/36G |
| [R4-K](R4-K/dev.agent.result.json) | 100/85 | 41/85 | 64/85 | 60/100 (60.0%; 50.2–69.1%) | 32/100 | 0 | -6.0pp; p=0.2101; n=100 | 0.02248 | 32 | 94/60GiB | 225G/36G |

동일 미러 Kiwi 대조 R4-K − R4-X: -6.0pp; p=0.2101; n=100.
원본 파일 색인 BM25 ablation R4 − R0: +3.0pp; p=0.6476; n=100.

### 사용량 및 실행 시간
| arm | qwen3.7-plus 확인 토큰 | qwen3.8-max 확인 토큰 | 실제 호출(관측) | 캐시 적중(관측) | 사용량 미확인 호출(관측) | LangSmith 신규 미등록 확인 / 등록 미확인 | 신규 Agent 실행 시간 | 채점 실행 시간 | 시각(KST) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| [R0 사용량](R0/dev.agent.usage-reconciled.json) | 6,111,138 | 34,318 | 855 | 216 | 2 | 521 / 26 | 10.12분 | 0.33분 | 15:08:13–15:19:01 |
| [R4 사용량](R4/dev.agent.usage-reconciled.json) | 6,019,965 | 36,346 | 877 | 155 | 3 | 521 / 0 | 7.63분 | 0.33분 | 15:08:21–15:16:48 |
| [R4-X 사용량](R4-X/dev.agent.usage-reconciled.json) | 6,040,559 | 35,834 | 886 | 140 | 6 | 567 / 14 | 9.54분 | 0.32분 | 15:08:37–15:19:01 |
| [R4-K 사용량](R4-K/dev.agent.usage-reconciled.json) | 5,094,817 | 36,447 | 791 | 135 | 2 | 412 / 0 | 6.84분 | 0.31분 | 15:08:50–15:16:31 |

- R0: [질문별 CSV](R0/dev.agent.question-usage.csv), [통계·비용](R0/dev.agent.stats.json), [검증](R0/dev.agent.validation.json), [동시 실행 이력](R0/dev.agent.jsonl.concurrency.jsonl), [실행 전 자원](R0/dev.agent.resources.before.txt)
- R4: [질문별 CSV](R4/dev.agent.question-usage.csv), [통계·비용](R4/dev.agent.stats.json), [검증](R4/dev.agent.validation.json), [동시 실행 이력](R4/dev.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4/dev.agent.resources.before.txt)
- R4-X: [질문별 CSV](R4-X/dev.agent.question-usage.csv), [통계·비용](R4-X/dev.agent.stats.json), [검증](R4-X/dev.agent.validation.json), [동시 실행 이력](R4-X/dev.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4-X/dev.agent.resources.before.txt)
- R4-K: [질문별 CSV](R4-K/dev.agent.question-usage.csv), [통계·비용](R4-K/dev.agent.stats.json), [검증](R4-K/dev.agent.validation.json), [동시 실행 이력](R4-K/dev.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4-K/dev.agent.resources.before.txt)

## test 결과
| arm | n / 근거 있는 n | hit_all | hit_any | correct (95% CI) | partial | 실패 | G2 대비 Δ·p | 알려진 US$/문항 | 최대 동시 실행 | Mem 전체/가용 | 디스크 전체/가용 |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|---|
| [R0](R0/test.agent.result.json) | 200/170 | 79/170 | 139/170 | 126/200 (63.0%; 56.1–69.4%) | 45/200 | 2 | +9.5pp; p=0.003378; n=200 | 0.01250 | 32 | 94/66GiB | 225G/47G |
| [R4](R4/test.agent.result.json) | 200/170 | 75/170 | 143/170 | 132/200 (66.0%; 59.2–72.2%) | 45/200 | 0 | +12.5pp; p=0.0001122; n=200 | 0.01410 | 32 | 94/63GiB | 225G/47G |
| [R4-X](R4-X/test.agent.result.json) | 200/170 | 77/170 | 143/170 | 135/200 (67.5%; 60.7–73.6%) | 40/200 | 0 | +14.0pp; p=2.463e-07; n=200 | 0.01426 | 32 | 94/57GiB | 225G/47G |
| [R4-K](R4-K/test.agent.result.json) | 200/170 | 76/170 | 137/170 | 125/200 (62.5%; 55.6–68.9%) | 50/200 | 0 | +9.0pp; p=0.007916; n=200 | 0.02570 | 32 | 94/61GiB | 225G/47G |

동일 미러 Kiwi 대조 R4-K − R4-X: -5.0pp; p=0.05248; n=200.
원본 파일 색인 BM25 ablation R4 − R0: +3.0pp; p=0.3771; n=200.

### 사용량 및 실행 시간
| arm | qwen3.7-plus 확인 토큰 | qwen3.8-max 확인 토큰 | 실제 호출(관측) | 캐시 적중(관측) | 사용량 미확인 호출(관측) | LangSmith 신규 미등록 확인 / 등록 미확인 | 신규 Agent 실행 시간 | 채점 실행 시간 | 시각(KST) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| [R0 사용량](R0/test.agent.usage-reconciled.json) | 5,371,301 | 74,912 | 1,321 | 229 | 6 | 1,321 / 0 | 23.76분 | 0.95분 | 15:21:47–15:46:54 |
| [R4 사용량](R4/test.agent.usage-reconciled.json) | 6,126,214 | 79,118 | 1,374 | 205 | 8 | 1,374 / 0 | 15.58분 | 0.88분 | 15:22:06–15:39:48 |
| [R4-X 사용량](R4-X/test.agent.usage-reconciled.json) | 6,200,129 | 80,511 | 1,377 | 200 | 8 | 1,377 / 0 | 14.81분 | 0.86분 | 15:23:20–15:39:47 |
| [R4-K 사용량](R4-K/test.agent.usage-reconciled.json) | 11,535,704 | 88,449 | 1,692 | 214 | 13 | 1,692 / 0 | 22.27분 | 0.97분 | 15:22:35–15:46:55 |

- R0: [질문별 CSV](R0/test.agent.question-usage.csv), [통계·비용](R0/test.agent.stats.json), [검증](R0/test.agent.validation.json), [동시 실행 이력](R0/test.agent.jsonl.concurrency.jsonl), [실행 전 자원](R0/test.agent.resources.before.txt)
- R4: [질문별 CSV](R4/test.agent.question-usage.csv), [통계·비용](R4/test.agent.stats.json), [검증](R4/test.agent.validation.json), [동시 실행 이력](R4/test.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4/test.agent.resources.before.txt)
- R4-X: [질문별 CSV](R4-X/test.agent.question-usage.csv), [통계·비용](R4-X/test.agent.stats.json), [검증](R4-X/test.agent.validation.json), [동시 실행 이력](R4-X/test.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4-X/test.agent.resources.before.txt)
- R4-K: [질문별 CSV](R4-K/test.agent.question-usage.csv), [통계·비용](R4-K/test.agent.stats.json), [검증](R4-K/test.agent.validation.json), [동시 실행 이력](R4-K/test.agent.jsonl.concurrency.jsonl), [실행 전 자원](R4-K/test.agent.resources.before.txt)

## 전체 300문항 합산
| arm | n / 근거 있는 n | hit_all | hit_any | correct (95% CI) | partial | 실패 | G2 대비 Δ·p | 알려진 US$/문항 | 지연 중앙값 |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|
| R0 | 300/255 | 119/255 | 206/255 | 183/300 (61.0%; 55.4–66.3%) | 73/300 | 5 | +3.3pp; p=0.275; n=300 | 0.01716 | 41.013초 |
| R4 | 300/255 | 116/255 | 213/255 | 192/300 (64.0%; 58.4–69.2%) | 73/300 | 1 | +6.3pp; p=0.02041; n=300 | 0.01811 | 31.745초 |
| R4-X | 300/255 | 120/255 | 216/255 | 201/300 (67.0%; 61.5–72.1%) | 63/300 | 0 | +9.3pp; p=9.021e-05; n=300 | 0.01822 | 28.020초 |
| R4-K | 300/255 | 117/255 | 201/255 | 185/300 (61.7%; 56.1–67.0%) | 82/300 | 0 | +4.0pp; p=0.148; n=300 | 0.02463 | 36.766초 |

전체 표본 대응 비교 R4-K − R4-X: -5.3pp; p=0.01385; n=300; R4 − R0: +3.0pp; p=0.2624; n=300. 동결 후 test 결과를 별도 우선 확인합니다.

## 계측 주의와 검증
- dev는 R0 정상 S30 29문항, 나머지 각 30문항을 재사용했습니다. R0의 기존 실패 질문은 새 dev 운영 규칙으로 평가했습니다. dev 사용량은 과거 S30 실제 사용량과 확대 실행을 합산하며 신규 실행 시간에는 기존 S30 실행 시간이 포함되지 않습니다.
- 동시 실행 8에서 16·32까지 증설, 429/시간 초과 시 감속, 오류 재시도 한 차례라는 운영 결정에 따랐습니다. 실패 질문은 원시 결과를 보존하고 별도 scoring 파일에서 hit=0, 답변 미채점을 적용했습니다.
- R0/R4 dev Agent는 기존 URL 포함 캐시를 유지하기 위해 direct 경로를 사용했습니다. test에서는 HTTP route와 cache identity를 분리해 모든 신규 Provider 호출을 프록시로 보냈습니다.
- LangSmith 월간 trace 한도 초과 이후 신규 전송을 끄고 로컬 전체 마스킹 추적을 남겼습니다. 미등록 확인과 프로세스 종료로 등록 여부를 알 수 없는 추가 호출을 구분했습니다.
- 프록시 경유 호출은 로깅 프록시의 실제 요청·usage를 우선하고, direct 호출은 원장과 해당 실행 시간 내 완전하게 저장된 캐시 응답을 합산했습니다. 누락 usage는 실측 토큰으로 채우지 않았으며 질문에 귀속 불가한 추가 호출은 usage-reconciled.json에 별도로 기록했습니다.
- R4-K Agent는 색인과 첫 질문만 Kiwi 처리합니다. Agent의 질문 분해·재작성 하위 검색어는 Kiwi를 거치지 않습니다. 검색 전용 비교는 [R4-K F100 보고서](../R4-K/RETRIEVAL.md)를 사용하고 원본 파일 색인 R4와 혼합하지 않습니다.
- 비용 출처: [Alibaba Cloud 국제 가격표](https://www.alibabacloud.com/help/en/model-studio/model-pricing), 사용량 담당자의 2026-12-10 14:15:25 KST 확인 기록 /home/orca/work/qwen-usage/prices.json; 실제 청구액은 미확인입니다.
- 원시 파일·호출 원장·마스킹 추적: /home/orca/work/qwen-exp/results/ALL300/{R0,R4,R4-X,R4-K}/; 캐시 /home/orca/work/qwen-exp/cache/<arm>/. 시험 질문은 동결된 설정으로 한 번 실행했고 결과로 튜닝하지 않았습니다.
- 분할별 구조 검증 8/8 통과; 검증 대상 파일의 키 값 발견 합계 0개. test 설정·프롬프트·입력·색인 설정·기존 dev 결과의 동결 해시 검증은 각 test.agent.validation.json에 있습니다.
- R0 dev: 원장 밖 실제 호출 26건 확인, direct 중단으로 추가 미기록 호출 가능=True; [보정 기록](R0/dev.agent.usage-reconciled.json).
- R0 test: 원장 밖 실제 호출 22건 확인, direct 중단으로 추가 미기록 호출 가능=False; [보정 기록](R0/test.agent.usage-reconciled.json).
- R4 test: 원장 밖 실제 호출 20건 확인, direct 중단으로 추가 미기록 호출 가능=False; [보정 기록](R4/test.agent.usage-reconciled.json).
- R4-X dev: 원장 밖 실제 호출 14건 확인, direct 중단으로 추가 미기록 호출 가능=False; [보정 기록](R4-X/dev.agent.usage-reconciled.json).
- R4-K test: 원장 밖 실제 호출 19건 확인, direct 중단으로 추가 미기록 호출 가능=False; [보정 기록](R4-K/test.agent.usage-reconciled.json).

## 실행 명령
```sh
W=/home/orca/work/qwen-prep; E=/home/orca/work/qwen-exp
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
set -a; . ~/.config/qwen-hackathon.env; set +a
export HOME="$W/home" AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js" MINSYNC_BINARY="$W/tools/bin/minsync"
export AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1
# arm=R0/R4/R4-X/R4-K; split=dev/test; d=$E/results/ALL300/$arm
# ws=$E/ws/$arm (R4-X: KX-B, R4-K: KK-B); field=question (R4-K: question_k)
# golden=golden-dev/test.jsonl (R4-K: 공유 Kiwi 변환 질문 파일)
# dev: 정상 S30 결과를 dev.agent.jsonl에 먼저 복사; test는 새 파일
export QWEN_BASE_URL="http://127.0.0.1:18765/exp:$arm/compatible-mode/v1"
if [ "$split" = dev ] && { [ "$arm" = R0 ] || [ "$arm" = R4 ]; }; then
  unset AGENT_QWEN_BASE_URL
else export AGENT_QWEN_BASE_URL="$QWEN_BASE_URL"; fi
if [ "$split" = test ] && { [ "$arm" = R0 ] || [ "$arm" = R4 ]; }; then
  export AGENT_CACHE_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
else unset AGENT_CACHE_BASE_URL; fi
unset LANGSMITH_API_KEY AGENT_STOP_AT_EPOCH_MS  # test 실행
node experiments/lib/agent_eval.mjs --config "experiments/configs/$arm.json" --ws "$ws" --golden "$golden" --question-field "$field" --sample all --out "$d/$split.agent.jsonl"
python3 experiments/lib/agent_set_metrics.py "$arm" "$split" prepare
python3 experiments/lib/summarize.py "$d/$split.agent.score.jsonl" > "$d/$split.agent.summary.json"
python3 experiments/lib/agent_set_judge.py --golden "/home/orca/data/bootcamp-dummynator-scale/golden-$split.jsonl" "$d/$split.agent.score.jsonl" --arm "$arm" --workers 8 --out "$d/$split.agent.judged.jsonl"
python3 experiments/lib/agent_set_metrics.py "$arm" "$split" finalize
python3 experiments/lib/agent_set_validate.py "$arm" "$split"
python3 experiments/lib/agent_set_statistics.py "$arm" "$split"
```
