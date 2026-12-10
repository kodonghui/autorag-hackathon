# 검색 실험 재설계 실행 명세 (REDESIGN, 2×4×3 = 24칸) — 초안(중단)

- **상태: 초안(중단).** 동희님 16:36 "설계는 Orca 말고 네가 하라고."에 따라 재설계는 사용자님 쪽 세션이 직접 하기로 했고, 이 문서는 그 시점까지 쓴 내용이다(코디네이터 msg_c080054aa6f0). 검토·확정되지 않았으므로 실행 명세로 쓰지 않는다.
- 작성: 재설계 작업자(task_37fb9716239a), 2026-12-10 16:36~16:40 KST. 이 문서를 쓰는 동안 재색인·재추출·Qwen 호출은 하지 않았다(읽기와 파일 분석만).
- 근거 지시(코디네이터 전달): 동희님 16:22 "처음부터 실험 설계 다시 해도 되거든?", 16:27 "꼭 청킹을 그렇게 해야 돼?", "지식 그래프는 어떻게 만드는 거야?", 16:28 "전부 다 다시 설계한 다음에 병렬로 쏴", 16:34 "설계 처음부터 다시 하라 그래" → 틀: 실행 방식 2 × 검색 조합 4 × 지식 그래프 3 = 24칸, 청킹은 기준 하나(msg_ed457ee27729). 예산: 남은 약 75달러 사용 가능(16:26).
- 보호 대상(절대 건드리지 않음): 시연·서비스 색인(workingIndex, approvedIndex, live 볼륨), 진행 중인 R0-X·R0-K, 기존 결과 `results/ALL300/*`, 기존 색인 `qwen-prep/index/bootcamp1062`. 새 산출물은 모두 `/home/orca/work/qwen-exp/redesign/` 아래 새 경로. 17:40 이후 커밋하지 않는다.
- 이름: 발표·README에서는 **"지식 그래프(AutoRAG Agent 결과와 밖에서 결합)"**.

## 0. 결론과 추천

1. **청킹 기준(24칸 공통): 문서 구조 기준, 상한 800자, 겹침 100자, 단위는 글자.** 메일 한 통·워드·한글·PDF·PPT는 문서 하나가 청크 하나(실측 최대 738자라 자를 일이 없음). 엑셀은 시트 단위, 시트가 800자를 넘으면 행 경계에서 자르고 앞 청크 끝 100자 이상(행 단위로 맞춤)을 겹친다. 모든 청크 첫 줄에 `문서: <경로> > <시트>`를 붙인다. 근거는 3절.
2. **24칸 모두 같은 청크·같은 생성기·같은 채점기**를 쓰고, 검색 조합과 지식 그래프만 바꾼다. 생성 입력은 찾은 청크의 원본 문서 전문(최대 5개)이다. Agent 칸은 Agent 자체 답도 따로 채점한다.
3. **희소 KURE는 24칸 모두에서 뺀다.** 일반 RAG 쪽에 같은 것이 없어 두 실행 방식 비교가 어긋나고, 오늘 실측에서 KURE를 더한 R0(test 126/200)가 BM25만 R4(132/200)·R4-X(135/200)보다 답 정확도가 낮았다(유의성 미확인). Agent 기본(KURE+BM25)은 기존 R0 결과를 참고 칸으로 둔다.
4. **기존 결과 중 새 칸과 '같음'인 것은 없다**(청크 기준이 바뀜). 기존 결과는 '옛 청킹' 비교 칸으로 재사용해서, 청크 비교 1~2칸을 새로 돌리지 않아도 된다(6절).
5. **17:40까지 끝날 것 [추정]:** 일반 RAG 12칸(#1~#12)과 Agent BM25만 3칸(#13~#15). Agent 임베딩 9칸(#16~#24)은 임베딩 색인 시간(R1 실측 29.3분) 때문에 17:40을 넘길 가능성이 크다 → 끝난 문항 수(n)를 적고 미완으로 표시. 총비용 약 36달러 [추정].
6. **주요 반론:** 실패 분석과 그래프 항목 설계에 dev·test를 모두 봤으므로 새 숫자는 "독립 일반화 증거"가 아니다. 발표에서는 "재설계 후 같은 300문항 재측정"으로만 말한다.

## 1. 진단 (사실, 근거)

### 1-1. 지금 칸의 청킹·검색

| 칸 | 청킹 | 검색 | 근거 |
|---|---|---|---|
| G1 | 우리 코드 1,000자, 겹침 200자(글자), 1,428청크 | 임베딩만(text-embedding-v4, 1,024차원, cosine) top-5 청크 | `results/ALL300/FREEZE.md:4`, `results/poc-vs-today.md:50-51` |
| G2 / G2-K | G1과 같은 청크 | BM25만(Okapi k1 1.5, b 0.75, 단어+한글 음절 2-gram) / Kiwi 형태소 | `FREEZE.md:5-6` |
| R0·R2·R3·R5(원본 색인) | MinSync `line-cdc`, `max_chunk_size = 4096`, 구분자 `"\n.?!"`, `heading_context = true`, 고정 겹침 없음. 실측 1,724청크, 평균 545자, 최대 1,421자 | Agent 기본: 희소 `KURE-Sparse-nano` + BM25, 밀집 `embedder id = "none"` | `qwen-prep/index/bootcamp1062/ws/.autorag/minsync/.minsync/config.toml`, `experiments/configs/R0.json:4-9`, Lance 실측 |
| R1 | 원본과 같은 청킹, 재색인 | + text-embedding-v4 | `experiments/lib/r1_index.mjs:13` |
| R4 / R4-X / R4-K | 같은 청킹(원본 / 미러 976 / Kiwi 미러) | BM25만 | `experiments/configs/R4-X.json:6-7` |

- **4,096은 무엇의 단위인가:** AutoRAG librarian 2.16.4는 이 값을 MinSync 청커의 `max_chunk_size`로 그대로 넘긴다(`qwen-prep/tools/npm/node_modules/@autorag/librarian/dist/index.js:6158-6159`, 타입 `dist/minsync/types.d.ts:39-41`은 `maxChunkSize?: number`만 있고 단위 설명 없음). 글자·바이트·토큰 중 무엇인지는 **미확인**이다(MinSync 소스를 이번 시간 안에 찾지 못함). 다만 파싱 문서 976개는 최대 1,641자·2,635바이트라 어느 단위여도 이 상한은 한 번도 걸리지 않았다.
- **1,724청크는 크기가 아니라 제목 경계에서 나뉜 결과다.** 문서별 청크 수: 1개 426, 2개 352, 3개 198(Lance `documents.lance` path별 집계). 예: PJ-001 총판견적 v1.xlsx는 `## 견적서`, `## 배포정보 (hidden)` 시트별로 청크가 되고, 사업번호는 숨은 시트 청크에만 있다.
- **임베딩은 알아서 되는가:** AutoRAG는 설정에 적은 것만 색인 때 자동으로 만든다. 원본 색인은 희소 KURE와 BM25만 켜져 있고 밀집 임베딩은 `id = "none"`이라 만들지 않았다. 밀집 임베딩은 R1·R5처럼 임베더를 설정해 다시 색인한 칸, 그리고 우리 코드가 직접 부른 G1에서만 쓰였다. 이번 24칸에서 임베딩을 쓰는 칸은 새 색인 때 임베더를 설정한다(4절).

### 1-2. 자료와 파싱

- 원본 1,062개: xlsx 473, docx 200, pdf 100, eml 100, hwpx 63, pptx 50, html 26, jpg 25, png 25. 색인된 976개는 AutoRAG 파서가 Markdown으로 바꾼 것(엑셀은 시트별 `##` 제목과 `[시트!범위] 값` 줄, 메일은 제목·보낸이·본문). 빠진 86개: html 26·jpg 25·png 25는 파싱 단계에 없음, 스캔 PDF 10개는 빈 Markdown(`results/data-stats.json` index_coverage).
- 파싱 문서 길이(글자, 중앙값/최대): xlsx 1,375/1,641, pdf 589/738, docx 479/732, eml 405/464, hwpx 330/380, pptx 325/360. 1,000자를 넘는 것은 452개이고 거의 모두 엑셀이다.
- test 근거 있는 170문항 중 14문항은 근거가 미색인 PDF 3개·이미지 11개에만 있어 검색 상한이 156/170이다(`results/poc-vs-today.md:11`). AutoRAG 파서 진단에 `NEEDS_OCR … ocr: true (CLI --ocr-mode on)` 안내가 있다(`results/R1/index-result.json` diagnostics) → 5절.

### 1-3. 실패 표본 (R3, dev+test 300문항 중 relation·summary 비정답 57건)

| 유형·판정 | 정답 근거 다 찾음 | 일부 놓침 |
|---|---:|---:|
| relation partial 23 | 7 | 16 |
| relation wrong 7 | 4 | 3 |
| summary partial 24 | 0 | 24 |
| summary wrong 3 | 0 | 3 |

직접 읽은 14건(시드 1 무작위, 판정 이유 원문): 검색 폭 부족 7건(summary는 근거 4개가 필요한데 top-5에 공통보고가 끼어듦, 예 DEV-038), 근거는 있는데 칸 누락 4건(발주번호·납품장소·고객사, 예 TEST-017·099·182), 채점 v1이 덧붙인 정보를 partial로 처리 2건(DEV-017·039), 날짜 라벨 혼동 1건(TEST-020). **청킹 때문에 실패한 사례는 표본에서 찾지 못했다.**

### 1-4. 지식 표 v2(지금 방식)가 하는 일

- 입력: 파싱 Markdown 문서 전문 1개 = qwen3.7-plus 호출 1번(`qwen-prep/scripts/extract_v2.py:33-45`). 프롬프트 `kt-v2`가 뽑는 항목은 8개: 매입·매출 단가, 매입·매출 공급가, 장비 수량, 납품일, 사양, 품목(같은 파일 9-20행). 칸: project, item, value, date, previous_value, reason, status, source.
- 결과: 3,831행. 분포 품목 850, 장비 수량 839, 납품일 786, 사양 643, 매입 공급가 250, 매입 단가 242, 매출 단가 111, 매출 공급가 110. 추출 실측 입력 1,067,693·출력 317,626토큰, 850.7초(`kt-bootcamp-v2/stats.json`).
- 검색: 질문에서 `PJ-\d{3}`와 질문에 그대로 들어 있는 값 문자열을 찾고 → 사업 최대 3개의 모든 행 → 항목 이름 겹침·최신 날짜 순 → 행의 원본 문서 순위 → 검색 결과와 RRF k=60 → top-5 문서(`experiments/lib/r3_graph.py` expand·rrf). 행 자체(값·이유)는 생성 입력에 넣지 않는다.
- 한계: relation·summary 정답 항목(구축 시작, 검수일·결과, 점검일, 발주번호, 납품장소, 서비스 태그, 고객사, 총판·담당, 전력, 후속 조치)은 거의 뽑지 않는다. 그래서 지금 그래프는 사실상 "사업번호 → 그 사업 문서 목록"으로만 일한다. 300문항 모두 질문에 사업번호가 있다(golden 집계).

### 1-5. 어제 PoC와의 차이

전체 대조는 `results/poc-vs-today.md`를 그대로 쓴다. PoC: 한 회사 1,001개(.md·CSV), 본문 500~800자·겹침 100자, 메일·회의 한 건 단위, 표는 행 단위, 질문 100개, 요청값 정오 채점(partial 없음), 벡터만 46 → BM25+벡터+RRF+리랭커 93. **"BM25 하나로 100/100" 원 기록은 찾지 못했다.** 가장 가까운 것은 BM25 단독 검색 hit@5 94/95, 작은 평가 집합 15/15, 답 100/100은 지식 그래프 단독(TASK-017)이다(poc-vs-today.md:10, 34-40).

## 2. 24칸 표

용어: **BM25** = 단어 일치 검색. **임베딩(밀집)** = 뜻 비교 검색(text-embedding-v4, 1,024차원). **리랭커** = 후보 25개를 질문과 다시 비교해 순서를 매기는 모델(qwen3-rerank). **희소 KURE** = 한국어 모델이 단어 가중치를 학습한 검색(이번 24칸에서는 뺌). **지식 표** = 지금 v2 행 표 방식. **지식 그래프 RAG** = 엔터티·관계 그래프를 따라 찾고 그 사실을 답 생성에 함께 넣는 방식(4절).

번호: 실행 방식이 바깥(#1~#12 일반 RAG, #13~#24 AutoRAG Agent), 검색 조합이 가운데, 지식 그래프가 안쪽.

| # | 실행 방식 | 검색 조합 | 지식 그래프 | 검색 실행 | 결합·생성 | 17:40 전 [추정] |
|---|---|---|---|---|---|---|
| 1 | 일반 RAG | BM25만 | 없음 | G-B (우리 코드) | GEN | 됨 |
| 2 | 일반 RAG | BM25만 | 지식 표 | G-B | v2 RRF → GEN | 됨 |
| 3 | 일반 RAG | BM25만 | 지식 그래프 RAG | G-B | v3 RRF + 사실 카드 → GEN-G | 됨(v3 추출 뒤) |
| 4 | 일반 RAG | 임베딩만 | 없음 | G-E | GEN | 됨 |
| 5 | 일반 RAG | 임베딩만 | 지식 표 | G-E | v2 RRF → GEN | 됨 |
| 6 | 일반 RAG | 임베딩만 | 지식 그래프 RAG | G-E | v3 → GEN-G | 됨 |
| 7 | 일반 RAG | BM25+임베딩 | 없음 | G-BE (RRF k=60) | GEN | 됨 |
| 8 | 일반 RAG | BM25+임베딩 | 지식 표 | G-BE | v2 RRF → GEN | 됨 |
| 9 | 일반 RAG | BM25+임베딩 | 지식 그래프 RAG | G-BE | v3 → GEN-G | 됨 |
| 10 | 일반 RAG | BM25+임베딩+리랭커 | 없음 | G-BER | GEN | 됨 |
| 11 | 일반 RAG | BM25+임베딩+리랭커 | 지식 표 | G-BER | v2 RRF → GEN | 됨 |
| 12 | 일반 RAG | BM25+임베딩+리랭커 | 지식 그래프 RAG | G-BER | v3 → GEN-G | 됨 |
| 13 | Agent | BM25만 | 없음 | A-B (색인 NC-B) | GEN(+Agent 자체 답) | 됨 |
| 14 | Agent | BM25만 | 지식 표 | A-B | v2 RRF → GEN | 됨 |
| 15 | Agent | BM25만 | 지식 그래프 RAG | A-B | v3 → GEN-G | 경계 |
| 16 | Agent | 임베딩만 | 없음 | A-E (색인 NC-E) | GEN(+자체 답) | 넘길 가능성 큼 |
| 17 | Agent | 임베딩만 | 지식 표 | A-E | v2 RRF → GEN | 넘길 가능성 큼 |
| 18 | Agent | 임베딩만 | 지식 그래프 RAG | A-E | v3 → GEN-G | 넘길 가능성 큼 |
| 19 | Agent | BM25+임베딩 | 없음 | A-BE (색인 NC-BE) | GEN(+자체 답) | 넘길 가능성 큼 |
| 20 | Agent | BM25+임베딩 | 지식 표 | A-BE | v2 RRF → GEN | 넘길 가능성 큼 |
| 21 | Agent | BM25+임베딩 | 지식 그래프 RAG | A-BE | v3 → GEN-G | 넘길 가능성 큼 |
| 22 | Agent | BM25+임베딩+리랭커 | 없음 | A-BER (NC-BE + rerank) | GEN(+자체 답) | 넘길 가능성 큼 |
| 23 | Agent | BM25+임베딩+리랭커 | 지식 표 | A-BER | v2 RRF → GEN | 넘길 가능성 큼 |
| 24 | Agent | BM25+임베딩+리랭커 | 지식 그래프 RAG | A-BER | v3 → GEN-G | 넘길 가능성 큼 |

- 검색 실행은 8번(G-B, G-E, G-BE, G-BER, A-B, A-E, A-BE, A-BER)뿐이다. 지식 그래프 3단계는 같은 검색 결과 위에 결합·생성만 바꾸므로 검색을 다시 하지 않는다.
- 공통 조건: golden-dev 100 + golden-test 200 = 300문항, 질문 원문 그대로. 검색 결과는 top-5 청크 → 원본 문서 경로(중복 제거, 최대 5개). 생성 qwen3.7-plus, thinking 끔, temperature 0, GEN-v1(`experiments/lib/prompts.md:3`); 지식 그래프 RAG 칸만 GEN-v1에 `[그래프 사실]` 블록을 더한 `GEN-v1-G`. 채점 qwen3.8-max JUDGE-v2(`experiments/lib/prompts.md:36` 이하, 병행 작업자 ctx_af90a83502aa가 확정한 버전 그대로. v2.1로 확정되면 그 이름을 결과에 적음).
- 지표: hit@5 all(근거 다)·any(하나라도), 근거 있는 255문항 기준. 값 맞힘·이유까지 맞힘(JUDGE-v2의 두 판정), 전체 300문항 기준. partial 별도, 유형별 표, Wilson 95%, 같은 ID 쌍 McNemar(기준 칸 #1). dev·test·300 합계를 모두 적는다.

### 2-1. Agent의 'BM25만'과 Agent 기본 설정의 차이

| | Agent 기본(지금 R0) | 이번 #13~#15 'BM25만' |
|---|---|---|
| 희소 | KURE-Sparse-nano 켬 | 끔(`sparse.id = "none"`) |
| BM25 | 켬(multilingual) | 켬(multilingual) |
| 밀집 | 끔 | 끔 |
| 청크 | 원본 파싱 line-cdc 제목 단위 | 새 청크 기준(3절) |

KURE를 빼는 근거: 일반 RAG와 같은 검색 재료로 맞춰야 두 실행 방식의 차이를 "Agent를 거친 효과"로 읽을 수 있다. 또 오늘 실측은 KURE가 답 정확도를 올린다는 근거를 주지 않았다(R0 test 126/200, hit_all 79/170 대 R4 132/200, 75/170, `results/ALL300/aggregate.json` deck_rows). 반론: hit_all은 KURE 쪽이 4개 많아 검색만 보면 KURE가 약간 낫다. 그래서 R0를 참고 칸으로 남긴다.

## 3. 청킹 기준 (24칸 공통)

### 3-1. 정한 값과 근거

| 항목 | 값 | 근거 |
|---|---|---|
| 방식 | 문서 구조 기준(메일 한 통, 문서 하나, 엑셀 시트) | PoC의 메일 한 통·회의 한 건 단위, 우리 자료는 메일·워드·PDF·PPT 모두 738자 이하 |
| 상한 | 800자 | PoC 500~800자. 우리 문서 중앙값 690자라 엑셀 외에는 자르지 않음 |
| 겹침 | 100자(엑셀 시트를 나눌 때만, 행 경계에 맞춰 100자 이상이 되는 최소 행 수) | PoC 100자. 나머지 문서는 한 청크라 겹침이 필요 없음 |
| 단위 | 글자(Python `len`), 머리말 줄은 상한에 넣지 않음 | 1,000자·4,096처럼 단위가 불분명한 숫자를 피함 |
| 머리말 | 각 청크 첫 줄 `문서: <상대 경로> > <시트 이름>` | 사업번호·문서 종류·버전이 경로에 있음. 숨은 시트에만 사업번호가 있던 문제를 없앰 |
| 표 한 행 단위 | 채택 안 함, 행 경계에서만 자름 | 행 하나에는 사업번호·라벨이 없는 경우가 많음(예 `[견적서!C34:I34] 부가세 포함 | 37,614,621`) |

- 고려한 대안: 고정 500·1,000·2,000자(1,000자는 엑셀만 2조각으로 자르고 나머지는 문서 전체와 같음), 문장 단위+겹침(표 문서가 473/976이라 문장 경계가 거의 없음), 부모-자식(우리 생성 입력이 이미 원본 문서 전문이라 같은 효과). 1차 자료(청킹 일반론 문헌) 확인은 이후 보강이다. 이 기준은 오늘 자료 실측과 어제 PoC 기록에서 정했다.
- 반론: 청킹은 1-3절 표본에서 주원인이 아니었으므로, 청크를 바꿔도 점수 차이가 작을 수 있다. 그 경우 결과는 "청킹보다 검색 조합·그래프가 컸다"로 읽는다.

### 3-2. 같은 청크를 두 실행 방식에 쓰는 방법 (Qwen 0)

- 새 스크립트 `experiments/lib/rd_chunk.py`: 입력 `/home/orca/work/qwen-kiwi-exp/extracted/documents`(R4-X 미러와 같은 976개 `.md`, `experiments/lib/kiwi_prep.py:11,17`) → 출력 `/home/orca/work/qwen-exp/redesign/NC/chunks/<상대 경로>__cNN.md`(청크 하나 = 파일 하나), `NC/chunks.jsonl`(id, doc, text), `NC/prep.json`(파일 수, SHA-256).
- `^#{1,6} ` 제목 줄은 `[제목] `로 바꿔 line-cdc가 청크 파일 안에서 다시 자르지 않게 한다. 청크 파일 최대 800자 + 머리말이라 4,096을 넘지 않는다(글자 기준 3바이트를 곱해도 약 2,700바이트 [추정]).
- 일반 RAG는 `NC/chunks.jsonl`을, Agent는 `NC/chunks/` 폴더를 색인한다. 검색 채점 때 `__cNN.md`를 떼어 원본 문서 경로로 바꾼다.
- **통과 조건:** Agent 색인의 Lance 청크 수 = 청크 파일 수. 다르면 실제 분포를 기록하고 진행(칸 옆에 "실측 청크 n" 표시).

## 4. 검색 조합 명세

### 4-1. 일반 RAG (우리 코드, `experiments/lib/g_rag_common.py` 기반 새 `rd_grag.py`)

| 조합 | 구현 |
|---|---|
| G-B BM25만 | G2와 같은 Okapi(k1 1.5, b 0.75, 단어+한글 음절 2-gram), `NC/chunks.jsonl` |
| G-E 임베딩만 | text-embedding-v4, 1,024차원, cosine(G1 코드). 청크 임베딩은 한 번 만들어 `NC/emb.v4.jsonl`에 캐시, 질문 300개 임베딩 캐시 |
| G-BE BM25+임베딩 | 각 top-50을 RRF k=60 → top-5 |
| G-BER +리랭커 | G-BE RRF top-25 → qwen3-rerank(`experiments/lib/all300_r2_reference.py`의 호출 그대로) → top-5 |

### 4-2. AutoRAG Agent (새 색인 3개, 설정 파일 고정)

| 색인 | 설정 파일 | minSync | 작업공간 |
|---|---|---|---|
| NC-B | `experiments/configs/NC-B.json` | `maxChunkSize 4096, embedder {id:"none"}, sparse {id:"none"}, bm25 {enabled:true, language:"multilingual"}` (R4-X.json과 같고 searchPaths만 `redesign/NC/chunks`) | `redesign/NC-B/ws` |
| NC-E | `experiments/configs/NC-E.json` | embedder text-embedding-v4(R1과 같은 원격 설정·로컬 relay), sparse none, `bm25 {enabled:false}` | `redesign/NC-E/ws` |
| NC-BE | `experiments/configs/NC-BE.json` | embedder text-embedding-v4, sparse none, bm25 켬 | `redesign/NC-BE/ws` |

- A-BER = NC-BE + Agent `rerank` 옵션 qwen3-rerank topN 25(R2-in 로컬 프로토콜 어댑터, `experiments/lib/r2_adapter.mjs`).
- Agent topK 5, 동시 16(최대 32), 429·시간 초과 때 낮춤, 문항 오류 재시도 1회(ALL300과 같음).
- NC-E의 `bm25 enabled:false`가 실제로 BM25를 끄는지는 미확인이다. 색인 뒤 R1처럼 채널 확인(`results/R1/channel.*.json` 방식)으로 BM25 채널이 비었는지 본다. 끄지 못하면 #16~#18은 "임베딩만 불가"로 미완 처리.

## 5. 지식 그래프 명세

### 5-1. 없음 / 지식 표 / 지식 그래프 RAG

| 단계 | 입력 | 후보 찾기 | 결합 | 생성 입력 |
|---|---|---|---|---|
| 없음 | — | — | — | top-5 문서 전문 |
| 지식 표 | 지금 v2 3,831행 그대로(재추출 없음, `results/R3/kt.rows.jsonl`과 SHA 같음) | `r3_graph.py` expand 그대로 | 검색 문서 순위와 RRF k=60 → top-5 (Agent 칸은 **Agent 밖에서** 결합) | top-5 문서 전문 |
| 지식 그래프 RAG | 새 v3 엔터티·관계 그래프 | 질문 → 엔터티 → 1단계 이웃 사실 → 근거 문서 | 같은 RRF k=60 → top-5 | top-5 문서 전문 + `[그래프 사실]` 최대 40줄 |

### 5-2. 지식 그래프는 어떻게 만드나 (동희님 질문에 대한 답)

1. 문서마다 Qwen에게 "이 문서의 사업·거래처·사람·장비·일정·값과 그 관계를 정해진 칸으로 뽑아라"를 한 번 묻는다(976호출 안팎).
2. 같은 이름을 하나로 맞춘다(5-4절).
3. "사업 —관계→ 대상"과 "그 사실 —근거→ 문서"를 잇는다. 이렇게 이어진 연결 전체가 그래프다.
4. 질문이 오면 질문에서 엔터티(사업번호·모델명·회사명)를 찾고, 이어진 사실과 근거 문서를 따라가 후보와 사실 카드를 만든다.

### 5-3. 스키마와 추출 프롬프트 `kt-v3`

- 노드: 사업(PJ-xxx), 고객사, 총판, 사람(역할), 품목(모델명), 문서(경로·종류·버전), 일정(구축 시작·종료, 납품, 검수, 정기점검), 장소(납품장소·출발장소), 장비 식별(서비스 태그), 발주(발주번호), 값(단가·공급가·제안가·수량·사양·전력).
- 관계: 사업–고객→고객사, 사업–총판→총판, 총판·고객사–담당→사람, 사업–품목→품목{수량}, 사업–일정→{종류, 날짜, 결과}, 사업–발주→발주번호–납품장소→장소, 사업–장비→서비스 태그, 값–변경 전→값{이유, 날짜, 상태, 근거 메일}, 모든 사실–근거→문서.
- 저장 한 줄: `{"project","entity_type","entity","relation","value","unit","date","previous_value","reason","status","doc_type","source"}`. **값과 '바뀐 이유'는 같은 줄**에 둔다. 그래프 DB 없이 표준 라이브러리로 메모리에 올린다.
- 항목은 정답이 아니라 **문서 종류별 라벨**에서 정했다(`documents/PJ-018/` 파일 종류 20개: 매출·총판·유지보수 견적, 발주서, 납품요청·납품확인, 구축계획·WBS, 검수확인, 정기점검, 전력량정보, 변경협의 메일·변경회의록, 장비라벨).
- 새 스크립트 `experiments/lib/rd_extract_kg3.py`(`qwen-prep/scripts/extract_v2.py`를 복사, 프롬프트·출력만 바꿈). 입력은 v2와 같은 staging 맵 `/home/orca/work/qwen-prep/index/bootcamp1062/ws/.autorag/.minsync-autorag-staging.json`(비어 있지 않은 976). qwen3.7-plus, thinking 끔, temperature 0, 문서 전문 1개 = 1호출(최대 1,641자라 자르지 않음), 동시 16, 캐시 키 = 모델+`kt-v3`+프롬프트+파일+본문 해시. source·doc_type은 스크립트가 경로에서 채운다. 출력 `/home/orca/work/qwen-exp/redesign/KG3/rows.jsonl`, `stats.json`.

```
너는 업무 인수인계 문서에서 사실을 뽑아 지식 그래프의 줄로 만든다. JSON만 출력한다.
문서 종류는 파일 이름에서 알 수 있다(예: 발주서, 검수확인, 정기점검, 변경협의).
규칙:
- 문서에 라벨로 적힌 값만 뽑는다. 라벨 이름을 relation에 그대로 쓴다(예: 발주번호, 납품장소, 검수 결과, 구축 시작, 대당 전력, 총판 담당).
- 날짜는 YYYY-MM-DD. 금액은 숫자만, 단위는 unit에.
- 납품일·구축 시작·검수일·점검일을 서로 바꿔 쓰지 않는다. 라벨이 다르면 다른 relation이다.
- 이전 값과 바뀐 이유가 문서에 있으면 같은 줄의 previous_value, reason에 넣는다. 없으면 null.
- status: 확정|제안|취소|언급.
- 사람은 entity_type "사람", 역할(영업 담당, 총판 담당, 고객 담당)을 relation에.
- 문서에 없는 내용은 지어내지 않는다. 값이 없으면 {"rows":[]}.
형식: {"rows":[{"project":"PJ-001","entity_type":"사업|고객사|총판|사람|품목|일정|장소|장비|발주|값","entity":"이름 또는 값의 주인","relation":"라벨","value":"값","unit":null,"date":null,"previous_value":null,"reason":null,"status":"확정"}]}
```

### 5-4. 엔터티 이름 맞추기와 이웃 탐색

- 사업번호는 정규식, 경로의 사업 폴더와 다르면 경로를 쓰고 불일치 수 기록. 회사·사람·모델명은 공백·괄호·"(주)" 제거 후 소문자 키로 묶는다. relation은 라벨 사전("검수일자"→"검수일", "납품 장소"→"납품장소")으로 맞추고 사전에 없는 라벨 수를 기록.
- 탐색(`experiments/lib/rd_graph3.py`, `r3_graph.py` 복사): 질문의 사업번호·이름 일치 → 그 사업의 1단계 이웃 사실 → 질문과 relation 이름의 단어·2-gram 겹침 순, 같으면 최신 날짜 순 → (a) 근거 문서 순위(RRF용), (b) 상위 40줄을 `[그래프 사실]` 표로. 2단계 확장(같은 총판의 다른 사업)은 끔(질문이 모두 사업 단위).

### 5-5. 추출 품질 점검: 표본 20건 정답 대조

- 표본: dev의 relation 10·summary 10, 시드 0, 그래프 결과를 보기 전에 ID 고정(`redesign/KG3/sample20.txt`).
- 정답을 `키: 값`으로 나눠, 그 사업의 v3 줄에 같은 relation(라벨 사전 적용)·같은 값(공백·쉼표·단위 정규화 후 일치)이 있는지 본다. 칸 단위 재현율, 값이 틀린 줄, relation 이름이 달라 놓친 줄을 기록(`experiments/lib/rd_kg3_check.py`, Qwen 0).
- 이 대조로 프롬프트를 고쳐 다시 돌리지 않는다(정답을 본 조정이 되므로). 숫자는 진단으로만 보고한다.

## 6. 기존 칸 대응표 (재사용)

| 기존 칸 | 가장 가까운 새 칸 | 같음/비슷함 | 차이 | 재사용 |
|---|---|---|---|---|
| G2 | #1 | 비슷함 | 청크 1,000자/200자, 생성 입력이 청크 | 청크 비교 칸(옛 청킹) |
| G2-K | #1 | 비슷함 | + Kiwi 형태소, 청크 | Kiwi 참고 |
| G1 | #4 | 비슷함 | 청크 1,000자/200자, 생성 입력이 청크 | 청크 비교 칸 |
| R4 | #13 | 비슷함 | 원본 line-cdc 제목 단위 청크, 점수는 Agent 자체 답 | 청크 비교 칸(옛 청킹) |
| R4-X | #13 | 비슷함 | 미러 976 line-cdc 제목 단위, Agent 자체 답 | 청크 비교 칸 |
| R4-K | #13 | 비슷함 | + Kiwi 미러 | Kiwi 참고 |
| R0 | (#13 + KURE) | 비슷함 | KURE 켬, 옛 청크 | KURE 참고 칸 |
| R1 | #19 | 비슷함 | KURE 켬, 옛 청크 | 참고 |
| R2-in | #22 | 비슷함 | KURE 켬, 임베딩 없음, 옛 청크 | 참고 |
| R2-reference | #10 | 비슷함 | AutoRAG Lite 후보 top-50(KURE+BM25), 임베딩 없음, 검색만 | 검색 참고 |
| R3 | #14 | 비슷함 | KURE 켬, 옛 청크 | 지식 표 참고 |
| R5 | #23 | 비슷함 | KURE 켬, 옛 청크 | 참고 |
| A / R0-lite | — | — | Agent 없이 Lite 검색만 | 검색 참고 |
| R0-X·R0-K | — | — | 진행 중, 건드리지 않음 | — |

- '같음'은 없다(청크 기준과 KURE가 바뀜). 기존 결과는 JUDGE-v2 재채점본(병행 작업)으로 같은 표에 '옛 청킹' 줄로 넣는다. 그래서 **청크 크기 비교 1~2칸은 새로 돌리지 않고 G2·R4-X 재채점본으로 대신한다.** 최고 칸이 Agent 임베딩 계열로 나오면 그때 옛 청킹 R1·R5와 비교한다.

## 7. 실행 순서·명령·병렬 수 (17:40 전에 끝날 칸을 앞에)

작업공간 `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp`. 새 결과는 `/home/orca/work/qwen-exp/redesign/<칸>/`. 시작 전 `python3 /home/orca/work/qwen-usage/report.py --json > /home/orca/work/qwen-exp/redesign/budget.before.json`.

| 순서 | 작업자 | 일 | 명령(요지) | 시간 [추정] | 근거 실측 |
|---|---|---|---|---|---|
| 1 | W-CHUNK | 청크 만들기 → NC-B 색인 → 청크 수 확인 | `python3 experiments/lib/rd_chunk.py`; R4-X 색인 절차(`experiments/lib/all300_kiwi_run.sh` 색인 단계)를 `configs/NC-B.json`, 새 `HOME`으로 | 3분 | R4 BM25 색인 31.03초 |
| 1 | W-KG | v3 추출 976문서 | `python3 experiments/lib/rd_extract_kg3.py <staging.json> '*' 10000 /home/orca/work/qwen-exp/redesign/KG3` | 10~15분 | v2 850.7초 |
| 1 | W-EIDX | NC-E·NC-BE 색인(임베딩) 동시 시작 | R1 색인 절차(`experiments/lib/r1_index.mjs`)를 새 config·새 작업공간으로 | 10~30분 | R1 원본 파싱 포함 1,758.6초 |
| 2 | W-GRAG | 청크 임베딩 캐시 → #1·#4·#7·#10 검색 → #1·#2·#4·#5·#7·#8·#10·#11 생성·채점 | `python3 experiments/lib/rd_grag.py run --combo B|E|BE|BER --kg none|kt2 --split dev|test` | 15~20분 | G2 생성·채점 0.00183달러/문항 |
| 2 | W-AB | #13 Agent 300문항 | `node experiments/lib/agent_eval.mjs --config experiments/configs/NC-B.json --ws /home/orca/work/qwen-exp/redesign/NC-B/agentws --sample all --golden /home/orca/data/bootcamp-dummynator-scale/golden-<split>.jsonl --question-field question --out /home/orca/work/qwen-exp/redesign/A-B/<split>.agent.jsonl` (`AGENT_CONCURRENCY=16 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1`) | 20~25분 | R4-X dev 572.52초 + test 888.63초 |
| 3 | W-KG | 표본 20건 대조 → #3·#6·#9·#12 | `python3 experiments/lib/rd_kg3_check.py`; `rd_grag.py … --kg kg3` | 10분 | — |
| 3 | W-AB | #13 GEN·채점, #14·#15 결합 → 생성·채점 | `python3 experiments/lib/rd_combine.py --retrieval A-B --kg none|kt2|kg3` (`r3_all300.py` 복사, `--rows` 인자 추가) | 10분 | R3 증분 0.00236달러/문항 |
| 4 | W-AE | 색인 끝나면 A-E·A-BE·A-BER Agent 3개 동시 → #16~#24 | 2단계와 같은 명령, config만 NC-E·NC-BE(+rerank) | 25분+α | R1 Agent 0.01254달러/문항 |
| 5 | 집계 | 24칸 + 옛 청킹 줄, McNemar | `experiments/lib/all300_aggregate.py`를 복사한 `rd_aggregate.py` | 5분 | — |

- 병렬: 1단계 3개 동시, 2단계 2개 동시(일반 RAG 생성·채점은 칸마다 동시 8~16), 4단계 Agent 3개 동시. Qwen 동시 요청이 몰리면 429 → 각 작업자 감속. CPU를 쓰는 색인은 `nice -n 10`, 진행 중인 R0-X·R0-K와 같은 작업공간을 쓰지 않음.
- 예상 끝: 16:55 시작 시 #1~#12 17:20 전후, #13~#15 17:30 전후, #16~#24 17:45 이후 [추정]. 17:35에 끝난 칸만 집계하고, 나머지는 끝난 문항 수 n과 "미완"을 적는다.

## 8. 비용 추정 (정가, `/home/orca/work/qwen-usage/prices.json` 2026-12-10 14:15 읽음 기록, 할인·캐시 미반영) [추정]

| 항목 | 계산 근거 | 추정 USD |
|---|---|---:|
| KG v3 추출 | v2 입력 1.07M×0.4 + 출력 2배 가정 0.64M×1.6 | 1.5 |
| 청크·질문 임베딩(일반 RAG + Agent 색인 2개) | 약 1M자 × 3회, v4 0.07달러/100만 토큰 | 0.3 |
| 리랭커(#10·#22 검색) | R2-reference 0.00252달러/문항 × 600 | 1.5 |
| Agent 검색 4개 | R4-X 0.00888, R1 0.01254, R5 0.01212달러/문항 × 300 | 13.5 |
| 24칸 생성·채점 | R3 증분 0.00236달러/문항 × 300 × 24, 그래프 사실 카드 8칸 추가분 포함 | 19.0 |
| 합계 | | **약 36** |

- 남은 약 75달러(동희님 16:26) 안이다. 집계 스냅샷 기준 오늘 정가 추정 사용 30.62달러(`results/ALL300/aggregate.json` budget_latest 16:28:11). 콘솔 금액과 정가 추정은 기준이 달라 숫자가 다르다.

## 9. 미색인 자료 (선택, 24칸과 섞지 않음)

- html 26: 표준 라이브러리 `html.parser`로 본문 텍스트화(Qwen 0). 스캔 PDF 10: AutoRAG 파서 `ocr: true`(`--ocr-mode on`) 안내가 있음(`results/R1/index-result.json`). 이미지 50: 같은 OCR 경로 또는 Qwen 시각 모델 — OCR 엔진·모델과 단가 미확인(`prices.json`에 시각 모델 없음).
- 넣을 경우 최고 칸 하나에만 "자료 범위 확대" 칸으로 추가하고, test 근거 14문항(PDF 3·이미지 11)의 hit 변화를 따로 적는다.

## 10. 안 되면 발표에 쓸 것 / 이후로 미룰 것

- 마감 전에 새 칸이 안 끝나면 발표에는 지금 결과(R3 test 138/200, 지식 그래프는 Agent 결과와 밖에서 결합)와 진단 세 줄(문서가 작아 청크 크기는 주원인이 아님, 여러 문서 검색 폭, 그래프 항목 범위)만 쓴다.
- 이후로 미룸: MinSync 4,096 단위 소스 확인, 청킹 일반론 1차 자료, AutoRAG·KURE·Qwen 임베딩 1차 문서 링크(이번에는 웹 문서를 열지 않았고 사실 주장은 모두 로컬 파일·명령 결과에서 옴), 실패 표본 확대(fact·trap 포함), 새 문항으로 독립 test.

## 11. 근거 파일

- 결과: `/home/orca/work/qwen-exp/results/ALL300/aggregate.json`, `ALL300/FREEZE.md`, `ALL300/cost-projection.md`, `ALL300/R3/{dev,test}.judged.jsonl`, `ALL300/R4-X/*wall_seconds`, `ALL300/G1/test.embed.timing.json`, `/home/orca/work/qwen-exp/results/R1/index-result.json`, `/home/orca/work/qwen-exp/results/data-stats.json`, `/home/orca/work/qwen-exp/results/poc-vs-today.md`.
- 코드: `experiments/DESIGN.md`, `experiments/configs/{R0,R4,R4-X}.json`, `experiments/lib/{r3_graph.py,kiwi_prep.py,all300_kiwi_run.sh,agent_eval.mjs,r3_all300.py,g_rag_common.py,r1_index.mjs,prompts.md}`, `/home/orca/work/qwen-prep/scripts/extract_v2.py`, `/home/orca/work/qwen-prep/tools/npm/node_modules/@autorag/librarian/dist/{index.js,minsync/types.d.ts}`.
- 색인(읽기만): `/home/orca/work/qwen-prep/index/bootcamp1062/ws/.autorag/minsync/.minsync/config.toml`, `…/store/documents.lance`, staging 맵.
- 자료: `/home/orca/data/bootcamp-dummynator-scale/golden-{dev,test}.jsonl`, `documents/`.
