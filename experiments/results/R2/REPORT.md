# Arm R2 — AutoRAG Agent + Qwen 리랭커

**R2-in 연결 성공.** Agent의 `rerank` 옵션을 그대로 쓰고, 요청 경로 차이만 로컬 어댑터에서 변환했습니다. 2026-12-10 14:19:55–14:31:39 KST, 1,062개 원본 파일의 기존 MinSync 색인 복사본과 고정 표본 S30을 사용했습니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R2-in (S30) | 검색·리랭크·근거 병합·답 생성 모두 Agent 안(HTTP 형식 변환만 어댑터) | 30 | 15/26 | 24/26 | 17/30 (partial 7) | 22.9585초 | qwen3.7-plus 1,370,038; qwen3-rerank 101,371; qwen3.8-max 10,298 | 가격 미확인 | 8.64분 |
| R2 retrieval-only (S30) | AutoRAG Lite의 기존 A 후보 50청크 + 외부 리랭크, Agent 없음 | 30 | 18/26 | 24/26 | 해당 없음(검색만) | 0.5855초(리랭크만) | qwen3-rerank 744,880 | 가격 미확인 | 0.65분 |

- R2-in 검색: [`s30.summary.json`](s30.summary.json), 원본 `/home/orca/work/qwen-exp/results/R2/s30.jsonl`. 답 채점: [`s30.judge.summary.json`](s30.judge.summary.json), 원본 `s30.judged.jsonl`, 고정 JUDGE-v1. 30문항 중 근거가 있는 26문항, 검색 오류 0/30·채점 오류 0/30. `correct` 17, `partial` 7, `wrong` 6. [`s30.jsonl.validation.json`](s30.jsonl.validation.json)에서 표본 ID, 유형, 근거, topK, hit 계산, 원본 문서 경로 일치 확인.
- R2-in 평가 시작 14:22:01, 종료 14:30:08 KST; 채점 14:30:22.282–14:30:39.623 KST. 표의 8.64분은 평가 시작부터 채점 종료까지 518.623초입니다. 지연 중앙값은 Agent의 질문별 `searchDocuments` 실행 시간만 사용합니다. 스모크 테스트에서 이미 실행한 DEV-010의 일부 응답은 캐시로 재사용했습니다.
- Retrieval-only: [`reference.s30.summary.json`](reference.s30.summary.json), 원본 `/home/orca/work/qwen-exp/results/R2/reference.s30.jsonl`. A의 후보 파일 `results/A/dev.cands50.jsonl`(SHA-256 `ab6807bf46fc038f2fe15cbef31ee49ecbc8811bd0b29089ed3021710d9c5c22`)에서 30문항마다 반환된 청크 50개를 전부 재정렬했습니다. 리랭크 점수의 상위 5청크를 선택한 후 문서를 중복 제거했습니다(추가 청크로 채우지 않음). 14:31:00–14:31:39 KST, 오류 0/30. 기존 A 검색은 다시 실행하지 않았으므로 새 리랭크 요청 지연만 기록했습니다.
- 같은 S30에서 기존 A top5는 hit_all 11/26, hit_any 19/26([요약](A.dev.top5.S30.summary.json)); top50 후보 내 상한은 hit_all 20/26, hit_any 26/26([요약](A.dev.top50.S30.summary.json)). 기존 A 전체 100문항의 top50 hit_all 56/85와 S30 수치를 섞지 않습니다.

## 연결 확인 (n=1, DEV-010)

| 확인 경로 | HTTP | Agent 진단 | 판정 |
|---|---:|---|---|
| `openrouter` provider, Qwen `compatible-api/v1/rerank` | 404 | `rerank-failed` | 직접 연결 불가 |
| 같은 provider → 로컬 `/rerank` → Qwen `compatible-api/v1/reranks` | 200 | `rerank-failed` 없음 | R2-in 사용 가능 |

출처: [`connection.json`](connection.json), 원본 `smoke.direct.jsonl`, `smoke.adapter.jsonl`, `agent-calls.jsonl`, `adapter-calls.jsonl`, `qwen-calls.jsonl`. Librarian 2.16.4의 `dist/index.js` 내 `createFetchRerankClient`가 `/rerank`(단수)를 붙이는 것을 확인했고, 실제 직접 호출도 404였습니다. [`r2_adapter.mjs`](../../lib/r2_adapter.mjs)는 Agent의 원래 query·documents를 변경하지 않고 Qwen `/reranks`로 전달하며 응답의 index·relevance_score를 Agent 형식으로 반환합니다. Agent의 `topN:25`는 유지했고, 실제 스모크 1회와 S30의 요청 30회 모두 후보 8개(`adapter-calls.jsonl`, 31/31행)를 받았습니다. Qwen 응답 200(캐시 재생 포함) 31/31, S30의 `rerank-failed` 0/30입니다. 후보 수를 부풀리거나 Agent 밖에서 근거를 다시 조합하지 않았습니다.

## 사용량·캐시·추적

| 구간 | 실제 Qwen 호출 | 캐시 적중 | 반환된 Qwen 토큰 |
|---|---:|---:|---:|
| R2-in S30 Agent·리랭크·채점 | 258 | 33 | 1,481,707 |
| 연결 확인 | 13 | 3 | 39,645 |
| Retrieval-only S30 | 30 | 0 | 744,880 |
| 합계 | 301 | 36 | 2,266,232 |

[`usage.json`](usage.json) (실측 반환량) 및 [`usage.by_phase.json`](usage.by_phase.json), 원본 `agent-calls.jsonl`, `qwen-calls.jsonl`, `qwen.calls.jsonl`에서 합산했습니다. 직접 리랭크 404 1건은 usage를 반환하지 않았고, Qwen 리랭크 API는 total_tokens만 반환했습니다. 따라서 usage의 prompt/completion 0은 해당 리랭크 응답에 그 항목이 없다는 뜻이며 실제 0토큰 사용이라는 뜻은 아닙니다. 누락 항목과 실패 호출을 별도 필드로 남겼습니다. JSONL의 질문별 `usage`는 Agent 내부 호출을 포함하며, 어댑터가 받은 리랭크 usage는 별도 원본 로그에서 arm 합계에 넣었습니다.

- 응답 캐시 `/home/orca/work/qwen-exp/cache/R2/`: 실제 요청 301건(직접 404 포함)의 응답 파일 301개, 캐시 경로 누락 0건([검증](cache.validation.json)).
- LangSmith `autorag-hackathon`, R2 태그, 본문 전체 마스킹(메타데이터·토큰·상태만 전송). 실제 API 호출 추적 성공 301/301: Agent 211/211, 어댑터·retrieval-only 60/60, 채점 30/30([tracing.json](tracing.json)).
- 300만 토큰 제한: 실측 반환량 2,266,232 + 직접 404의 보수적 미확인 토큰 예약 16,660([agent-budget.json](agent-budget.json)). 전체 100문항 추가 평가는 실시하지 않았습니다. Retrieval-only S30 실측 744,880/30 = 평균 약 24,829토큰/문항이며 남은 70문항 추정량만 약 174만으로 제한을 넘기므로 F100을 시작하지 않았습니다.

## 실행 환경·명령

브랜치 `kodonghui/retrieval-exp`, Node v24.22.3, Librarian 2.16.4. R0와 동일한 Agent 설정, `qwen3.7-plus`, `enable_thinking:false`, temperature 0, `topK:5`, 질문마다 새 세션, 120초 타임아웃. 원본 `/home/orca/work/qwen-prep/index/bootcamp1062/ws`는 사용 중인 서비스와 분리하여 두 개의 실험 작업 공간으로 복사했습니다.

```sh
W=/home/orca/work/qwen-prep
D=/home/orca/work/qwen-exp/results/R2
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"

node experiments/lib/agent_eval.mjs --config experiments/configs/R2-in.direct.json --ws /home/orca/work/qwen-exp/ws/R2 --sample "$D/smoke.sample.txt" --out "$D/smoke.direct.jsonl"
# 별도 프로세스에서 로컬 어댑터 시작; 동적 포트의 실행 설정을 $D/R2-in.json에 기록
node experiments/lib/r2_adapter.mjs "$D" experiments/configs/R2-in.direct.json
node experiments/lib/agent_eval.mjs --config "$D/R2-in.json" --ws /home/orca/work/qwen-exp/ws/R2 --sample "$D/smoke.sample.txt" --out "$D/smoke.adapter.jsonl"
node experiments/lib/agent_eval.mjs --config "$D/R2-in.json" --ws /home/orca/work/qwen-exp/ws/R2 --ws2 /home/orca/work/qwen-exp/ws/R2-2 --sample experiments/lib/sample30.txt --out "$D/s30.jsonl"
python3 experiments/lib/summarize.py "$D/s30.jsonl" > "$D/s30.summary.json"
python3 experiments/lib/r12_collect.py R2 --validate s30.jsonl
python3 experiments/lib/judge.py "$D/s30.jsonl" --arm R2
# 채점 사용량을 합산하고 공유 토큰 제한 상태를 갱신한 다음 검색 참고값 측정
python3 experiments/lib/r12_collect.py R2 --validate s30.jsonl --sync-budget
node experiments/lib/r2_reference.mjs "$D/reference-first.txt" reference.s30.jsonl
node experiments/lib/r2_reference.mjs experiments/lib/sample30.txt reference.s30.jsonl
python3 experiments/lib/summarize.py "$D/reference.s30.jsonl" > "$D/reference.s30.summary.json"
python3 experiments/lib/r12_collect.py R2 --validate reference.s30.jsonl
```

실제 실행 시각은 [`timing.json`](timing.json)에 기록했습니다. 어댑터의 실제 동적 포트 설정은 [`R2-in.json`](R2-in.json)에 남겼으며, 재실행할 때 위 어댑터 명령이 새 설정을 생성합니다. 실험 종료 후 해당 어댑터 프로세스를 종료했습니다. 다른 조합에서 사용하려면 별도 결과 경로와 그 arm 이름을 넣은 설정으로 어댑터를 실행해야 사용량·추적 태그가 섞이지 않습니다.

## 명세 차이와 남은 일

- 명세가 예상한 직접 연결 실패 → 로컬 어댑터 경로를 사용했습니다(R2-in, R2-post 아님). 연결 확인은 지정 표본에서 DEV-010 한 문항을 사용해 직접·어댑터 각 1회 실행했습니다.
- 명세의 `topN:25`는 그대로지만 실제 Agent가 넘긴 후보는 8개였습니다(31회 모두). S30은 반환된 문서 최대 5개만 썼으며 반환 개수가 적은 경우 채우지 않았습니다.
- Agent 내부 Qwen 호출도 공유 실행기의 fetch 캐시를 사용했습니다. 리랭크 사용량은 로컬 어댑터의 별도 로그에서 합산했습니다. S30에서의 캐시 재생은 초기 스모크를 포함하므로 지연 비교 시 주의해야 합니다.
- 검색 참고값은 고정 S30으로 기록했습니다. F100은 토큰 제한 때문에 시작하지 않았고, S30 결과를 전체 100문항 결과로 표시하지 않습니다. S30과 연결 확인, 검색 참고값 및 채점은 모두 완료했습니다. 원본 자료나 서비스 코드는 변경하지 않았습니다.
