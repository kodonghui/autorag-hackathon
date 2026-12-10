# Arm R1 — AutoRAG Agent + 밀집 임베딩

**MinSync 원격 임베더 연결과 재색인은 성공했습니다.** `openai:text-embedding-v4`, 1024차원으로 새 색인을 만들고 SPLADE·BM25를 유지했습니다. 다만 **300만 토큰 제한으로 S30을 끝내지 못했습니다**. 30개 중 29문항의 실행 결과가 있고, 그중 2문항은 토큰 제한으로 중단됐습니다. 아래 R1 수치를 완전한 S30 결과와 직접 비교하면 안 됩니다.

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R1 (S30 부분 실행) | 검색·근거 병합·답 생성 모두 Agent 안, MinSync dense + SPLADE + BM25 | 29 시도(2문항 예산 중단) | 7/25 | 14/25 | 14/29 (partial 7) | 26.716초 | qwen3.7-plus 2,192,960; text-embedding-v4 22 (재색인 716,495 별도); qwen3.8-max 10,622 | 가격 미확인 | 평가·채점 9.80분, 재색인 29.31분 |

- 출처: [`s30.summary.json`](s30.summary.json), `/home/orca/work/qwen-exp/results/R1/s30.jsonl`, `experiments/lib/summarize.py`. 검색 지표의 분모는 실행 기록 29개 중 근거 있는 25문항입니다. 답은 고정 JUDGE-v1로 29문항 모두 채점했습니다([`s30.judge.summary.json`](s30.judge.summary.json), `s30.judged.jsonl`): `correct` 14, `partial` 7, `wrong` 8, 채점 호출 오류 0/29.
- 29개 실행 기록의 원본 질문 ID·유형·근거·topK·hit 계산·문서 경로는 일치했습니다. 단, 표본 전체는 미완료입니다([`s30.jsonl.validation.json`](s30.jsonl.validation.json)): 검색·답 생성 오류 3/29, 나머지 26/29에는 오류가 없습니다. `DEV-005`는 `tool-call-burst,no-final-answer` 진단이 있었지만 반환된 답 자체는 채점기에서 `correct`였습니다. `DEV-081`, `DEV-083`은 `TOKEN_BUDGET_LIMIT`, 문서 0개, 반환된 답의 채점은 각각 `wrong`입니다. `DEV-092`는 실행하지 못했습니다. 없는 문항을 분모에 넣거나 점수를 채워 넣지 않았습니다.
- 평가 14:48:13–14:57:10 KST(537초), 채점 14:57:44.809–14:58:00.736 KST(15.926821초). 표의 9.80분은 평가 시작부터 채점 종료까지 587.736초입니다. 재색인 시작부터 채점 종료까지 총 경과 2,442.153초(40.70분). 지연 중앙값은 시도한 29문항의 Agent 실행 시간입니다. 캐시를 재사용했으므로 최초 요청만으로 측정한 지연이 아닙니다([`timing.json`](timing.json)).

## 원격 임베더와 재색인 확인

- MinSync CLI `init --help`에서 `--embedder`가 `native:`, `tei:`, `openai:` 접두사를 받는 것을 확인했습니다. 명세의 `dist/minsync/embedder-config.js`는 설치된 패키지에 개별 JS 파일로 존재하지 않았으며, `dist/minsync/embedder-config.d.ts`, 실제 번들 `dist/core.js`의 `REMOTE_EMBEDDER_PREFIXES`, `rewriteEmbedderConfig`, `childEnv()` 구현에서 OpenAI 호환 remote 설정과 `apiKeyEnv` 전달을 확인했습니다. Librarian 2.16.4의 `dist/index.js` 내 `MinSyncHybridMethod`는 dense가 활성화된 설정에서 `mode:hybrid`를 사용하며 sparse와 BM25 설정을 유지합니다.
- 원본 파일 1,062개를 읽기 전용으로 두고 새 작업 공간 `/home/orca/work/qwen-exp/ws/R1/`에 재색인했습니다. 2026-12-10 14:17:18.583–14:46:37.200 KST(1,758.617초), `scanned=986`, `written=986`, `minsync.ok=true`, `synced=986`([`index-result.json`](index-result.json)). 10개 PDF에는 `NEEDS_OCR` 경고가 들어 있습니다. 실제 파싱/동기화 파일 수는 986이며, 전체 원본 1,062개가 모두 검색 가능한 것으로 계산하지 않았습니다. 원본 R0의 색인 설정 파일 SHA-256은 기존 Arm A의 기록과 동일한 `52707a9d7fa0cb29eec4c7b5c5732f9b17267882548128a2c10320dcf06e479a`였습니다.
- 재색인 임베딩: 실제 Qwen 호출 214회, 캐시 적중 1회, 반환 토큰 716,495개. 임베딩 요청 입력 항목 1,966개(캐시 적중 포함, 최종 색인의 청크 수로 해석하지 않음). 모두 1024차원 응답을 검사했습니다. 출처 `/home/orca/work/qwen-exp/results/R1/embedding-calls.jsonl`, [`connection.json`](connection.json).
- `minsync status --format json`: `state=UpToDate`, `embedder=openai:text-embedding-v4`([`minsync.status.json`](minsync.status.json)). `minsync verify --all --format json`: `all_passed=true`, `embedding_integrity=true`, `schema_matches_config=true`, `ann_indexed=true`, `unindexed_rows=0`, `bm25_indexed=true`, **`sparse_indexed=false`**([`minsync.verify.json`](minsync.verify.json)). 희소 검색이 실제로 가능한지 별도 복사본에서 DEV-010 한 문항으로 `query --mode sparse -k 5`, `query --mode bm25 -k 5`를 실행했고 각각 종료 코드 0, 결과 5개를 확인했습니다([`channel.validation.json`](channel.validation.json)); sparse 인덱스 최적화 플래그와 실제 sparse 검색 채널의 상태를 구분했습니다.
- 색인 완료 후 DEV-010 한 문항 스모크(14:47:29–14:48:02 KST): Agent 실행 29.962초, hit 1/1, 오류·검색 폴백 진단 없음. 색인 후 질문 임베딩 HTTP 200 2회, 반환 토큰 24개. 따라서 원격 embedder는 실행 가능하며 R1-ext로 전환하지 않았습니다([`connection.json`](connection.json)).

## 사용량·토큰 제한·캐시·추적

| 구간 | 실제 Qwen 호출 | 캐시 적중 | 반환된 Qwen 토큰 |
|---|---:|---:|---:|
| 재색인 | 214 | 1 | 716,495 |
| 스모크(Agent 및 질문 임베딩) | 9 | 0 | 17,574 |
| S30 부분 실행·채점(29문항) | 266 | 64 | 2,203,604 |
| 합계 | 489 | 65 | 2,937,673 |

모델별 arm 합계는 qwen3.7-plus 2,210,510토큰(242회, 캐시 34회), text-embedding-v4 716,541토큰(218회, 캐시 31회), qwen3.8-max 10,622토큰(29회, 캐시 0회)입니다. [`usage.json`](usage.json), [`usage.by_phase.json`](usage.by_phase.json), 원본 `agent-calls.jsonl`, `embedding-calls.jsonl`, `qwen.calls.jsonl`에서 합산했습니다. MinSync 임베딩의 사용량은 로컬 relay 로그의 API 반환량을 사용했으며 추정하지 않았습니다. 질문별 `usage`의 Agent 내부 호출과 MinSync 임베딩 로그를 합쳐 arm 합계를 계산했습니다.

- 초기 재색인의 batch 응답 캐시는 `/home/orca/work/qwen-exp/cache/emb/`에 저장했습니다. 재색인 완료 후 질문 임베딩은 G1과 동일한 `emb-v1` 텍스트 단위 공유 캐시를 읽도록 relay를 다시 실행했습니다. Agent의 SSE 응답과 채점도 `/home/orca/work/qwen-exp/cache/R1/`에 캐시했습니다. 실제 호출 489개에 대응하는 응답 캐시 489개(Agent·채점 271, 임베딩 218), 누락 0개([`cache.validation.json`](cache.validation.json)). 캐시 적중은 실제 API 호출에 포함하지 않습니다.
- LangSmith `autorag-hackathon`, R1 태그, 원문 전체 마스킹 또는 입력 개수·해시·상태만 전송. 실제 호출 추적 성공 489/489(Agent 242/242, 임베딩 218/218, 채점 29/29), 실패 0건([`tracing.json`](tracing.json)).
- 300만 토큰 제한을 지키기 위해 재색인 측정량까지 Agent의 공유 토큰 제한에 포함했습니다. R2의 S30 채점 실측량 10,298토큰을 근거로 R1 채점용 30,000토큰을 평가 도중 보수적으로 예약했습니다([`judge-reservation.json`](judge-reservation.json)). Agent는 기존 사용량·동시 요청 예약량·새 요청의 보수적 상한을 합쳐 제한 초과가 예상되면 호출하지 않습니다. `DEV-081`·`DEV-083`에서 제한으로 중단됐고, 실제 API에 보내지 않은 호출 시도 12건을 집계했습니다. `DEV-092`는 미실행. 채점 전에 예약을 해제했고, 채점까지 완료한 실제 반환량은 2,937,673토큰으로 제한보다 작습니다([`budget-stop.json`](budget-stop.json), [`agent-budget.json`](agent-budget.json)). 사용자 지정 안전선에 따라 재개하지 않았으며 F100도 실시하지 않았습니다.

## 실행 환경·명령

브랜치 `kodonghui/retrieval-exp`, Node v24.22.3, Librarian 2.16.4. MinSync `maxChunkSize:4096`, SPLADE `native:nlpai-lab/KURE-Sparse-nano`, BM25 `enabled:true, language:multilingual`, rerank 없음, `topK:5`, 질문마다 새 Agent 세션, 타임아웃 120초, `qwen3.7-plus`, `enable_thinking:false`, temperature 0. 설정은 [`experiments/configs/R1.json`](../../configs/R1.json), [`minsync.config.toml`](minsync.config.toml)입니다.

```sh
W=/home/orca/work/qwen-prep
D=/home/orca/work/qwen-exp/results/R1
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"

# 별도 프로세스: MinSync subprocess의 OpenAI 호환 임베딩 API 호출을 수집·캐시
python3 experiments/lib/r12_embed_proxy.py --out "$D" --port 46245 --arm R1
export HOME="$W/home"
node experiments/lib/r1_index.mjs /home/orca/work/qwen-exp/ws/R1 "$D"
python3 experiments/lib/r12_collect.py R1 --sync-budget
(cd /home/orca/work/qwen-exp/ws/R1/.autorag/minsync && "$MINSYNC_BINARY" status --format json && "$MINSYNC_BINARY" verify --all --format json)
# 인덱스 완료 후 relay를 같은 포트에서 재실행하고, 별도의 R1-2 색인 복사본을 준비함
node experiments/lib/agent_eval.mjs --config experiments/configs/R1.json --ws /home/orca/work/qwen-exp/ws/R1 --sample "$D/smoke.sample.txt" --out "$D/smoke.jsonl"
node experiments/lib/agent_eval.mjs --config experiments/configs/R1.json --ws /home/orca/work/qwen-exp/ws/R1 --ws2 /home/orca/work/qwen-exp/ws/R1-2 --sample experiments/lib/sample30.txt --out "$D/s30.jsonl"
python3 experiments/lib/summarize.py "$D/s30.jsonl" > "$D/s30.summary.json"
python3 experiments/lib/r12_collect.py R1 --sync-budget
QWEN_BASE_URL=http://127.0.0.1:18765/exp:R1/compatible-mode/v1 python3 experiments/lib/judge.py "$D/s30.jsonl" --arm R1
python3 experiments/lib/r12_collect.py R1 --sync-budget --validate s30.jsonl
```

재색인 시작 시 동적으로 선택된 relay 포트가 46245였으며 위는 그 실행 설정입니다. 재색인 완료 후 질문 임베딩의 신규 relay 단계와 채점은 공용 사용량 logger를 경유했습니다. Agent 내부 요청은 cache key에 base URL이 포함되어 변경하지 않았습니다. 각 요청의 캐시 식별자는 유지했고, 재색인 진행 중에는 logger 변경을 위해 재시작하지 않았습니다. 실험 종료 후 R1 임베딩 relay를 종료했습니다. R5 등에서 재사용할 때는 완료된 색인을 별도 작업 공간으로 복사하고, 해당 arm 이름·결과 경로로 relay를 실행한 설정을 사용해야 캐시/사용량/추적이 섞이지 않습니다.

## 명세 차이와 남은 일

- `minSync.embedder.baseUrl`에는 직접 Qwen URL 대신 로컬 임베딩 relay URL을 넣었습니다. 실제 API 모델·차원·upstream은 명세와 동일하고, 전송 형태만 중계하여 MinSync subprocess 요청까지 캐시하고 사용량을 실측했습니다. 그 밖의 Agent 검색 설정은 R0와 같습니다. 연결 가능한 원격 임베더이므로 R1-ext는 사용하지 않았습니다.
- 원본 1,062개 파일 중 실제 파싱·동기화 986개, OCR 경고 10건, 위의 `sparse_indexed:false`를 기록했습니다. 색인 완료 후 sparse와 BM25 검색은 각각 한 문항에서 성공했습니다. 이는 모든 검색 경로에서 희소 최적화 인덱스가 사용됐다는 확인은 아닙니다.
- 명세의 색인 시작 우선순위를 따라 재색인을 먼저 시작했고 스모크 문항은 완성 직후, S30 평가 전 실행했습니다. 질문 임베딩은 G1 텍스트 캐시를 재사용했고 Agent 내부 호출도 캐시했으며, 스모크의 캐시가 S30 지연에 반영됐습니다. 변경된 logger는 캐시 키가 유지되는 신규 임베딩·채점 요청에서만 사용했습니다.
- **S30 미완료:** 토큰 제한으로 2문항 중단, 1문항 미실행, 나머지 중 1문항 Agent 오류. 29문항을 정확히 채점하고 부분 실행으로 표시했으며 F100은 실시하지 않았습니다. 300만 토큰 제한을 유지한 상태로 남은 3문항을 같은 조건에서 실행할 수 있다고 확인되지 않았습니다. 제한이나 실험 설계를 변경하는 별도 결정이 있기 전에는 R1의 부분 수치를 완전한 S30 결과로 사용하지 않습니다.
