# 검색 개선 실험 설계: 희소 → 하이브리드 → 리랭커 → 지식 그래프

- 목표 문장: "Qwen과 AutoRAG로 RAG/지식 그래프 시스템을 만들어 벤치마크를 여기서 여기까지 올렸다."
- 근거 결정: 동희님 음성 결정(12/10 13:50–13:57, 소유자 에이전트 전달) "리랭커랑 지식 그래프를 할지 안 할지 그거를 설계 쫙 하고 그 실험 병렬로 싹 돌리면 되지 않아?", "리랭커도 넣자 … 그래프레그도 짬뽕하면 좋겠고".
- 범위: 실험만. 승인된 기획서는 리랭커·지식 그래프를 빼 두었으므로, 결과가 좋아 서비스에 넣는 일은 범위 변경이며 따로 승인을 받는다. 서비스 문서·코드는 바꾸지 않는다.
- 작성: 설계 worker, 12/10 14:00 KST. arm별 실행 명세는 `arms/A.md`~`arms/E.md` (각각 단독으로 읽어도 되게 공통 조건을 포함).

## 1. 기준선(파일에서 확인)

`/home/orca/work/qwen-prep/eval/dev.out.jsonl` 을 `lib/summarize.py` 로 다시 계산한 값이 `dev.summary.json` 과 같다(12/10 14:00 확인).

| 지표 | 값 | n |
|---|---|---|
| hit_all (근거 파일 모두 찾음) | 34 | 85 |
| hit_any (하나라도 찾음) | 57 | 85 |
| relation 유형 hit_all | 2 | 20 |
| summary 유형 hit_all | 0 | 10 |
| evidence_recall | 0.414 | 근거 파일 전체 |
| 지연 중앙값 | 1,715.5ms | 100 |

설정: KURE-Sparse-nano 희소 + BM25, 밀집 임베딩 없음, maxChunkSize 4096, 문서 단위 상위 5 (`index/bootcamp1062/config.json`, `eval_retrieve.ts` topK 5).

## 2. 지표 정의(모든 arm 같음)

- 질문: `golden-dev.jsonl` 100문항 중 근거가 있는 85문항(fact 40, relation 20, summary 10, trap 10, confidential 5). unanswerable 15문항은 점수에서 빠진다.
- 질문마다 최종 **문서 상위 5개**(중복 제거)를 근거 파일과 비교한다. 리랭커·그래프가 후보를 더 많이 봐도 마지막에는 5개로 자른다(공정 비교).
- hit_all, hit_any, 유형별 hit_all, evidence_recall, 지연 중앙값, 오류 수. 계산 스크립트는 `lib/summarize.py` 하나.
- 보조: 후보 50개 안의 recall(리랭커의 천장).
- 과적합 방지: 변형 고르기는 dev로, 고른 설정 하나와 기준선만 `golden-test.jsonl` 로 한 번 더 잰다. 발표 숫자는 test 쪽을 먼저 쓴다.

## 3. 실행 가능성 확인(설계자 스모크 테스트, 12/10 14:00 KST)

엔드포인트 `https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` (기존 index·gate 설정과 같음). `token-plan.maas.qwencloudapi.com` 의 `/models` 는 빈 목록을 돌려주어 쓰지 않는다.

| 확인 | 결과 |
|---|---|
| `/models` | 107개. 임베딩: `text-embedding-v4`, `text-embedding-v3`, `qwen3.7-text-embedding`. rerank 이름 없음 |
| `/embeddings` text-embedding-v4 | 200, 차원 1024, 2문장 usage 17토큰 |
| `/embeddings` qwen3.7-text-embedding | 200, 차원 1024, 같은 2문장 usage 45토큰 |
| `compatible-api/v1/reranks` qwen3-rerank | 200, 관련 문서 0.895 / 무관 문서 0.276, usage 59토큰 (목록에 없지만 동작) |
| 같은 경로 gte-rerank-v2 | 404 model_not_found |
| `compatible-mode/v1/rerank` | 404 |
| chat qwen3.8-flash | 200, 3.24초, 추론 토큰 106 → LLM 리랭크에 쓰면 `enable_thinking:false` 필요 |
| chat qwen4-max (max_tokens 50) | 200, 추론 토큰만 50, 본문 비어 있음 |

## 4. Arm별 방법과 파라미터

| arm | 방법 | 핵심 파라미터 | Qwen 모델 |
|---|---|---|---|
| A 기준선 | 기존 색인 희소 검색 다시 재기 + 후보 50 저장 | topK 5 / 50, 색인 재생성 없음 | 없음 |
| B 하이브리드 | A + 청크 밀집 임베딩, RRF 결합 | 4096자 청크, 코사인 상위 50 청크→문서 최고점, RRF k=60, 가중 (1,1)·(1,0.5) | text-embedding-v4 (시간 되면 qwen3.7-text-embedding B2) |
| C 리랭커 | A·B 중 나은 쪽의 상위 30 청크를 리랭크 | 청크 앞 2,000자, 문서 점수=청크 최고점, 변형 C2=RRF 섞기 | qwen3-rerank (실패 시 qwen3.8-flash, thinking 끔) |
| D GraphRAG | 지식 표 2,845행을 그래프로: 개체→프로젝트→관련 행→원본 파일, 문서 검색과 RRF | 개체 = PJ 번호 정규식 + 표 value 정확 일치, 프로젝트 최대 3, RRF k=60 (1,1)·(0.5,1) | D-rule 없음 / D-llm qwen3.8-flash |
| E 최고 조합 | 희소+밀집+그래프 3-way RRF → 리랭크 → 그래프 다시 섞기 중 최고 | dev에서 고르고 test로 한 번 검증 | 캐시 재사용 |

AutoRAG Agent 경로(@autorag/librarian 2.16.4, `agent-gate/gate.mjs`): 질문 1개 27,120ms였으므로(`host-043406/gate-result.json`) E 단계에서 dev 20문항 표본만 A·E 두 설정으로 잰다. retrieval-only 표와 섞지 않는다.

## 5. 설계 그림

```mermaid
flowchart LR
  Q["질문<br/>golden-dev 85"] --> S["A 희소 검색<br/>KURE-Sparse + BM25"]
  Q --> V["B 밀집 검색<br/>text-embedding-v4"]
  Q --> G["D 그래프 확장<br/>개체 → 프로젝트 → 관련 행"]
  KT[("지식 표<br/>2,845행")] --> G
  IDX[("AutoRAG 색인<br/>1,062 파일, 청크 4096")] --> S
  IDX --> V
  S --> F["RRF 결합<br/>k=60"]
  V --> F
  G --> F
  F --> R["C 리랭커<br/>qwen3-rerank, 상위 30 청크"]
  R --> T["문서 상위 5"]
  T --> M["채점<br/>hit_all · hit_any · 유형별"]
```

arm 대응: A = S→T, B = S+V→F→T, C = (A 또는 B)→R→T, D = S+G→F→T, E = S+V+G→F→R→T. Mermaid 렌더는 이 문서 작성 시점에 확인하지 못했다(미확인).

## 6. 시간·비용 예상(추정, 실제 값은 각 arm의 usage.json으로 바꾼다)

| arm | 시간(추정) | Qwen 토큰(추정) | 근거 |
|---|---|---|---|
| A | 5분 | 0 | 지연 중앙값 1,715.5ms × 100 × 2회 |
| B | 15~20분 | 임베딩 약 100만 | 지식 표 추출이 986 파일에 prompt 853,213토큰(`kt-bootcamp/stats.json`) |
| C | 5~10분 | 리랭크 300만 이하 | 100문항 × 30청크 × 약 1,000토큰 |
| D | 5분 (D-llm +5분) | 0 (D-llm 5만 이하) | LLM 없는 규칙 확장 |
| E | 20분 + Agent 20분 | 캐시 재사용, Agent 40회 | gate 1회 27초, qwen3.7-plus 여러 번 |

달러 금액은 공식 가격표를 확인하지 않아 적지 않았다. 각 worker가 가격표 출처를 확인한 경우에만 달러로 바꾼다. 전체 크레딧 US$100은 서비스와 공유하므로, 한 arm이 토큰 500만을 넘기기 전에 멈추고 보고한다(설계자가 정한 안전선, 되돌릴 수 있음).

## 7. 순서와 의존

A를 먼저(5분, 후보 파일 생성) → B·D 병렬 → C는 A 후보로 먼저, B가 낫으면 B 후보로 다시 → E. 14:45 첫 결과 목표: A·B·C(A 후보)·D-rule.

## 8. 위험

- 4096자 청크는 밀집 임베딩에 길다(모델 입력 한도 안이지만 의미가 흐려질 수 있음). B에서 1024자 청크 변형은 시간이 남을 때만.
- 지식 표는 Qwen이 뽑은 것이라 틀린 행이 있을 수 있다. D는 행의 source 파일만 쓰므로 값이 틀려도 파일은 맞을 수 있다.
- png 근거 4개는 색인에 없어 어느 arm도 못 찾는다(`dev.summary.json` gold_in_unindexed_formats).
