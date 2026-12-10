# R0 — AutoRAG Agent 기본 검색·답변 평가 (S30, n=30)

2026-12-10 14:19:05–14:27:12 KST. 문서 1,062개와 고정 표본 S30(n=30)을 사용했습니다. 검색 지표는 근거가 있는 26문항, 답 정확도는 전체 30문항 기준입니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R0 | 검색·근거 병합·답 생성 전부 `AutoRAGAgent.searchDocuments` | 30 | 12/26 | 20/26 | 17/30 (partial 9/30) | 20.032초 | qwen3.7-plus 1,331,525; qwen3.8-max 10,041 | 가격 미확인 | 8.11분 |
| R0 retrieval-only (S30) | AutoRAG Lite 검색만, 기존 A 결과에서 S30 추출 | 30 | 11/26 | 19/26 | — | 1.384초 | 0 | US$0 (Qwen API) | 별도 실행 없음 |
| R0 retrieval-only (기존 A, F100 참고) | AutoRAG Lite 검색만 | 100 | 34/85 | 57/85 | — | 1.3885초 | 0 | US$0 (Qwen API) | 2.41분(topK 5) |

- R0 n=30 검색: `/home/orca/work/qwen-exp/results/R0/s30.jsonl` → `experiments/lib/summarize.py` → [summary.json](summary.json). 답 정확도: `s30.judged.jsonl` → [s30.judge.summary.json](s30.judge.summary.json) (correct 17, partial 9, wrong 4, 채점 오류 0).
- R0 retrieval-only S30(n=30): `/home/orca/work/qwen-exp/results/A/dev.top5.jsonl`에서 고정 표본 ID 30개만 추출하여 같은 요약 도구로 계산한 [retrieval-only-s30.summary.json](retrieval-only-s30.summary.json). 동일 표본에서 hit_all·hit_any는 각각 한 문항 증가했으며, Agent 경로의 중앙 지연은 길어졌습니다. Agent 반환 문서는 답변 근거로 검증되어 반환된 문서로, Lite의 순수 검색 후보와 의미가 다릅니다.
- 이전 A 결과 전체(n=100)는 [A/summary.json](../A/summary.json), [A/timing.json](../A/timing.json)에서 옮겼습니다. 상위 50문서 후보 안의 recall은 별도 기준(n=100, hit_all 56/85·hit_any 80/85, [A/summary50.json](../A/summary50.json))으로 topK 5 결과와 섞지 않았습니다.
- 지연은 Agent 호출 시작부터 응답 반환까지 측정했으며, LangSmith 전송 대기는 포함하지 않습니다. R0 전체 경과 486.81초(8.11분)는 Agent 실행 461.98초와 채점 실행 14.62초 및 두 실행 사이의 간격입니다([timing.json](timing.json)).

### 질문 유형별 결과 (S30, n=30)

| 유형 | n | hit_all | hit_any | correct | partial | wrong |
|---|---:|---|---|---:|---:|---:|
| fact | 12 | 9/12 | 9/12 | 10 | 2 | 0 |
| relation | 6 | 1/6 | 6/6 | 2 | 4 | 0 |
| unanswerable | 4 | — | — | 3 | 0 | 1 |
| trap | 3 | 0/3 | 3/3 | 2 | 1 | 0 |
| summary | 3 | 0/3 | 0/3 | 0 | 2 | 1 |
| confidential | 2 | 2/2 | 2/2 | 0 | 0 | 2 |

출처: [검색 유형별 집계](summary.json), [답변 채점 유형별 집계](s30.judge.summary.json). 표본 n=30이며, 전체 100문항의 정확도로 일반화하지 않습니다.

## 실행 환경·명령

- 브랜치 `kodonghui/retrieval-exp`, Node v24.22.3, AutoRAG Librarian 2.16.4. `experiments/configs/R0.json`: maxChunkSize 4096, embedder none, sparse native:nlpai-lab/KURE-Sparse-nano, BM25 multilingual, rerank false.
- 원본 색인을 새로 만들거나 수정하지 않고 `cp -a /home/orca/work/qwen-prep/index/bootcamp1062/ws /home/orca/work/qwen-exp/ws/R0` 및 `cp -a /home/orca/work/qwen-prep/index/bootcamp1062/ws /home/orca/work/qwen-exp/ws/R0-b`로 별도 작업 공간 2개를 만들었습니다. 각 질문은 새 프로세스, 독립 memoryPath, persistPiSessions=false의 새 Agent 세션에서 실행했습니다.
- `agent-gate/gate.mjs`의 기본 옵션을 유지하고, 질문마다 전체 documents scope와 topK 5 및 120초 타임아웃을 적용했습니다. qwen3.7-plus의 thinking을 끄고 temperature 0으로 요청했으며 Agent 자체 지시문을 변경하지 않았습니다. 반환 문서는 0~5개로 부족한 문서를 추가하지 않았습니다.

```sh
W=/home/orca/work/qwen-prep
O=/home/orca/work/qwen-exp/results/R0
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"
/usr/bin/time -f '%e' -o "$O/agent.wall_seconds" node experiments/lib/agent_eval.mjs --config experiments/configs/R0.json --ws /home/orca/work/qwen-exp/ws/R0 --ws2 /home/orca/work/qwen-exp/ws/R0-b --sample experiments/lib/sample30.txt --out "$O/s30.jsonl"
python3 experiments/lib/summarize.py "$O/s30.jsonl" > "$O/summary.json"
cp "$O/agent-usage.json" "$O/usage.json"
/usr/bin/time -f '%e' -o "$O/judge.wall_seconds" python3 experiments/lib/judge.py "$O/s30.jsonl"
python3 experiments/lib/validate_agent_arm.py R0 > "$O/validation.json"
```

- Agent: 14:19:05–14:26:47 KST. 채점(JUDGE-v1, qwen3.8-max): 14:26:57–14:27:12 KST. 전체 시작·종료 시각 및 실행 시간은 [timing.json](timing.json)에 있고, 채점 단계의 상세 시각은 [s30.judge.timing.json](s30.judge.timing.json)에 있습니다.

## Qwen 사용량 및 LangSmith

| 모델 | 실제 호출 | 캐시 적중 | 입력 토큰 | 출력 토큰 | 전체 토큰 |
|---|---:|---:|---:|---:|---:|
| qwen3.7-plus | 195 | 29 | 1,307,790 | 23,735 | 1,331,525 |
| qwen3.8-max | 30 | 0 | 8,697 | 1,344 | 10,041 |
| 합계 | 225 | 29 | 1,316,487 | 25,079 | 1,341,566 |

출처: [usage.json](usage.json), Agent 호출 원장 `/home/orca/work/qwen-exp/results/R0/agent-calls.jsonl`, 채점 호출 원장 `qwen.calls.jsonl`. 실제 호출 토큰을 합산하고 캐시에서 다시 사용한 27,956토큰은 청구량에 더하지 않았습니다. 토큰 300만 제한을 넘지 않았습니다. 가격은 공식 확인하지 않았습니다.

- 모든 실제 Qwen 응답을 `/home/orca/work/qwen-exp/cache/R0/`에 캐시했습니다. Agent의 스트리밍 응답은 복제하여 원본 SSE와 usage를 저장하고, 동일 요청은 캐시로 반환합니다. Agent 캐시 키는 SHA-256(model + LF + AGENT-2.16.4-v1 + LF + URL + LF + 요청 JSON), 채점은 공통 JUDGE-v1 캐시입니다.
- LangSmith 프로젝트 `autorag-hackathon`, 태그 R0: 실제 Agent 호출 195/195, 채점 호출 30/30 추적 성공; 실제 호출 추적 실패 0. [trace-verification.json](trace-verification.json)은 LangSmith에서 run을 다시 읽어 프로젝트·태그·전체 본문 마스킹·usage 일치를 확인한 기록입니다. 질문·근거·답변의 모든 자유 텍스트를 전체 마스킹하여 보냈습니다.
- 검증 [validation.json](validation.json): 고정 S30(n=30), 문서 1,062개, 세션 30개, 근거 경로·hit 계산·호출별 usage·응답 캐시·채점 집계가 모두 일치했습니다. 결과·캐시·세션 파일 370개에서 두 키 값을 검색한 결과 발견 0개였습니다.

## 명세 차이 및 실패

1. 명세에는 Agent 내부 호출은 캐시하지 못한다고 되어 있었으나, 이번 작업 지시에 따라 fetch에서 스트리밍 응답까지 캐시했습니다. 따라서 지연에는 실제 캐시 적중의 효과도 포함됩니다.
2. 캐시·usage 수집과 같은 fetch 가로채기에서 공통 `traceLLM`을 직접 호출했습니다(`wrapFetchForQwen` 이중 설치 없음). 시작 직후 캐시 재사용 2건도 각각 cache_hit=true로 추적되었습니다. 이를 확인한 다음 실제 API 호출만 추적하도록 고쳤으며 검색·모델·채점 설정은 변경하지 않았습니다. LangSmith 사용량 집계 대신 실제 호출 원장 기준으로 토큰을 계산했습니다.
3. Agent는 DEV-075(unanswerable)에서 tool-call-burst 및 no-final-answer 진단을 반환했습니다(Agent 오류 1/30). 반환된 대체 답변을 별도 재실행 없이 채점에 포함했습니다. DEV-075 외 Agent 오류 0/29, 채점 오류 0/30, 실제 Agent Qwen HTTP 200 응답 195/195였습니다. 서비스 문서나 코드는 수정하지 않았습니다.
4. S30(n=30) 비교를 위해 예전 A에서 같은 표본을 추가 추출했고, 기존 F100(n=100)은 참고 줄로만 남겼습니다. R0 Agent F100은 실행하지 않았습니다.

원시 결과·실행 로그·캐시는 `/home/orca/work/qwen-exp/results/R0/` 및 `/home/orca/work/qwen-exp/cache/R0/`에 보관하고, 이 저장소에는 요약·검증·사용량·시간 기록만 남깁니다.
