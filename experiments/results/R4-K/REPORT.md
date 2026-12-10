# R4-X · R4-K — BM25 Kiwi 비교

동일한 원본 1,062개 문서에서 추출한 글 미러 976개를 사용했습니다. R4-X는 원문 글과 원문 질문, R4-K는 Kiwi로 처리한 글과 질문을 사용합니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R4-X.retrieval | MinSync BM25 검색만 | 100 | 40/85 | 69/85 | — | 206.82ms | 0 | US$0 | 20.74초 |
| R4-K.retrieval | Kiwi 글·질문, MinSync BM25 검색만 | 100 | 44/85 | 62/85 | — | 204.66ms | 0 | US$0 | 20.66초 |
| R4-X | 검색·근거 병합·답 생성 전부 Agent, 원문 미러 BM25 | 30 | 16/26 | 24/26 | 18/30 (partial 8/30) | 21.287초 | qwen3.7-plus 1,407,752 확인(3호출 미확인); qwen3.8-max 10,494 | 가격 미확인 | 17.61분 |
| R4-K | 전부 Agent, Kiwi 글·첫 질문 BM25 | 30 | 14/26 | 19/26 | 19/30 (partial 8/30) | 26.6135초 | qwen3.7-plus 1,722,030; qwen3.8-max 10,774 | 가격 미확인 | 19.09분 |

출처: [검색 전용 F100 및 준비·색인 검증](RETRIEVAL.md), [R4-X 검색 요약](../R4-X/summary.json)·[채점 요약](../R4-X/s30.judge.summary.json), [R4-K 검색 요약](summary.json)·[채점 요약](s30.judge.summary.json). 검색 전용 n=100과 Agent n=30을 섞지 않습니다. Agent S30에서 R4-K는 R4-X보다 hit_all 2문항·hit_any 5문항 적고 correct 1문항 많았습니다. 검색 전용 F100에서는 hit_all 4문항 증가, hit_any 7문항 감소입니다.

## 해석 주의

- Agent가 스스로 만드는 하위 검색어(질문 분해·다시 쓰기)는 Kiwi를 거치지 않습니다. 따라서 R4-K Agent는 **색인과 첫 질문만 Kiwi**이고 하위 검색어는 Kiwi 띄어쓰기가 없는 글로 Kiwi 색인을 찾습니다. 검색 전용 칸이 Kiwi 자체의 효과에 더 가깝습니다.
- Agent에 넘기는 질문이 형태소 띄어쓰기 형태라 답 생성 글투에 영향을 줄 수 있습니다. 채점에는 변환하지 않은 원문 질문과 정답을 사용했습니다(JUDGE-v1).
- Agent 칸은 S30(n=30), 한 문항은 3.3%p입니다. 검색 전용 F100(n=100)과 직접 혼합하지 않습니다. 대조군은 원본 파일 색인 R4가 아니라 동일 미러 글 색인 R4-X입니다.
- 원문 F100 질문 100/100과 S30 질문 30/30에 PJ 번호가 들어 있으므로 PJ 질문의 별도 결과는 각 표본 전체와 동일합니다. Kiwi는 PJ-018을 PJ - 018 형태로 분리합니다.

## Agent S30 실행 및 사용량

| arm | 시작(KST) | 종료(KST) | 동시 문항 수(칸별) | Agent 오류 / 채점 오류 | 실제 Qwen 호출 | 캐시 적중 |
|---|---|---|---:|---|---:|---:|
| R4-X | 14:46:18 | 15:03:54 | 1 | 0/30 · 0/30 | 237 | 29 |
| R4-K | 14:46:18 | 15:05:23 | 1 | 0/30 · 0/30 | 252 | 29 |

두 칸을 동시에 독립 작업 공간에서 실행했습니다. 지연 중앙값은 Agent 호출 시작부터 반환까지이며, 준비·색인 시간은 [별도 기록](RETRIEVAL.md)에 있습니다. [X 실행 시간](../R4-X/timing.json), [K 실행 시간](timing.json). 실행 전 free -g·df -h는 당시 명세에 없어서 기록하지 않았습니다; 완료 후 15:05 기준 Mem total 94GiB/available 66GiB, 디스크 225G/avail 39G를 관측했습니다(확장 실행 전 자원 기록과 구별).

| arm | 모델 | 호출 | 캐시 적중 | 입력 토큰(확인) | 출력 토큰(확인) | 전체 토큰(확인) | 사용량 미확인 호출 |
|---|---|---:|---:|---:|---:|---:|---:|
| R4-X | qwen3.7-plus | 207 | 29 | 1,384,057 | 23,695 | 1,407,752 | 3 |
| R4-X | qwen3.8-max | 30 | 0 | 9,171 | 1,323 | 10,494 | 0 |
| R4-K | qwen3.7-plus | 222 | 29 | 1,689,030 | 33,000 | 1,722,030 | 0 |
| R4-K | qwen3.8-max | 30 | 0 | 9,375 | 1,399 | 10,774 | 0 |

출처: [X usage](../R4-X/usage.json), [K usage](usage.json), 실제 호출 원장 `/home/orca/work/qwen-exp/results/R4-X/agent-calls.jsonl` 및 `R4-K/agent-calls.jsonl`, 각 `qwen.calls.jsonl`. X의 알려진 토큰 합은 1,418,246이고 3개 중단 스트림의 실제 토큰은 미확인입니다. K의 두 모델 합은 1,732,804입니다. 두 칸 모두 당시 300만 토큰 가드를 지켰습니다.

질문별 토큰 및 호출: [X CSV(n=30)](../R4-X/s30.question-usage.csv), [K CSV(n=30)](s30.question-usage.csv). X Agent의 확인된 토큰 평균 46,925.1, 중앙값 19,922.5, 최대 405,887(DEV-005); K Agent 평균 57,401, 중앙값 22,008.5, 최대 292,738(DEV-062)입니다([X 집계](../R4-X/s30.question-usage.summary.json), [K 집계](s30.question-usage.summary.json)). X의 통계는 미확인 호출을 제외한 관측값입니다.

## 검증·명세 차이

- K-prep·두 BM25 색인 및 F100 검증은 모두 통과했습니다. Agent S30 n=30과 원본 gold/path/hit, 새 세션, 채점 및 실제 호출 원장은 X·K 모두 구조 검증을 통과했습니다.
- X는 HTTP 200 스트림 3건이 응답 캡처 중 TimeoutError로 중단되어 usage 및 완전한 응답을 받지 못했습니다. 중단 호출은 재생 불가 기록으로 저장했고 확인된 토큰만 합산했으며, 가드용 82,727토큰 예약 추정량을 실측 사용량에 더하지 않았습니다([X 중단 호출 기록](../R4-X/interrupted-call-audit.json), [X 검증](../R4-X/validation.json)). X는 사용량 완전성 검증이 미통과, K는 전체 검증 통과([K 검증](validation.json))입니다. 중단에도 최종 Agent 답은 반환되어 해당 문항을 수정·재실행 없이 채점했습니다.
- 완전한 Qwen 응답은 SSE 포함 모두 캐시했습니다. 기존 명세의 Agent 내부 캐시 불가 설명과 달리 사용자 작업 지시에 따른 방식입니다.
- 신규 Agent·채점은 로깅 프록시의 별도 라벨 exp:R4-X, exp:R4-K를 사용했습니다. [X 프록시 검증](../R4-X/proxy-verification.json)·[K 프록시 검증](proxy-verification.json)에서 실제 호출·확인된 토큰·사용량 누락 호출 수가 원장과 일치합니다.
- LangSmith 프로젝트 autorag-hackathon, 태그 R4-K 및 R4-X(대조군), 실제 호출 추적 X 237/237·K 252/252 성공, 실패 0. 질문·문서·답변은 자유 텍스트 전체를 마스킹했고, [X trace 검증](../R4-X/trace-verification.json)·[K trace 검증](trace-verification.json)에서 태그·프로젝트·마스킹·usage를 다시 확인했습니다. fetch 캐시와 통합하기 위해 traceLLM을 직접 사용했고 공통 judge.py에는 태그만 더하는 kiwi_judge.py를 사용했습니다.
- 당시 명세대로 각각 n=30을 실행했습니다. 색인이나 Agent의 하위 검색어 처리·답 생성 프롬프트를 튜닝하지 않았고 원본 색인·서비스 코드도 바꾸지 않았습니다.

## 실행 명령

```sh
W=/home/orca/work/qwen-prep
E=/home/orca/work/qwen-exp
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"
# 각각 별도 프로세스에서 a=X 또는 K, field=question 또는 question_k
export AGENT_QWEN_BASE_URL="http://127.0.0.1:18765/exp:R4-$a/compatible-mode/v1"
export QWEN_BASE_URL="$AGENT_QWEN_BASE_URL"
node experiments/lib/agent_eval.mjs --config "experiments/configs/R4-$a.json" --ws "$E/ws/K$a-B" --golden "$E/kiwi/questions.k.jsonl" --question-field "$field" --sample experiments/lib/sample30.txt --out "$E/results/R4-$a/s30.jsonl"
python3 experiments/lib/summarize.py "$E/results/R4-$a/s30.jsonl"
python3 experiments/lib/kiwi_judge.py "$E/results/R4-$a/s30.jsonl"
python3 experiments/lib/agent_question_usage.py "R4-$a"
python3 experiments/lib/kiwi_finalize.py "R4-$a"
python3 experiments/lib/validate_agent_arm.py "R4-$a"
```

원시 결과와 캐시: `/home/orca/work/qwen-exp/results/R4-X/`, `/home/orca/work/qwen-exp/results/R4-K/`, 각 `cache/R4-X/`, `cache/R4-K/`. 원본 n=30 결과는 300문항 확대 평가와 분리 보존합니다.
