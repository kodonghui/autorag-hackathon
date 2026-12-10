# Arm A — 희소 검색 기준선

2026-12-10 14:04:50–14:10:20 KST 실행. `experiments/arms/A.md`의 기존 색인과 golden-dev 100문항을 사용했고, 근거가 있는 85문항을 채점했습니다.

## 결과

| arm | 설정 | n | hit_all | hit_any | relation | summary | evidence_recall | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | KURE-Sparse-nano + BM25, 밀집 임베딩 없음, maxChunkSize 4096, topK 5 | 85 | 34/85 | 57/85 | 2/20 | 0/10 | 0.414 | 1,388.5ms | 없음 (0토큰) | US$0 | 4.96분 |

- 출처: `/home/orca/work/qwen-exp/results/A/dev.top5.jsonl` → `experiments/lib/summarize.py` → [summary.json](summary.json). 지연 중앙값은 100문항 기준, evidence_recall은 70/169건(질문별 근거 파일 수 합계)입니다.
- 실행 명령 및 시각(KST)은 아래에 기록했습니다. 걸린 시간은 topK 50과 topK 5 Node 프로세스의 실제 실행 시간 합계 297.54초입니다. 두 실행 사이 검증 시간을 포함한 시작~종료 경과 시간은 330초(5.50분)입니다([timing.json](timing.json)).
- 기존 기준선 `/home/orca/work/qwen-prep/eval/dev.out.jsonl`을 같은 요약 스크립트로 다시 계산한 [reference.summary.json](reference.summary.json)과 정확도 지표가 모두 같습니다. 상위 문서 순서와 질문별 hit 수 역시 100/100문항에서 동일합니다. 지연 중앙값은 기존 1,715.5ms에서 이번 1,388.5ms로 달라졌으며, 실행 시 시스템 부하 등은 통제하지 않아 지연 차이의 원인은 확인하지 않았습니다.
- topK 5 원본 스크립트는 청크 5개를 검색한 다음 문서를 중복 제거합니다. 기존 기준선과 동일하게 80문항은 문서 5개, 20문항은 문서 4개이며, 추가 문서로 채우지 않았습니다.

## 후보 50개와 후보 내 상한

| 후보 | n | hit_all | hit_any | relation | summary | evidence_recall | 지연 중앙값 | 오류 |
|---|---:|---|---|---|---|---|---|---:|
| 희소 검색 topK 50 청크 → 문서 중복 제거 | 85 | 56/85 | 80/85 | 9/20 | 0/10 | **0.757 (128/169)** | 1,471.0ms | 0/100 |

- 출처: `/home/orca/work/qwen-exp/results/A/dev.top50.jsonl` → `experiments/lib/summarize.py` → [summary50.json](summary50.json). 이 후보 집합 안에서만 문서를 선택한다면 hit_all 상한은 56/85이고, 근거 파일 recall@50은 128/169입니다. 최종 문서를 5개로 제한하거나 상위 30청크만 리랭크하면 상한이 더 낮아질 수 있습니다.
- B·C·D 공유 후보 파일: **`/home/orca/work/qwen-exp/results/A/dev.cands50.jsonl`**. 100문항 각각 청크 50개, 총 5,000개입니다. 순서대로 중복 제거한 문서는 질문별 40–50개입니다. 후보 필드는 `{id,type,gold,cands:[{doc,chunk_text,score,rank}]}`이며 `chunk_text`는 실제 반환 객체의 `content`, `rank`는 1부터 시작하는 반환 순서입니다.
- SHA-256: `ab6807bf46fc038f2fe15cbef31ee49ecbc8811bd0b29089ed3021710d9c5c22`.
- 14:07:23 KST 후보 검색 완료, 14:07:47 KST 후보 검증 통과 후 14:07:56 KST에 topK 5 재실행을 시작했습니다. [validation.cands.json](validation.cands.json) 및 [validation.json](validation.json)은 golden-dev ID·유형·근거 일치, 각 청크의 본문·점수·순위·실제 문서 경로, 문서 중복 제거 순서 및 hit 계산, 오류와 미검색 표면 유무를 검증한 결과입니다.

## 실행 환경과 명령

- 저장소: `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp`, 브랜치 `kodonghui/retrieval-exp`.
- AutoRAG Librarian 2.16.4, Node v24.22.3. 색인 `/home/orca/work/qwen-prep/index/bootcamp1062`을 재생성하지 않고 사용했습니다. 설정은 `sparse.id=native:nlpai-lab/KURE-Sparse-nano`, `embedder.id=none`, `maxChunkSize=4096`입니다.
- 입력 파일 무결성: 다음 SHA-256은 실행 전과 실행 후에 동일했습니다.

| 입력 | SHA-256 |
|---|---|
| `/home/orca/work/qwen-prep/index/bootcamp1062/config.json` | `52707a9d7fa0cb29eec4c7b5c5732f9b17267882548128a2c10320dcf06e479a` |
| `/home/orca/work/qwen-prep/scripts/eval_retrieve.ts` | `27b59aa5f7ac22c1d0149a8486c5cb4e6a2e46862874b3afdef6cbd98be22530` |
| `/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl` | `f527de0810e0302d99200a80706644b10976ea7e5807b4a507bd9dbac5832e7d` |

공통 환경:

```sh
W=/home/orca/work/qwen-prep
export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
export HOME="$W/home"
export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
O=/home/orca/work/qwen-exp/results/A
```

1. 후보 검색 (14:04:50–14:07:23 KST, 153.19초):

```sh
cd /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp
/usr/bin/time -f '%e' -o "$O/cands.wall_seconds" node experiments/lib/eval_retrieve_cands.ts "$W/index/bootcamp1062" /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl "$O/dev.cands50.jsonl" "$O/dev.top50.jsonl" > "$O/cands.log" 2>&1
python3 experiments/lib/summarize.py "$O/dev.top50.jsonl" > "$O/summary50.json"
python3 experiments/lib/validate_arm_a.py --dataset /home/orca/data/bootcamp-dummynator-scale --results "$O" --candidates-only > "$O/validation.cands.json"
```

`cands.log`에서 `Object.keys(res.results[0])`의 출력이 `['id', 'content', 'source', 'score', 'metadata']`임을 확인했습니다. 원본 `eval_retrieve.ts`를 복사해 후보 내보내기와 별도 top50 채점용 JSONL 생성을 추가했으며, 청크를 중복 제거하지 않고 저장했습니다. 후보 파일은 전체 검색이 성공한 뒤 임시 파일에서 이름을 변경해 완성본만 노출했습니다.

2. 기준선 재실행 (14:07:56–14:10:20 KST, 144.35초):

```sh
cd /home/orca/work/qwen-prep/scripts
/usr/bin/time -f '%e' -o "$O/top5.wall_seconds" node eval_retrieve.ts /home/orca/work/qwen-prep/index/bootcamp1062 /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl "$O/dev.top5.jsonl" 5 > "$O/top5.log" 2>&1
python3 /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/lib/summarize.py "$O/dev.top5.jsonl" > "$O/summary.json"
```

3. 기존 기준선 재요약 및 최종 검증 (2026-12-10 14:10:27 KST 최종 검증 완료):

```sh
cd /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp
python3 experiments/lib/summarize.py /home/orca/work/qwen-prep/eval/dev.out.jsonl > "$O/reference.summary.json"
python3 experiments/lib/validate_arm_a.py --dataset /home/orca/data/bootcamp-dummynator-scale --results "$O" --previous-top5 /home/orca/work/qwen-prep/eval/dev.out.jsonl > "$O/validation.json"
```

## 사용량

Qwen 호출 0회, 캐시 적중 0회, prompt 0토큰, completion 0토큰, total 0토큰, Qwen API 비용 US$0. A는 로컬 검색만 수행하므로 Qwen API 키를 읽거나 사용하지 않았고, 저장할 Qwen 응답도 없습니다. 모델별 사용량 파일은 빈 객체([usage.json](usage.json))입니다.

## 실패·명세 차이·남은 일

- 두 검색 실행과 채점 오류는 0/100입니다. 최초 후보 검증에서는 명세의 경로 예시를 따라 `documents/PJ-`로 시작하지 않는 경로를 모두 거부해 실패했습니다. 실제 자료에 `documents/공통보고/`가 존재하고 해당 경로의 후보 문서 24개(청크 211개)가 원본 파일로 확인되어, 검증기만 `documents/` 아래 실제 파일을 허용하도록 고쳤습니다. 원본 `toDoc` 매핑과 검색 결과는 그대로 유지했습니다. 수정 후 후보 단독 검증과 최종 검증 모두 통과했습니다.
- 검색 설정·질문 집합·요약 도구를 바꾸지 않았고, 원본 스크립트와 서비스 코드도 수정하지 않았습니다. 위의 공통보고 경로 외 검색 명세 차이는 없습니다.
- Arm A의 남은 작업은 없습니다. 실행 중 14:09 변경된 비교 축에 관한 `experiments/arms/A.md`의 안내대로 이 결과를 R0의 retrieval-only 기준과 공유 후보 풀로도 사용할 수 있습니다. 원시 결과와 실행 로그는 `/home/orca/work/qwen-exp/results/A/`에 두고, 요약·검증·사용량·시간 기록과 실험용 스크립트를 `experiments/` 아래에 남깁니다.
