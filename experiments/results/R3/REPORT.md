# R3 — AutoRAG Agent 검색과 지식 그래프 결합 (S30, n=30)

2026-12-10 14:47:29–14:49:15 KST. 문서 1,062개, 고정 표본 S30(n=30), 완료된 지식 표 v2의 3,831행을 사용했습니다. R0의 검색 결과를 재사용하고 Agent 밖에서 지식 그래프 후보와 RRF로 결합했습니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별, 신규 호출) | 비용 | 걸린 시간 |
|---|---|---:|---|---|---|---|---|---|---|
| **R3 (b)** | R0 Agent 검색 결과 + 지식 그래프 RRF(top5, Agent 밖 결합), GEN-v1 재생성 | 30 | **14/26** | **25/26** | **20/30 (partial 6/30)** | 24.239초(R0 기록+추가 실측); 추가분 2.886초 | qwen3.7-plus 104,143; qwen3.8-max 9,956 | 가격 미확인 | 1.76분 |
| R3 (a) | 같은 RRF 검색 결과, R0 Agent 답변과 채점 그대로 | 30 | 14/26 | 25/26 | 17/30 (partial 9/30) | 20.033초(R0 기록+그래프 실측); 추가분 0.790ms | 신규 호출 0 | US$0(신규 Qwen API) | 그래프 준비 0.101초 |
| R3-tool | Agent 안에 `kg_lookup` 도구 등록(실제 2/30문항 호출); Agent 검색·답변 그대로 | 30 | 13/26 | 21/26 | 19/30 (partial 8/30, 미채점 1/30) | 22.592초 | qwen3.7-plus 1,691,060(1호출 usage 미확인); qwen3.8-max 10,097 | 가격 미확인 | 8.91분 |
| R0 (비교) | 검색·근거 병합·답 생성 전부 AutoRAG Agent | 30 | 12/26 | 20/26 | 17/30 (partial 9/30) | 20.032초 | qwen3.7-plus 1,331,525; qwen3.8-max 10,041 | 가격 미확인 | 8.11분 |

- 검색 지표는 근거 있는 26문항, 답 정확도는 전체 30문항 기준입니다. 출처: [R3 검색 집계](s30.summary.json), [R3 채점 집계](s30.judge.summary.json), [Agent 답변 재사용 검색 집계](s30.agent-answer.summary.json), [Agent 답변 재사용 채점 집계](s30.agent-answer.judge.summary.json), [R0 결과](../R0/REPORT.md).
- R0와 비교해 hit_all은 2문항, hit_any는 5문항 늘었습니다. 근거 파일 recall은 30/49(0.612)입니다. R3 (b)의 correct는 20/30, partial은 6/30, wrong은 4/30입니다. R3 (a)의 답변은 바꾸지 않았으므로 채점도 R0와 같습니다. (b)는 답 생성 방식도 달라졌으므로 correct 차이를 그래프만의 효과로 해석하지 않습니다.
- R3 (b)의 지연 중앙값 24.239초는 **문항별 R0 Agent 기록 시간에 이번 그래프·근거 조회·생성 실측 시간을 더한 값**이며, 전체 경로를 새로 실행한 실측 지연이 아닙니다. 이번 실행의 추가분 중앙값은 2.886초, 이 중 생성 단계 2.885초, 그래프·RRF·파싱 근거 조회 0.790ms입니다. 단계별 중앙값의 합이 전체 문항별 합산 중앙값과 항상 같지는 않습니다. 채점과 LangSmith 전송 대기는 지연에서 제외했습니다. [시간 기록](timing.json).
- 표의 토큰 및 실행 시간은 각 arm의 신규 호출·실행만 포함합니다. R0의 기존 Agent 사용량까지 같은 경로의 소비량으로 계산하면 (b)는 qwen3.7-plus 1,435,668토큰(1,331,525+104,143), 최종 답 채점 qwen3.8-max 9,956토큰입니다. 기존 R0 채점은 (b)의 신규 Qwen 사용량에 합산하지 않았습니다. R3-tool의 지연은 별도로 새로 실행한 Agent 실측이며, 상세 결과와 중단된 호출은 아래에 기록했습니다.

### 질문 유형별 결과 (R3 b, S30 n=30)

| 유형 | n | hit_all | hit_any | correct | partial | wrong |
|---|---:|---|---|---:|---:|---:|
| fact | 12 | 11/12 | 11/12 | 10 | 1 | 1 |
| relation | 6 | 1/6 | 6/6 | 2 | 4 | 0 |
| unanswerable | 4 | — | — | 4 | 0 | 0 |
| trap | 3 | 0/3 | 3/3 | 3 | 0 | 0 |
| summary | 3 | 0/3 | 3/3 | 0 | 1 | 2 |
| confidential | 2 | 2/2 | 2/2 | 1 | 0 | 1 |

출처: [검색 집계](s30.summary.json), [채점 집계](s30.judge.summary.json). 생성 오류 0/30, 채점 오류 0/30입니다. R0의 DEV-075에서 발생한 Agent 오류(tool-call-burst, no-final-answer) 1건과 빈 문서 목록은 그대로 입력에 남겼으며, 해당 질문의 후보는 그래프에서 얻었습니다. n=30 결과를 전체 100문항의 결과로 일반화하지 않습니다.

## 지식 그래프와 검색 설정

- 지식 표 원본: `/home/orca/work/qwen-prep/kt-bootcamp-v2/rows.jsonl`. 평가 시작(14:47 KST) 때 확인한 `stats.json`과 `run.out`의 완료 기록이 일치했습니다(입력 986개, 실제 추출 호출 967, 캐시 19, 오류 0). 3,831행의 SHA-256은 `7ce8a9d30b2b33a7a5887f47e476ea62bea637d79e9d336963d916cbcee64fe9`입니다. 평가 시작 시 동일 파일을 스냅샷으로 고정했습니다. [입력·그래프 정보](inputs.json).
- 행을 관계 노드로 두고 프로젝트 50개, 항목 8개, 값 376개, 날짜 224개, 원본 문서 976개를 연결했습니다. 동일 값으로 연결된 행과 프로젝트-행-원본 파일 관계를 표준 라이브러리의 dict로 색인했습니다. 추출 표의 원본 파일 경로에 `documents/`를 붙였으며, 모든 경로가 AutoRAG 파싱 결과와 매핑됩니다.
- 질문 안의 `PJ-\d{3}` 정규식 및 표의 2자 이상 값과 정확하게 일치하는 개체를 찾습니다. 명시된 프로젝트를 먼저 선택하고, 값으로 연결된 프로젝트를 포함해 최대 3개까지 확장합니다. S30은 30/30 모두 프로젝트 번호가 직접 등장했고, 추가로 일치한 값은 0/30입니다. 정답·기대 근거·질문의 정답 프로젝트 필드는 검색에 사용하지 않았습니다.
- 같은 프로젝트의 행을 질문과 항목의 서로 다른 단어·한글 음절 2-gram 교집합 개수 내림차순, 날짜 최신순(누락 날짜는 마지막)으로 정렬하고, 동점은 원본 경로·항목·값·행 번호순입니다. 문서는 가장 높은 행 순위에서 한 번만 넣습니다. 각 질문의 그래프 후보 문서는 20~22개, 중앙값 21개였습니다.
- R0 Agent의 실제 반환 문서 순서와 그래프 후보 순위를 RRF(k=60, 순위 1부터)로 합쳤습니다. 문서 점수는 각 목록에 있는 경우 `1/(60+rank)`의 합입니다. 동점은 Agent 순위, 그래프 순위, 문서 경로순이며 각 목록에 없는 순위는 마지막입니다. S30 30문항 모두 상위 5문서가 반환됐습니다.
- GEN-v1에는 결합 순위대로 원본 파일의 AutoRAG 파싱 전체 Markdown을 제공합니다. 상위 5문서는 모두 파싱 결과가 비어 있지 않았고, 선택된 고유 문서 111개의 길이는 245~1,544자였습니다. 지식 표 자체의 값은 생성 근거로 넘기지 않았습니다. 생성기 qwen3.7-plus, 채점기 qwen3.8-max, temperature 0, thinking=false, 지시문은 `lib/prompts.md`의 GEN-v1/JUDGE-v1 그대로입니다.
- R0는 `/home/orca/work/qwen-exp/results/R0/s30.jsonl`에서 재사용했습니다. 그래프 후보·결합 점수·순위의 원본 기록은 `/home/orca/work/qwen-exp/results/R3/s30.graph.jsonl`입니다. [입력·그래프 정보](inputs.json)에 R0, 지식 표, 표본, 파싱 원문 해시를 남겼습니다.

## Qwen 사용량, 캐시, 추적 (신규 호출, S30)

| 모델 | 실제 호출 | 캐시 적중 | 입력 토큰 | 출력 토큰 | 전체 토큰 |
|---|---:|---:|---:|---:|---:|
| qwen3.7-plus | 30 | 0 | 101,696 | 2,447 | 104,143 |
| qwen3.8-max | 30 | 0 | 8,617 | 1,339 | 9,956 |
| 합계 | 60 | 0 | 110,313 | 3,786 | 114,099 |

- 출처: [사용량](usage.json), 원본 `qwen.calls.jsonl`, [생성 시간·사용량](s30.generate.timing.json), [채점 시간·사용량](s30.judge.timing.json). 300만 토큰 제한 미초과입니다. 그래프 확장·RRF에는 Qwen 호출이 없고, 완료된 지식 표 추출과 R0 검색은 다시 실행하지 않았습니다.
- 실제 Qwen 응답과 usage 60건 전부를 `/home/orca/work/qwen-exp/cache/R3/`에 저장했습니다. 모든 호출은 지정 프록시 `http://127.0.0.1:18765/exp:R3/compatible-mode/v1`로 전송해 HTTP 200 60/60, 프록시·로컬 모델별 토큰 집계가 일치했습니다. 원래 엔드포인트로 전환하지 않았습니다. [프록시 검증](proxy-verification.json).
- LangSmith 프로젝트 `autorag-hackathon`, 태그 R3, 본문 전체 마스킹. 실제 호출 60/60 추적 전송 성공이며 60/60 run을 다시 읽어 태그·마스킹·usage 일치를 확인했습니다. PII 마스킹으로 일부 캐시 해시 안의 숫자열이 바뀌었으므로 검증 때 동일 마스크를 적용해 대조했습니다. [추적 검증](trace-verification.json).
- [검증 결과](validation.json): 고정 S30, 지식 표 스냅샷, 독립적인 행 순위 계산, RRF 점수와 top5, 원본 파싱 근거, hit 계산, GEN-v1·JUDGE-v1 캐시의 응답과 기록, Agent 답변 재사용, 사용량, 지연 합산, 프록시, LangSmith 모두 일치했습니다. 결과·캐시 파일을 키 값과 대조한 결과 발견 0건입니다.

## 산출물과 실행 명령

작업 공간 브랜치: `kodonghui/retrieval-exp`. 원시 결과: `/home/orca/work/qwen-exp/results/R3/`.

| 결과 파일 | 내용 |
|---|---|
| `kt.rows.jsonl`, `inputs.json` | 완료된 지식 표 스냅샷, 실행 입력 해시·설정 |
| `s30.graph.jsonl` | 질문별 개체, 프로젝트, 행과 문서 후보 순위, R0 순위, RRF 점수·결합 순위 |
| `s30.jsonl`, `s30.judged.jsonl` | R3 (b) 상위 5문서, GEN-v1 답변, JUDGE-v1 채점 |
| `s30.agent-answer.jsonl`, `s30.agent-answer.judged.jsonl` | 같은 검색 결과에 변경 없는 R0 답변 및 채점 |
| `s30.retrieval.jsonl` | 그래프 확장·RRF와 근거 조회만의 실측 시간 |
| `usage.json`, `qwen.calls.jsonl`, `*.timing.json`, `runner.exit` | 호출별 사용량, 실행 시각, 종료 상태 |

```sh
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export PYTHONDONTWRITEBYTECODE=1
export QWEN_BASE_URL=http://127.0.0.1:18765/exp:R3/compatible-mode/v1
O=/home/orca/work/qwen-exp/results/R3
mkdir -p "$O"
date +%s.%N > "$O/start.epoch"
TZ=Asia/Seoul date --iso-8601=ns > "$O/start.kst"
python3 experiments/lib/r3_eval.py --out "$O" --workers 4
python3 experiments/lib/judge.py "$O/s30.jsonl" --arm R3
python3 experiments/lib/summarize.py "$O/s30.jsonl" > "$O/s30.summary.json"
python3 experiments/lib/summarize.py "$O/s30.retrieval.jsonl" > "$O/s30.retrieval.summary.json"
python3 experiments/lib/summarize.py "$O/s30.agent-answer.jsonl" > "$O/s30.agent-answer.summary.json"
date +%s.%N > "$O/end.epoch"
TZ=Asia/Seoul date --iso-8601=ns > "$O/end.kst"
python3 experiments/lib/r3_validate.py
```

위 명령은 S30 실행 기록입니다. 생성 및 채점 실행 종료 코드 0, 검증 통과입니다. 이 시점에는 R0 Agent 입력이 S30만 있어 F100을 수행하지 않았습니다. 이후 사용자 결정에 따른 [dev100·test200 전체 평가](ALL300.md)는 별도로 기록했습니다. 서비스 코드·원본 자료는 변경하지 않았습니다.

## R3-tool — Agent 안의 그래프 도구 연결 평가

2026-12-10 14:50:50–14:59:45 KST. R0와 같은 Librarian 2.16.4의 모델·색인·Agent 지시문·topK 5 설정을 유지하고, 사용자 정의 `AgentTool[]`에 읽기 전용 `kg_lookup(entity)`를 추가했습니다. R3 (b)의 고정 지식 표 스냅샷을 동일하게 사용하며, 프로젝트·값을 찾으면 항목 겹침·날짜순으로 최대 12행과 원본 문서 경로를 반환합니다. Agent 답이나 반환 문서 순위를 외부에서 재작성하지 않았습니다.

- `r3_tool_librarian.mjs`는 공통 실행기의 Agent 생성자에 도구 하나만 추가합니다. `r3_tool_preload.mjs`는 공통 실행기의 Qwen 캐시·usage 수집을 유지하면서 실제 호출만 승인된 로깅 프록시(같은 `exp:R3` 주소)로 전달하고, LangSmith의 R3-tool 태그에 R3를 추가합니다. [실행 설정](tool/config.json).
- n=30 검색 hit_all 13/26, hit_any 21/26, 근거 recall 27/49(0.551), 지연 중앙값 22.592초입니다. 답 채점은 correct 19/30, partial 8/30, wrong 2/30, 미채점 1/30입니다. 전체 실행 534.74초(8.91분)이며 Agent 519.04초, 채점 15.50초입니다. [검색 집계](tool/s30.summary.json), [채점 집계](tool/s30.judge.summary.json), [시간 기록](tool/timing.json).
- **Agent가 실제로 그래프를 호출한 질문은 2/30**입니다(DEV-062, DEV-075, 모두 unanswerable). `kg_lookup`은 2회 모두 성공했고, 두 호출의 중앙 지연은 178.5ms였습니다. DEV-075는 최종 답변 correct, DEV-062는 Agent의 질문당 120초 제한으로 최종 답변이 없었습니다. [도구 호출 집계](tool/kg.summary.json). 두 tool-call ID가 해당 질문의 캐시된 실제 Qwen 응답에 등장하는 것을 확인했습니다. 도구 연결은 확인했지만 나머지 28문항에서 그래프 조회가 실행되지 않았으므로 이 결과를 30문항 전체의 그래프 조회 효과로 해석하지 않습니다.

### R3-tool 사용량·중단 기록

| 모델 | 실제 호출 | 캐시 적중 | 입력 토큰(확인분) | 출력 토큰(확인분) | 전체 토큰(확인분) |
|---|---:|---:|---:|---:|---:|
| qwen3.7-plus | 213 | 29 | 1,664,834 | 26,226 | 1,691,060 |
| qwen3.8-max | 29 | 0 | 8,804 | 1,293 | 10,097 |
| 합계 | 242 | 29 | 1,673,638 | 27,519 | 1,701,157 |

- [사용량](tool/usage.json), [프록시 검증](tool/proxy-verification.json): 실제 242호출 중 241회 성공, DEV-062의 스트리밍 호출 1회는 HTTP 200 이후 중단됐습니다. 중단된 호출에서는 최종 응답과 usage를 받지 못해 응답 캐시·완료 추적·정확한 토큰 수를 남길 수 없었습니다. **표의 토큰은 확인된 사용량만의 합계**이며 미확인 호출을 0토큰으로 판단하지 않았습니다. 프록시와 로컬의 확인된 토큰 합계는 일치합니다. 별도 재실행으로 결과를 바꾸지 않았습니다.
- 실제 완료된 Agent Qwen 응답 212/212, 채점 응답 29/29는 모두 `/home/orca/work/qwen-exp/cache/R3-tool/`에 저장했습니다. LangSmith 성공 241/242(Agent 212/213, 채점 29/29), 프로젝트 `autorag-hackathon`, 태그 R3·R3-tool, 본문 전체 마스킹입니다. Agent 완료 호출 중 2건, 채점 29건을 다시 읽어 태그·마스킹·usage를 확인했습니다. [추적 검증](tool/trace-verification.json).
- R3 (b)와 R3-tool의 확인된 신규 토큰 합계는 1,815,256입니다. R3-tool 시작 시 R3 (b)의 실측 114,099토큰과 채점용 100,000토큰을 예산 가드에 예약했고, 종료 시 중단된 요청의 34,033토큰 예약도 보수적으로 유지했습니다. [예산 기록](tool/agent-budget.json), [검증 결과](tool/validation.json). 평가 당시 허용한 예약분과 확인된 사용량이 300만 토큰 제한을 넘지 않았습니다.
- [검증 결과](tool/validation.json): 고정 표본, 실제 Agent 반환 경로·hit, Qwen 호출·usage 원장, 완료 응답의 캐시, 도구 호출 ID·행·원본 파일 관계, 채점, 예산 가드, 완료 추적과 파일 내 키 값 미발견을 확인했습니다. DEV-062 타임아웃과 미채점 1/30, 응답·usage·추적이 미완료된 Qwen 호출 1건은 실행 오류로 별도 기록했습니다.

### R3-tool 실행 명령 및 원시 기록

원본 색인을 별도 작업 공간 `/home/orca/work/qwen-exp/ws/R3-tool`과 `R3-tool-b`에 복사했습니다. 원시 결과는 `/home/orca/work/qwen-exp/results/R3-tool/`이며, `kg.calls.jsonl`에 질문별 실제 도구 호출·반환 행 ID·원본 파일, `agent-calls.jsonl`에 Agent Qwen 호출을 남겼습니다. Git에는 요약·검증·실행 설정만 기록했습니다.

```sh
W=/home/orca/work/qwen-prep
E=/home/orca/work/qwen-exp
O=$E/results/R3-tool
REPO=$PWD
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export PYTHONDONTWRITEBYTECODE=1
export QWEN_BASE_URL=http://127.0.0.1:18765/exp:R3/compatible-mode/v1
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export R3_REAL_LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export LIBRARIAN_MODULE="$REPO/experiments/lib/r3_tool_librarian.mjs"
export MINSYNC_BINARY="$W/tools/bin/minsync"
export R3_ROWS_PATH="$E/results/R3/kt.rows.jsonl"
export R3_TOOL_LOG="$O/kg.calls.jsonl"
# R0 설정의 arm만 R3-tool로 바꾼 config.json 및 예산 예약 파일 사용
node --import "$REPO/experiments/lib/r3_tool_preload.mjs" experiments/lib/agent_eval.mjs --config "$O/config.json" --ws "$E/ws/R3-tool" --ws2 "$E/ws/R3-tool-b" --sample experiments/lib/sample30.txt --out "$O/s30.jsonl"
cp "$O/agent-usage.json" "$O/usage.json"
python3 experiments/lib/summarize.py "$O/s30.jsonl" > "$O/s30.summary.json"
python3 experiments/lib/judge.py "$O/s30.jsonl" --arm R3-tool
python3 experiments/lib/r3_tool_validate.py
```

R3-tool은 S30 전체 항목을 반환했고 실행기·채점기 종료 코드는 0입니다. 단, 타임아웃 질문의 답은 미채점으로 남겼습니다. 도구를 매 질문에서 호출하도록 강제하는 설정 변경이나 F100 추가 실행은 하지 않았습니다.
