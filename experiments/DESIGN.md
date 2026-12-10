# 검색 실험 설계: 일반 RAG 대 AutoRAG Agent (+임베딩·리랭커·지식 그래프·BM25)

- 목표 문장: "Qwen과 AutoRAG로 RAG/지식 그래프 시스템을 만들어 벤치마크를 여기서 여기까지 올렸다."
- 근거 결정
  - 12/10 13:50–13:57 동희님 음성 결정(소유자 에이전트 전달): "리랭커도 넣자 … 그래프레그도 짬뽕하면 좋겠고".
  - 12/10 14:15 동희님 음성 결정(Kiwi 축 추가): "키위를 쓴 거랑 안 쓴 거랑 이것도 설계해서 실험할 거다." → BM25 가 들어간 arm 에만 Kiwi 켬/끔(1-1절).
  - **12/10 14:09 동희님 음성 결정(비교 축 변경, 이 문서가 따르는 것):** "일반 레그 있잖아. 임베딩만으로 하는 거, 사람들이 임베딩으로만 하는 거랑 BM식으로만 하는 거랑 비교해서 오토레그로 하는 거. 오토레그에다가 임베딩 붙인 거, 리랭크 합친 거, 그래프 합친 거, BM식으로 합친 거, 아니면 다섯 개 짬뽕을 해도 … 그걸 비교하고 싶은 거야." (요지, 소유자 에이전트 전달)
- 앞 설계의 arm A~E 는 이 문서로 대체한다. 이미 끝난 arm A 결과는 4절대로 다시 쓴다.
- 범위: 실험만. 어느 R arm 을 서비스에 넣을지는 승인된 기획서 범위 변경이라 stage 08 전에 동희님 답이 필요하다. 서비스 문서·코드는 바꾸지 않는다.
- 발표 숫자는 오늘 1,062 문서 측정만 쓰고, 예전 PoC(46→93)와 섞지 않는다.
- 작성: 설계 worker, 12/10 14:15 KST(Kiwi 축 14:20 추가). arm 명세: `arms/G1.md`, `G2.md`, `R0.md`~`R5.md`, Kiwi 칸 `G2-K.md`, `R4-K.md`, `R0-K.md` (각각 공통 조건 포함, 단독으로 읽어도 됨).

## 1. Arm 한눈에

| arm | 무엇 | AutoRAG 를 거치는 범위 | 우선순위 |
|---|---|---|---|
| G1 | 일반 RAG, 임베딩만(text-embedding-v4, 1,000자 청크) | 없음(파싱 결과 .md 만 공유) | 1 |
| G2 | 일반 RAG, BM25만(표준 라이브러리 Okapi, 1,000자 청크) | 없음(파싱 결과 .md 만 공유) | 1 |
| R0 | AutoRAG Agent 기본(희소 SPLADE + BM25, 4,096 청크) | 검색·근거 병합·답 생성 전부 `AutoRAGAgent.searchDocuments` | 1 |
| R1 | R0 + 밀집 임베딩(MinSync embedder = text-embedding-v4) | 전부 Agent 안(재색인). 원격 임베더가 안 되면 R1-ext = Agent 결과 + 외부 밀집 RRF, "AutoRAG 밖 결합" 표시 | 2 |
| R2 | R0 + 리랭커 qwen3-rerank | R2-in = Agent `rerank` 옵션(openrouter provider + baseUrl, 필요하면 로컬 어댑터). 안 되면 R2-post = Agent 결과 25개를 외부 리랭크 | 2 |
| R3 | R0 + 지식 그래프(지식 표 v2, 안 끝났으면 v1) | 기본은 Agent 결과 + 그래프 후보 RRF(Agent 밖 결합). 되면 R3-tool = `tools: AgentTool[]` 로 Agent 안 그래프 | 2 |
| R4 | BM25: 기본에 이미 있음 → 대신 **BM25만 Agent**(SPLADE 끔) ablation | 전부 Agent 안(재색인) | 3 |
| R5 | 모두 합치기(+ R5a·R5b·R5c 조합) | 각 구성요소가 고른 방식 그대로, 표에 줄마다 표시 | 1 (R1~R3 방식 정해진 뒤) |

### 1-1. Kiwi 켬/끔 축(BM25 가 있는 arm 만)

| 칸 | 비교 | 색인·글 | n | Qwen | 우선순위 |
|---|---|---|---|---|---|
| G2-K | G2 대 G2-K: 같은 청크·BM25 식, 토큰화만 "단어+음절 2-gram" → Kiwi 형태소 | AutoRAG 파싱 결과 청크(G2 와 같음) | 100 | 생성·채점만 | 4 (바로 시작 가능) |
| R4-K | R4-X 대 R4-K: Agent, BM25 만(SPLADE 끔) | 미러 글 976개 X / Kiwi 사본 K, 색인 KX-B·KK-B | 검색만 100, Agent 30 | 검색만 0 | 5 |
| R0-K | R0-X 대 R0-K: Agent 기본(SPLADE+BM25) | KX-SB·KK-SB | 검색만 100, Agent 30 | 검색만 0 | 6 (시간이 남을 때) |

- Kiwi 규칙은 앞선 Kiwi 작업의 안 A(kiwipiepy 0.25.1 cong, 모든 형태소를 공백으로, 색인 글과 질문 모두). 앞선 118문서·30문항 부분 집합 결과(기준 16, A 17, B 16)와 섞지 않는다.
- 대조군은 같은 미러 글을 Kiwi 없이 색인한 것(X)이다. 원본 파일 색인(R0·R4)과 직접 비교하지 않는다.
- Agent 칸 주의: Agent 가 스스로 만드는 하위 검색어는 Kiwi 를 거치지 않는다. Kiwi 자체 효과는 검색만 칸(n=100)이 더 잘 보여 준다.
- 스모크 테스트(12/10 14:18): venv 파이썬에서 kiwipiepy 0.25.1 로드 4.3초, "PJ-018 정기점검 결과를 알려줘" → "PJ - 018 정기 점검 결과 를 알리 어 주 어". 프로젝트 번호가 "PJ - 018" 로 갈라진다(BM25 에서 PJ 번호 일치가 약해질 수 있음, 결과에서 확인할 것).

**R4 사실:** 현재 기본 색인 `index/bootcamp1062/ws/.autorag/minsync/.minsync/config.toml` 에 `[sparse] id = "native:nlpai-lab/KURE-Sparse-nano"` 와 `[bm25]` 절이 있고 gate.mjs 도 `bm25:{enabled:true}` 다(12/10 14:10 확인). "R0 + BM25" 는 R0 와 같으므로 재지 않고, 빼 보기(R4)로 SPLADE 의 몫과 "같은 BM25 라도 Agent 를 거친 효과"(R4 대 G2)를 잰다.

## 2. 같은 조건

- 질문: golden-dev 100문항. **먼저 고정 표본 S30**(`lib/sample30.txt`, 유형 비례 fact 12·relation 6·unanswerable 4·trap 3·summary 3·confidential 2, 시드 0, `lib/make_sample30.py`)을 모든 arm에서 돌린다. Agent 경로가 질문당 27~32초(gate 기록)라 100문항 × 6개 R arm 은 14:45 까지 불가능하다. G1·G2 와 시간이 남는 R arm 은 100문항(F100)도 돌리고, 표에 n 을 꼭 적는다. n=30 숫자는 표본 오차가 크다(한 문항 = 3.3%p).
- 생성기 qwen3.7-plus(thinking 끔, temperature 0), top-k 5.
- 채점: 검색 hit_all·hit_any(`lib/summarize.py`), 답 정확도는 qwen3.8-max 채점기 `JUDGE-v1`(`lib/prompts.md`, 생성기와 다른 모델). 지연 중앙값, Qwen 토큰(모델별), 비용(가격표 확인 시만).

## 3. 실행 가능성 확인(설계자, 12/10)

| 확인 | 결과 | 시각 |
|---|---|---|
| `/models` (ws-xy0x6eo72e8uuer8 ap-southeast-1) | 107개, `text-embedding-v4`·`text-embedding-v3`·`qwen3.7-text-embedding` 있음, rerank 이름 없음 | 14:00 |
| `/embeddings` v4, qwen3.7-text-embedding | 둘 다 200, 차원 1024 | 14:00 |
| `compatible-api/v1/reranks` qwen3-rerank | 200, 문서 2개 0.895/0.276, usage 59토큰 | 14:00 |
| librarian 2.16.4 rerank provider | `openrouter`, `dazzi` 둘뿐(node 로 `SUPPORTED_RERANK_PROVIDERS` 출력) → qwen3-rerank 를 Agent 안에 넣는 것은 미확인, R2 runner 가 먼저 확인 | 14:10 |
| librarian 임베더 설정 | `MinSyncEmbedderConfig` 에 `id, baseUrl, apiKeyEnv, dimension…` 있음. OpenAI 호환 원격 id 문자열은 미확인 | 14:10 |
| librarian 그래프 옵션 | `agent.d.ts` 에 graph 없음, `tools?: AgentTool[]` 있음 | 14:13 |
| Python | 표준 라이브러리만(numpy·rank_bm25 없음) | 14:11 |
| 지식 표 v2 | `kt-bootcamp-v2/rows.jsonl` 2,004행, 추출 진행 중 | 14:11 |

## 4. 옛 arm A 결과를 어디에 쓰나

옛 arm A runner(dispatch ctx_93b3bc7e8925)는 이미 끝났다: `/home/orca/work/qwen-exp/results/A/` (lite.retrieve, 기존 색인, n=100). `summary.json` hit_all 34/85·hit_any 57/85·relation 2/20·summary 0/10 으로 기준선과 같고, 상위 50 문서 recall(`summary50.json`)은 hit_all 56/85·hit_any 80/85, 실행 144초.
- **R0 retrieval-only 줄:** Agent 없이 AutoRAG Lite 검색만 한 값으로 결과 표에 따로 적는다. R0 Agent 와의 차이가 "Agent 를 거친 효과"다.
- **공유 후보 풀:** `dev.cands50.jsonl` 은 R2 의 retrieval-only 리랭크 참고값과, Agent 결과가 늦을 때 R3·R5a 의 문서 후보로 쓴다.

## 5. 설계 그림

```mermaid
flowchart LR
  Q["질문<br/>golden-dev S30 / 100"] --> G1["G1 임베딩만<br/>text-embedding-v4"]
  Q --> G2["G2 BM25만<br/>Okapi"]
  Q --> AG["AutoRAG Agent<br/>searchDocuments, topK 5"]
  P[("AutoRAG 파싱 결과<br/>1,062 파일")] --> G1
  P --> G2
  subgraph AUTORAG["AutoRAG 안"]
    AG --> IX["MinSync 색인<br/>SPLADE + BM25 (R0)<br/>+ 밀집 (R1)<br/>BM25만 (R4)"]
    AG --> RR["rerank 옵션<br/>qwen3-rerank (R2-in)"]
    AG --> TL["사용자 도구<br/>그래프 조회 (R3-tool)"]
  end
  KT[("지식 표 v2<br/>개체·관계")] --> TL
  KT --> F["Agent 밖 결합<br/>RRF k=60 (R3, R5)"]
  AG --> F
  G1 --> GEN["답 생성<br/>qwen3.7-plus"]
  G2 --> GEN
  F --> GEN
  AG --> ANS["Agent 답"]
  GEN --> J["채점<br/>hit_all · hit_any<br/>답 정확도 qwen3.8-max"]
  ANS --> J
```

Mermaid 렌더는 확인하지 못했다(이 서버에 mmdc 없음).

## 6. 병렬 실행 계획

| 단계 | 동시에 돌릴 arm | 조건 |
|---|---|---|
| 1 (지금) | G1, G2, R0, **R1 재색인 시작**, R2 연결 확인(질문 1개) | 서로 의존 없음. R0 는 기존 색인 복사본 사용 |
| 2 | R3(R0 결과 + 지식 표), R2 평가, R5a(R0 + 리랭크 + 그래프) | R0 S30 끝난 뒤 |
| 3 | R1 평가, R5, R5b·R5c, R4 | R1 색인 끝난 뒤. R4 는 시간이 남을 때 |
| Kiwi | G2-K 바로 시작(G2 의 chunks.jsonl 만 필요). R4-K: K-prep → KX-B·KK-B 색인 → 검색만 2칸(n=100, Qwen 0) → Agent 2칸(S30). R0-K: K-prep 뒤 KX-SB·KK-SB 색인 → 같은 순서 | 우선순위는 G1·G2·R0·R5 다음. 색인은 CPU 를 쓰므로 R1 재색인과 동시에 2개까지만 |

시간이 모자라면 G1·G2·R0·R5(R1 이 늦으면 R5a) 를 먼저 끝낸다. 14:45 첫 결과 목표: G1·G2·R0 S30, R5a S30.

## 7. 시간·비용 예상(추정, 실제는 각 arm usage.json)

| arm | 시간(추정) | Qwen 토큰(추정) | 근거 |
|---|---|---|---|
| G1 | 임베딩 15~20분 + 3분 | 임베딩 약 100만, 생성·채점 S30 약 10만 | 지식 표 추출 prompt 853,213토큰/986 파일(`kt-bootcamp/stats.json`) |
| G2 | 5분 | 생성·채점 S30 약 10만 | 근거 5청크 × 약 500토큰 |
| R0 | 8~15분 | 실측 | gate 1회 27,120ms(`agent-gate/host-043406/gate-result.json`) |
| R1 | 재색인 20~40분 + 15분 | 임베딩 약 100만 + 실측 | 위와 같음 |
| R2 | 15분 | 리랭크 S30 약 75만 | 25개 × 약 1,000토큰 × 30 |
| R3 | 5분 | 생성·채점만 | 그래프 Qwen 호출 0 |
| R4 | 재색인 + 15분 | 실측 | — |
| R5 | 15~20분 | 캐시 재사용 + 실측 | — |

달러는 공식 가격표를 확인하지 않아 적지 않았다. 한 arm 이 토큰 300만을 넘기기 전에 멈추고 보고한다(설계자가 정한 안전선, 바꿀 수 있음). 크레딧 US$100 은 서비스와 공유한다.

## 8. 추적

동희님 12/10 14:13 결정으로 실험 Qwen 호출을 LangSmith 프로젝트 `autorag-hackathon` 에 arm 태그로 올린다. 보내는 글은 PII 마스킹 후에만 보낸다. 방법과 확인 결과는 `TRACING.md`.

## 9. 위험

- n=30 은 작다. 발표에 쓸 비교는 F100 이 나온 arm 끼리 우선하고, S30 만 있는 arm 은 n 을 함께 말한다.
- G arm 은 AutoRAG 파싱 결과를 빌려 쓰므로, "일반 RAG"가 실제보다 유리할 수 있다(파서 차이를 뺀 비교).
- R2-post·R3·R1-ext 처럼 Agent 밖에서 결합한 arm 은 "AutoRAG Agent 로 했다"고 말하면 안 된다. 표의 "AutoRAG 경유 범위" 칸을 그대로 쓴다.
- 지식 표는 Qwen 이 뽑은 것이라 틀린 행이 있을 수 있다. 그래프는 행의 원본 파일만 쓰므로 값이 틀려도 파일은 맞을 수 있다.
- png 근거 4개는 색인에 없어 어느 arm 도 못 찾는다(`eval/dev.summary.json` gold_in_unindexed_formats).
