# Arm R4-K — AutoRAG Agent, BM25만 + Kiwi (대조군 R4-X)

## 칸
| 칸 | 색인 | 질문 | Agent | n | Qwen |
|---|---|---|---|---|---|
| R4-X.retrieval | KX-B | 원문 | 없음(`minsync query --sparse=false --bm25=true`) | 100 | 0 |
| R4-K.retrieval | KK-B | `question_k` | 없음 | 100 | 0 |
| R4-X | KX-B | 원문 | `AutoRAGAgent.searchDocuments`, topK 5 | 30 (S30) | 있음 |
| R4-K | KK-B | `question_k` 를 Agent 에 넘김 | 같음 | 30 (S30) | 있음 |

## 순서
1. K-prep(아래 Kiwi 공통)을 만든다. 이 runner 가 맡는다.
2. KX-B·KK-B 색인(둘 다 BM25 만, 병렬 2개까지). 각 색인 뒤 `minsync verify --all` 결과를 남긴다.
3. 검색만 두 칸(n=100) → 바로 보고할 수 있다(Qwen 0).
4. Agent 두 칸(S30): `experiments/lib/agent_eval.mjs`(R0 runner 가 만든 실행기)를 `--config experiments/configs/R4-X.json` / `R4-K.json` 으로. 설정은 R0 와 같고 `minSync.sparse = {id:"none"}`, `searchPaths` 만 X/K documents, 작업 공간은 위 색인. R4-K 는 질문으로 `question_k` 를 넘긴다(`--question-field question_k`).
5. 채점: summarize.py + judge.py(정답 비교는 원문 질문·정답으로).

## 해석 주의(REPORT 에 그대로 쓴다)
- Agent 가 스스로 만드는 하위 검색어(질문 분해·다시 쓰기)는 Kiwi 를 거치지 않는다. 그래서 R4-K Agent 칸은 "색인과 첫 질문만 Kiwi"이고, 하위 검색어는 Kiwi 띄어쓰기가 없는 글로 Kiwi 색인을 찾는다. 검색만 칸이 Kiwi 자체의 효과에 더 가깝다.
- Agent 에 넘기는 질문이 형태소 띄어쓰기 형태라 답 생성 글투에 영향이 있을 수 있다.
- Agent 칸은 n=30 이다(한 문항 3.3%p). 검색만 칸 n=100 과 섞지 않는다.
- 대조군은 원본 파일 색인(R4)이 아니라 같은 미러 글 색인(R4-X)이다.

## 예상
K-prep 1~3분(지난 118문서 준비 4.9초 기준으로 976문서를 추정), BM25 색인 각 수 분(추정), 검색만 2×100회 약 3분, Agent 2×30문항 질문당 27~32초 → 직렬 30분, 병렬 2개면 15분.

## Kiwi 공통(G2-K·R4-K·R0-K 같음)

- 결정: 동희님 12/10 14:15 음성(소유자 에이전트 전달) "키위를 쓴 거랑 안 쓴 거랑 이것도 설계해서 실험할 거다." BM25 가 들어간 arm 에만 붙인다.
- Kiwi 규칙 = 앞선 Kiwi 작업의 안 A: `kiwipiepy==0.25.1`, `Kiwi(model_type='cong')`, 줄마다 `' '.join(t.form for t in kiwi.tokenize(line) if t.form.strip())`, 품사 거르지 않음, 줄 경계 유지. **색인 글과 질문 모두** 같은 규칙. 파이썬: `/home/orca/work/qwen-kiwi-exp/.venv/bin/python3` (kiwipiepy 있음, 시스템 python3 에는 없음).
- 앞선 부분 집합 측정(118문서·30문항: 기준 16, A 17, B 16, `/home/orca/work/qwen-kiwi-exp/abc-dev30-partial/report.md`)과 **절대 섞지 않는다.** 이번은 1,062 원본 전체에서 글이 있는 것 전부로 다시 잰다.
- 주의: Kiwi 는 "PJ-018" 을 "PJ - 018" 로 가른다(12/10 14:18 스모크 테스트). PJ 번호가 든 질문의 결과를 따로 본다.
- 원문 글: `/home/orca/work/qwen-kiwi-exp/extracted/documents` (AutoRAG 글 미러 976개, 1,062 원본 중 이미지·html·빈 pdf 86개 제외, 목록은 `/home/orca/work/qwen-kiwi-exp/prep_stats.json` 의 `excluded`). 파일 이름 `documents/…/X.xlsx.md` → 채점용 원본 이름은 끝의 `.md` 를 뗀 `documents/…/X.xlsx`.
- **공정한 대조:** Kiwi 칸의 대조군은 같은 미러 글을 Kiwi 없이 색인한 것(X)이다. 원본 파일로 만든 R0·R4 색인과 비교하지 않는다(파서 경로가 달라짐).
- 공유 준비물(K-prep, R4-K runner 가 한 번 만들고 다른 runner 는 기다렸다 쓴다. 있으면 다시 만들지 않는다):
  - `/home/orca/work/qwen-exp/kiwi/X/documents/` = 미러 글 그대로 복사, `/home/orca/work/qwen-exp/kiwi/K/documents/` = Kiwi 안 A 로 바꾼 사본(줄 수 같음을 assert).
  - `/home/orca/work/qwen-exp/kiwi/questions.k.jsonl` = golden-dev 100문항에 `question_k` 필드를 더한 것.
  - `/home/orca/work/qwen-exp/kiwi/prep.json` = 파일 수, 바이트, 걸린 시간, kiwipiepy 버전.
- 색인(작업 공간 `/home/orca/work/qwen-exp/ws/<이름>/`, `qwen-prep/scripts/index.ts` 를 `experiments/lib/index_cfg.ts` 로 복사해 sparse·bm25 를 인자로 받게 고친다. 원본 스크립트·색인은 고치지 않는다):

  | 이름 | 글 | embedder | sparse | bm25 | 쓰는 칸 |
  |---|---|---|---|---|---|
  | KX-B | X | none | `{id:"none"}` (SPLADE 끔, `NONE_SPARSE_ID`) | `{enabled:true, language:"multilingual"}` | R4-X, 검색만 BM25 |
  | KK-B | K | none | `{id:"none"}` | 같음 | R4-K, 검색만 BM25 |
  | KX-SB | X | none | `native:nlpai-lab/KURE-Sparse-nano` | 같음 | R0-X, 검색만 SPLADE+BM25 |
  | KK-SB | K | none | 같음 | 같음 | R0-K |

  BM25 만 쓰는 KX-B·KK-B 는 ML 모델이 없어 빠르다(추정). SPLADE 가 있는 색인은 지난번 원본 986건에 378,473ms 걸렸다(`/home/orca/work/qwen-prep/index/bootcamp1062.result.json`).
- 검색만(retrieval-only) 칸: Qwen 호출 없음(비용 0), n=100. 색인 작업 공간의 `.autorag/minsync` 에서 `minsync query --format json --vector=false --sparse=<true|false> --bm25=true -k 5 "<질문 또는 question_k>"` (앞선 Kiwi 작업 `eval_abc.py` 와 같은 방식, `nice -n 19`, 스레드 4). 상위 5 청크의 원본 파일을 중복 제거해 `docs`. 채점은 `experiments/lib/summarize.py`.
- 참고(시간이 남을 때만): librarian 의 BM25 토크나이저에 내장 `ko` 설정이 있다(`SUPPORTED_MINSYNC_BM25_LANGUAGES = multilingual, simple, ko, ja, zh, ar`, `minsync/embedder-config.d.ts`, 12/10 14:18 확인). `bm25.language:"ko"` 로 KX 를 한 번 더 색인하면 "Kiwi 전처리 대 내장 한국어 토크나이저" 칸(KX-Bko)을 잴 수 있다.

## 공통 조건 (G1·G2·R0~R5 모두 같음)

- **질문:** `/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl` 100문항(fact 40, relation 20, unanswerable 15, trap 10, summary 10, confidential 5). 필드 `id, type, question, answer, evidence[].file, project`.
- **표본:** 모든 arm이 먼저 **고정 표본 S30**(`experiments/lib/sample30.txt`, 유형 비례·시드 0, 아래 lib가 만든 것)을 돌린다. Agent 경로는 질문당 27~32초라 100문항은 시간이 길다. 시간이 남으면 같은 설정으로 100문항(F100)을 더 돌린다. 표에는 n=30 / n=100을 반드시 적고, 두 표본 숫자를 섞지 않는다.
- **문서:** `/home/orca/data/bootcamp-dummynator-scale/documents` (1,062 파일). 읽기만 한다.
- **top-k = 5:** 생성기에 넘기는 근거와 검색 지표 모두 상위 5. G arm은 청크 5개(문서로 중복 제거하면 5개 이하가 될 수 있음, 그대로 적는다). R arm은 Agent `topK: 5`의 `results` 순서대로 문서 5개.
- **생성기:** `qwen3.7-plus`, `enable_thinking: false`, temperature 0. G arm 고정 지시문은 `experiments/lib/prompts.md` 의 `GEN-v1` (근거 밖이면 "문서에서 찾을 수 없습니다"라고 답하고, 근거 파일 경로를 인용). R arm은 Agent 자체 지시문을 쓴다(바꾸지 않는다).
- **채점(모든 arm 같음):**
  1. 검색: 출력 jsonl 한 줄 `{"id","type","gold","docs","hit","need","ms","err","answer","usage"}` 를 `python3 experiments/lib/summarize.py <jsonl>` 로. hit_all = 근거 파일을 모두 찾은 질문 수 / 근거 있는 질문 수, hit_any = 하나라도 찾은 수. unanswerable 은 검색 점수에서 빠진다.
  2. 답 정확도: `qwen3.8-max`(`enable_thinking:false`, 생성기와 다른 모델) 채점기, 지시문 `JUDGE-v1`(`experiments/lib/prompts.md`): 질문·정답(`answer`)·모델 답을 주고 `{"verdict":"correct|partial|wrong","reason":"…"}` 만 받는다. unanswerable·trap 은 "없다/확인 불가"를 바르게 말하면 correct. 정확도 = correct 수 / n, partial 은 따로 센다. 채점 호출도 캐시한다.
- **엔드포인트:** `QWEN_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` (OpenAI 호환). 리랭크는 `https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-api/v1/reranks`. 키는 `set -a; . ~/.config/qwen-hackathon.env; set +a` 로 환경 변수 `QWEN_API_KEY`에만 넣는다. 키 값을 파일·로그·커밋·보고에 쓰지 않는다.
- **모델:** Qwen 계열만(qwen3.7-plus 생성, qwen3.8-max 채점, text-embedding-v4, qwen3-rerank, 필요하면 qwen3.8-flash). glm·kimi·deepseek 금지.
- **캐시:** Qwen 호출(임베딩·리랭크·생성·채점)은 `/home/orca/work/qwen-exp/cache/<arm>/<sha256(model + "\n" + prompt_version + "\n" + input)>.json` 에 응답과 usage를 저장하고, 있으면 다시 부르지 않는다. 임베딩 캐시는 arm 사이에 공유한다(`cache/emb/`). Agent 내부 호출은 캐시하지 못하므로 fetch 가로채기로 usage만 센다(`agent-gate/gate.mjs` 방식).
- **사용량:** `/home/orca/work/qwen-exp/results/<arm>/usage.json` 에 `{model: {calls, cached_hits, prompt_tokens, completion_tokens, total_tokens}}`. 달러는 공식 가격표를 확인한 경우에만 출처와 함께 적고, 아니면 토큰만. 크레딧 US$100은 서비스와 공유하므로 한 arm이 토큰 300만을 넘기기 전에 멈추고 보고한다.
- **Node 환경(기존 스크립트와 같음):**
  ```sh
  W=/home/orca/work/qwen-prep
  export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
  export HOME="$W/home"
  export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
  export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js"
  export MINSYNC_BINARY="$W/tools/bin/minsync"
  ```
  Python은 표준 라이브러리만 있다(numpy·rank_bm25 없음, 12/10 14:11 확인). 설치하지 말고 표준 라이브러리로 쓴다.
- **위치:** 코드는 `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/` (브랜치 `kodonghui/retrieval-exp`), 큰 산출물은 `/home/orca/work/qwen-exp/`. main에 커밋하지 않는다. 커밋 이메일 `208608866+kodonghui@users.noreply.github.com`, Co-Authored-By 줄 없음. 서비스 문서·코드는 건드리지 않는다. 발표 숫자는 오늘 1,062 문서 측정만 쓰고 예전 PoC(46→93)와 섞지 않는다.
- **결과 표(REPORT.md 와 worker_done 에 그대로):**

  | arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
  |---|---|---|---|---|---|---|---|---|---|
  | … | … | 30 | x/근거 있는 수 | x/… | x/30 (p) | s | … | US$ 또는 "가격 미확인" | 분 |

  표 아래에 결과 파일 경로, 실행 명령, 시작·끝 시각(KST)을 적는다. 숫자는 결과 파일에서만 옮긴다.
- **LangSmith 추적(동희님 12/10 14:13 결정):** 실제 Qwen 호출마다 프로젝트 `autorag-hackathon`, 태그 `R4-K`(칸 이름도 태그로, 예: `R4-X`)로 올린다. 먼저 `. experiments/lib/load_langsmith_key.sh` (LANGSMITH_API_KEY 한 줄만 읽음, 값 출력 금지). Python 은 `experiments/lib/lstrace.py` 의 `trace_llm`, Node(Agent)는 `experiments/lib/lstrace.mjs` 의 `wrapFetchForQwen`·`setTraceContext`. 모든 글은 PII 마스킹을 거친다. 검색만 칸은 Qwen 호출이 없어 추적할 것이 없다. 자세한 것은 `experiments/TRACING.md`. usage.json 기록은 그대로 유지한다.
