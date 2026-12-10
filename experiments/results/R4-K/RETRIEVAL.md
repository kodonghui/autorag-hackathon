# BM25 검색 전용 Kiwi 비교 (F100, n=100)

2026-12-10 14:45:27–14:45:48 KST. 전체 원본 1,062개에서 추출된 동일한 글 미러 976개를 사용했습니다. 두 색인은 BM25만 활성화했고, 질문과 색인 글의 Kiwi 처리 여부만 다릅니다.

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| R4-X.retrieval | AutoRAG 파싱 미러, MinSync BM25 검색만 | 100 | 40/85 | 69/85 | — | 206.82ms | 0 | US$0 | 20.74초 |
| R4-K.retrieval | Kiwi 글·질문, MinSync BM25 검색만 | 100 | 44/85 | 62/85 | — | 204.66ms | 0 | US$0 | 20.66초 |

출처: [R4-X F100](../R4-X/f100.retrieval.summary.json), [R4-K F100](f100.retrieval.summary.json), 각각의 [X 실행 시간](../R4-X/f100.retrieval.timing.json)·[K 실행 시간](f100.retrieval.timing.json). 원시 결과는 `/home/orca/work/qwen-exp/results/R4-X/f100.retrieval.jsonl`, `/home/orca/work/qwen-exp/results/R4-K/f100.retrieval.jsonl`입니다. 검색 오류 0/100씩, Qwen 호출·캐시 적중·토큰 모두 0입니다.

| 유형 | n(근거 있는 문항) | X hit_all | K hit_all | X hit_any | K hit_any |
|---|---:|---:|---:|---:|---:|
| fact | 40 | 31 | 31 | 31 | 31 |
| relation | 20 | 4 | 9 | 13 | 17 |
| trap | 10 | 0 | 0 | 10 | 9 |
| summary | 10 | 0 | 0 | 10 | 1 |
| confidential | 5 | 5 | 4 | 5 | 4 |

Kiwi 처리로 hit_all은 4문항 증가했지만 hit_any는 7문항 감소했습니다. 특히 relation은 개선되고 summary의 hit_any는 크게 감소했습니다. 근거 파일 recall은 X 0.550, K 0.497입니다. 원문 질문 100/100에 PJ 번호가 들어 있습니다. 근거 있는 PJ 질문은 85/85이므로 PJ 질문의 별도 검색 결과도 전체 표와 동일합니다([X 검증](../R4-X/retrieval-validation.json), [K 검증](retrieval-validation.json)). PJ 번호가 없는 대조 질문은 이 표본에 없습니다.

## K-prep 및 색인 검증

- [prep.json](prep.json): kiwipiepy 0.25.1, Kiwi(model_type='cong'), 파일 976개·질문 100개, 줄마다 모든 token.form을 공백으로 연결(품사 필터 없음), 줄 수 43,130줄 유지. X 1,394,178바이트, K 1,612,954바이트, 실행 11.60초. `/home/orca/work/qwen-exp/kiwi/X/documents/`, `K/documents/`, `questions.k.jsonl` 공유.
- KX-B·KK-B의 새 색인 모두 976개 파싱·동기화 성공, MinSync 작업 공간의 글 976개를 각 입력 글과 바이트 비교해 전부 일치했습니다. embedder none, sparse none, BM25 multilingual, 청크 4,096, cursor sparse_id null입니다. [X verify --all](../R4-X/minsync-verify.json)·[K verify --all](minsync-verify.json) 모두 통과; sparse_indexed=false, bm25_indexed=true.
- 색인 실행: 14:44:14–14:44:30 KST, X 15.68초, K 15.52초. [X 색인 결과](../R4-X/index-result.json), [K 색인 결과](index-result.json).
- F100 근거 파일 참조 중 미러에 없는 참조는 5건씩 그대로 집계에 포함합니다. 원본 파일 색인(R4)과 직접 비교하지 않고 동일 글 미러 대조군 R4-X와 비교합니다.

## 실행 명령

```sh
W=/home/orca/work/qwen-prep
E=/home/orca/work/qwen-exp
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
export MINSYNC_BINARY="$W/tools/bin/minsync"
unset QWEN_API_KEY LANGSMITH_API_KEY
/home/orca/work/qwen-kiwi-exp/.venv/bin/python3 experiments/lib/kiwi_prep.py
# X와 K를 별도 작업 공간에서 병렬 실행
node experiments/lib/index_cfg.ts "$E/kiwi/X/documents" "$E/ws/KX-B" "$E/results/R4-X/index-result.json" none multilingual
node experiments/lib/index_cfg.ts "$E/kiwi/K/documents" "$E/ws/KK-B" "$E/results/R4-K/index-result.json" none multilingual
# 각 .autorag/minsync에서
nice -n 19 minsync verify --format json --all
python3 experiments/lib/kiwi_retrieval.py X
python3 experiments/lib/kiwi_retrieval.py K
python3 experiments/lib/summarize.py "$E/results/R4-X/f100.retrieval.jsonl"
python3 experiments/lib/summarize.py "$E/results/R4-K/f100.retrieval.jsonl"
python3 experiments/lib/validate_kiwi.py
```

질문마다 각 작업 공간에서 `nice -n 19 env CANDLE_NUM_THREADS=4 RAYON_NUM_THREADS=4 MATMUL_NUM_THREADS=4 TOKIO_WORKER_THREADS=2 minsync query --format json --vector=false --sparse=false --bm25=true -k 5 "<question 또는 question_k>"`를 호출했습니다. 검색 결과는 5청크 이내에서 원본 문서 경로를 중복 제거하고, 끝의 미러·스테이징 .md 확장자를 제거해 채점했습니다. 모든 원시 결과 ID와 근거 경로·hit 수를 검증했습니다.
