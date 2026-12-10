# R4 — AutoRAG Agent BM25 단독 평가 (S30, n=30)

2026-12-10 14:29:22–14:38:54 KST. R0와 동일한 1,062개 문서, 동일한 S30(n=30), 동일한 Agent·생성·채점 설정에서 SPLADE만 끄고 평가했습니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R4 | 검색·근거 병합·답 생성 전부 `AutoRAGAgent.searchDocuments` (BM25만, 재색인) | 30 | 15/26 | 22/26 | 17/30 (partial 8/30) | 21.2365초 | qwen3.7-plus 1,455,261; qwen3.8-max 10,278 | 가격 미확인 | 9.55분 |
| R0 (비교) | 검색·근거 병합·답 생성 전부 `AutoRAGAgent.searchDocuments` (SPLADE+BM25) | 30 | 12/26 | 20/26 | 17/30 (partial 9/30) | 20.032초 | qwen3.7-plus 1,331,525; qwen3.8-max 10,041 | 가격 미확인 | 8.11분 |

- 출처: `/home/orca/work/qwen-exp/results/R4/s30.jsonl` → `experiments/lib/summarize.py` → [summary.json](summary.json), `s30.judged.jsonl` → [s30.judge.summary.json](s30.judge.summary.json). R0는 [R0/REPORT.md](../R0/REPORT.md) 실측값입니다. 검색 지표는 근거 있는 26문항, 답 정확도는 전체 S30(n=30) 기준입니다.
- 이 표본에서 BM25 단독 R4는 R0보다 hit_all이 3문항, hit_any가 2문항 많았지만, 두 설정의 correct는 모두 17/30이었습니다. R4는 Agent 오류 0/30, 채점 오류 0/30입니다. R0 Agent 오류는 1/30입니다. 근거 파일 recall은 두 설정 모두 0.490입니다.
- R4의 중앙 지연은 21.2365초로 R0보다 1.2045초 길었습니다. 두 실행 모두 캐시 적중을 포함하며 병렬 실행 중 시스템 부하가 달랐을 수 있습니다. 동일 S30(n=30)에서 측정한 값이며, 이 결과만으로 전체 문항의 우열이나 지연 차이의 원인을 단정하지 않습니다.

### 질문 유형별 결과 (S30, n=30)

| 유형 | n | hit_all | hit_any | correct | partial | wrong |
|---|---:|---|---|---:|---:|---:|
| fact | 12 | 11/12 | 11/12 | 9 | 2 | 1 |
| relation | 6 | 1/6 | 4/6 | 2 | 4 | 0 |
| unanswerable | 4 | — | — | 4 | 0 | 0 |
| trap | 3 | 1/3 | 3/3 | 2 | 1 | 0 |
| summary | 3 | 0/3 | 2/3 | 0 | 1 | 2 |
| confidential | 2 | 2/2 | 2/2 | 0 | 0 | 2 |

출처: [검색 유형별 집계](summary.json), [답변 채점 유형별 집계](s30.judge.summary.json). correct 17, partial 8, wrong 5, 채점 오류 0입니다.

## 재색인 및 설정 검증

- `experiments/configs/R4.json`에서 R0의 `minSync.sparse.id`만 `none`으로 변경했습니다. Librarian 2.16.4의 `minsync/embedder-config.d.ts`는 `NONE_SPARSE_ID = "none"`을 SPLADE 비활성화 예약값으로 정의합니다.
- 별도 작업 공간 `/home/orca/work/qwen-exp/ws/R4`에 새로 색인했습니다. 실제 [index.config.toml](index.config.toml)은 embedder.id=none, sparse.id=none, BM25 enabled=true, language=multilingual, max_chunk_size=4096이며 [index.cursor.json](index.cursor.json)의 sparse_id는 null입니다.
- 최초 R4 색인은 986개 파일을 파싱·동기화했고 성공했습니다. 원본 R0 색인의 파싱 결과와 비교한 986개 공통 경로 모두에서 SHA-256이 동일했고, MinSync cursor의 manifest_hash 및 chunk_schema_id도 일치합니다([parsed-comparison.json](parsed-comparison.json), [index-verification.json](index-verification.json)). 원본 문서 1,062개 중 기존 파서가 처리한 결과를 동일하게 사용한 비교입니다.
- 재색인 시 키를 제거한 프로세스에서 로컬 색인을 만들었습니다. Qwen 호출 없이 실행했으며, 색인 내부 소요 시간 27,745ms, 프로세스 실행 시간 31.03초입니다([index-result.json](index-result.json), [timing.json](timing.json)). 기존과 동일하게 OCR 필요 PDF 및 설치되지 않은 fsearch·Jikji 관련 경고가 남았고, 파싱 결과를 바꾸지 않았습니다.

## 실행 환경·명령

브랜치 `kodonghui/retrieval-exp`, Node v24.22.3, AutoRAG Librarian 2.16.4. R0와 함께 쓰는 `agent_eval.mjs`로 topK 5와 전체 documents scope, 질문당 120초 타임아웃, qwen3.7-plus(temperature 0, thinking off)를 사용했습니다. 별도 작업 공간 2개를 사용하고 문항마다 새 프로세스·세션·memoryPath를 사용했습니다. 채점은 qwen3.8-max, JUDGE-v1입니다.

```sh
W=/home/orca/work/qwen-prep
O=/home/orca/work/qwen-exp/results/R4
WS=/home/orca/work/qwen-exp/ws/R4
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"
/usr/bin/time -f '%e' -o "$O/index.wall_seconds" env -u QWEN_API_KEY -u LANGSMITH_API_KEY node experiments/lib/agent_index_r4.mjs "$WS" "$O"
cp -a "$WS" "$WS-b"
# 키는 호스트 HOME의 환경 변수 로더로만 읽는다.
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
/usr/bin/time -f '%e' -o "$O/agent.wall_seconds" node experiments/lib/agent_eval.mjs --config experiments/configs/R4.json --ws "$WS" --ws2 "$WS-b" --sample experiments/lib/sample30.txt --out "$O/s30.jsonl"
python3 experiments/lib/summarize.py "$O/s30.jsonl" > "$O/summary.json"
cp "$O/agent-usage.json" "$O/usage.json"
export QWEN_BASE_URL=http://127.0.0.1:18765/exp:R4/compatible-mode/v1
/usr/bin/time -f '%e' -o "$O/judge.wall_seconds" python3 experiments/lib/judge.py "$O/s30.jsonl"
python3 experiments/lib/agent_question_usage.py R4
python3 experiments/lib/validate_agent_arm.py R4 > "$O/validation.json"
```

| 단계 | 시작(KST) | 종료(KST) | 실행 시간 |
|---|---|---|---:|
| 재색인 | 14:29:22 | 14:29:53 | 31.03초 |
| Agent S30(n=30) | 14:30:21 | 14:38:26 | 485.13초 |
| 채점 S30(n=30) | 14:38:38 | 14:38:54 | 16.57초 |
| 전체 경과 | 14:29:22 | 14:38:54 | 572.90초 |

출처: [timing.json](timing.json), [s30.judge.timing.json](s30.judge.timing.json). 전체 경과 시간에는 재색인, 작업 공간 복사·설정 확인, Agent 및 채점 실행 간 간격과 실행 시간이 포함되어 있습니다.

## Qwen 사용량

| 모델 | 실제 호출 | 캐시 적중 | 입력 토큰 | 출력 토큰 | 전체 토큰 |
|---|---:|---:|---:|---:|---:|
| qwen3.7-plus | 213 | 29 | 1,428,948 | 26,313 | 1,455,261 |
| qwen3.8-max | 30 | 0 | 8,949 | 1,329 | 10,278 |
| 합계 | 243 | 29 | 1,437,897 | 27,642 | 1,465,539 |

출처: [usage.json](usage.json), `/home/orca/work/qwen-exp/results/R4/agent-calls.jsonl` 및 `qwen.calls.jsonl`. 실제 provider 응답의 usage만 합산했으며, 캐시 재사용 27,956토큰은 실제 호출량에 더하지 않았습니다. 토큰 300만 제한 미초과, 가격 미확인입니다.

### 질문당 사용량 (S30, n=30)

- qwen3.7-plus: 평균 48,508.7토큰/문항, 중앙값 19,710.5토큰, 최소 15,860토큰, 최대 301,594토큰(DEV-022).
- qwen3.8-max: 평균 342.6토큰/문항, 중앙값 314.5토큰.
- 두 모델 합계: 평균 48,851.3토큰/문항, 중앙값 20,063.5토큰, 최대 302,091토큰(DEV-022). 질문별 사용량 합계와 arm 사용량이 일치합니다([s30.question-usage.summary.json](s30.question-usage.summary.json)).
- unanswerable 4문항의 Agent 토큰은 951,798/1,455,261(65.4%)이며 나머지 26문항의 평균은 19,364.0토큰입니다([질문별 CSV](s30.question-usage.csv)). R0의 qwen3.7-plus 질문당 평균은 44,384.2토큰, 중앙값 20,596토큰(n=30, [R0 질문별 집계](../R0/s30.question-usage.summary.json))이었습니다. R4 평균은 늘었지만 중앙값은 줄었고, unanswerable 4문항은 실제 Agent Qwen 호출 14~24회로 다른 유형보다 많았습니다.

| 질문 ID | 유형 | qwen3.7-plus 실제 토큰 | qwen3.8-max 실제 토큰 | 합계 | Agent 호출/캐시 적중 |
|---|---|---:|---:|---:|---:|
| DEV-005 | unanswerable | 280,548 | 469 | 281,017 | 20/1 |
| DEV-010 | fact | 18,953 | 273 | 19,226 | 6/0 |
| DEV-011 | summary | 18,815 | 359 | 19,174 | 6/1 |
| DEV-022 | unanswerable | 301,594 | 497 | 302,091 | 24/1 |
| DEV-024 | relation | 21,124 | 371 | 21,495 | 5/1 |
| DEV-027 | trap | 20,797 | 437 | 21,234 | 5/1 |
| DEV-028 | relation | 18,102 | 421 | 18,523 | 5/1 |
| DEV-033 | fact | 16,320 | 355 | 16,675 | 5/1 |
| DEV-037 | summary | 20,517 | 415 | 20,932 | 5/1 |
| DEV-039 | relation | 17,809 | 399 | 18,208 | 5/1 |
| DEV-041 | confidential | 19,188 | 295 | 19,483 | 5/1 |
| DEV-047 | fact | 22,651 | 266 | 22,917 | 5/1 |
| DEV-048 | relation | 18,517 | 302 | 18,819 | 6/1 |
| DEV-051 | fact | 23,835 | 437 | 24,272 | 5/1 |
| DEV-052 | fact | 22,744 | 265 | 23,009 | 5/1 |
| DEV-062 | unanswerable | 198,336 | 335 | 198,671 | 18/1 |
| DEV-063 | trap | 21,349 | 306 | 21,655 | 5/1 |
| DEV-065 | fact | 23,123 | 297 | 23,420 | 5/1 |
| DEV-066 | confidential | 16,550 | 287 | 16,837 | 5/1 |
| DEV-069 | fact | 22,424 | 263 | 22,687 | 5/1 |
| DEV-070 | fact | 17,667 | 262 | 17,929 | 5/1 |
| DEV-075 | unanswerable | 171,320 | 478 | 171,798 | 14/1 |
| DEV-076 | fact | 15,860 | 267 | 16,127 | 5/1 |
| DEV-077 | relation | 17,988 | 315 | 18,303 | 6/1 |
| DEV-078 | summary | 19,850 | 385 | 20,235 | 6/1 |
| DEV-080 | fact | 16,956 | 281 | 17,237 | 5/1 |
| DEV-081 | relation | 16,682 | 303 | 16,985 | 6/1 |
| DEV-082 | fact | 20,100 | 314 | 20,414 | 5/1 |
| DEV-083 | fact | 15,971 | 303 | 16,274 | 5/1 |
| DEV-092 | trap | 19,571 | 321 | 19,892 | 6/1 |

## LangSmith·검증 및 명세 차이

- LangSmith 프로젝트 `autorag-hackathon`, 태그 R4. 실제 Agent 호출 213/213, 채점 호출 30/30 추적 성공, 실제 호출 추적 실패 0 및 캐시 재사용 추적 0. 질문·근거·모델 답변은 본문 전체를 마스킹했습니다. [trace-verification.json](trace-verification.json)은 실제 run의 프로젝트·태그·마스킹·usage를 다시 확인한 기록입니다.
- 평가 도중 공용 로거가 제공되었습니다. Agent 실행은 URL을 캐시 키에 포함한 상태로 진행 중이어서 주소를 변경하거나 재시작하지 않았습니다. 새 채점 실행은 URL을 캐시 키에 포함하지 않으므로 공용 로거 `exp:R4`를 경유했습니다. [proxy-verification.json](proxy-verification.json)에서 HTTP 200 30/30, qwen3.8-max 입력 8,949·출력 1,329토큰이 로컬 채점 원장과 일치함을 확인했습니다. 두 경로는 같은 Qwen upstream입니다.
- [validation.json](validation.json): S30(n=30) 고정 ID·유형·근거, 상위 5개 이내 문서 경로, hit 재계산, 독립 세션 30개, 실제 Qwen 호출별 usage, Agent·채점 응답 캐시, 채점 집계 및 300만 토큰 제한 검증 모두 통과했습니다. 결과·캐시·세션 파일 401개에서 키 값 발견 0개입니다.
- 명세에는 Agent 내부 호출을 캐시하지 못한다고 되어 있으나, 작업 지시에 따라 R0와 같은 fetch 스트리밍 응답 캐시를 사용했습니다. 공통 `wrapFetchForQwen` 대신 이 fetch 가로채기에서 중복 없이 `traceLLM`을 직접 호출했습니다. R4 자체의 추적 실패·Agent 호출 오류·채점 오류는 없습니다.
- 그 외 R4 검색 설정·표본·생성·채점은 명세와 일치합니다. F100과 Kiwi 변형 R4-K는 이 작업에서 실행하지 않았으며, 서비스 코드나 문서는 변경하지 않았습니다.

원시 결과·실행 로그·캐시는 `/home/orca/work/qwen-exp/results/R4/` 및 `/home/orca/work/qwen-exp/cache/R4/`에 보관하고 이 저장소에는 요약·검증·사용량·시간 및 질문별 토큰 기록을 남깁니다.
