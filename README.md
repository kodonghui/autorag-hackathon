# 나, 갈게 — AI 인수인계

**시연 영상:** [나, 갈게 — 3분 시연 영상 (MP4)](https://github.com/kodonghui/autorag-hackathon/blob/82d28df5eeafee90ffc99ebfee092e08acdeb769/docs/13-presentation/v1/na-galge-3min-v1.mp4)

## 문제

전임자가 떠나는 순간 흩어진 문서를 찾고 누락된 내용을 확인하는 부담이 후임자에게 넘어간다. 업무의 변경 이력, 판단 근거, 다음 일정이 문서와 개인의 경험에 나뉘어 있다는 문제에서 시작했다. 업무 지식을 출처와 함께 정리하고 검토·승인한 뒤, 다음 담당자가 질문하고 지식을 갱신하는 서비스를 설계했다.

## 해결 방법

**나, 갈게**는 인수인계를 한 번 작성하는 문서에서 지속적으로 갱신하는 지식 흐름으로 전환했다.

| 역할 | 서비스 흐름 |
| --- | --- |
| 전임자 A | 자료를 올리면 알파봇이 업무 지식을 추출해 초안을 작성한다. 빈칸을 자료에서 찾고 확인이 필요한 내용을 A에게 질문한다. |
| 검토자 C | 초안과 근거를 검토하고 승인한다. 승인본을 고정하고 버전별 검색 색인 및 워크플로우 패키지를 생성한다. |
| 후임자 B | 승인본을 읽고 베타봇에게 질문한다. 미확인 항목은 ‘모름’으로 안내하고 C에게 문의할 수 있다. |
| 지식 갱신 | C가 문의에 답하면 새 승인본을 생성한다. 새 색인을 준비하는 동안 직전 준비된 승인 버전과 그 버전을 근거로 답한다. |

시연 PJ-018에서 문서 업로드, 수량 5→6 확인, 알파봇 빈칸 보완, C 승인, B 질문, 문의 답변과 새 버전 생성을 잇는 흐름을 구현했다.

## 설계와 구현

CORTHEX의 단계별 산출물을 바탕으로 도메인, 정책, 계약, 화면을 먼저 연결하고 백엔드·프론트엔드를 병렬 개발했다.

| 단계 | 설계·구현 산출물 |
| --- | --- |
| 도메인과 기획 | [도메인](docs/01-domain/domain.md)과 [서비스 기획](docs/02-prd/brief.md), [요구사항](docs/02-prd/requirements.md)으로 A·B·C 역할, 버전과 업무 지식을 정의했다. |
| 정책과 DDD | [정책](docs/02-prd/policies.md) 및 [DDD](docs/01-domain/domain.md)에서 작업본·승인본 경계, 질문·승인·문의·색인 상태 전이를 정리했다. |
| 사용자 흐름과 화면 | [사용자 흐름](docs/03-user-flow/flows.md)과 [와이어프레임](docs/05-wireframe/README.md)으로 역할별 화면 및 상태를 설계했다. |
| ERD·API | [ERD](docs/05-erd/erd.md), [API](docs/06-api/api.md), [OpenAPI](docs/06-api/openapi.json)로 데이터 구조와 요청·응답·모의 계약을 통일했다. |
| 기능 명세·WBS | [통합 기능 명세](docs/04-functional-spec/spec.md)와 [WBS](docs/10-wbs/wbs.md)로 요구사항·화면·계약·테스트를 연결하고 병렬 개발의 접점을 정했다. |
| 개발·QA | 백엔드 Node.js/TypeScript, LangGraph.js와 웹 화면을 개발하고 Docker로 통합했다. [실제 백엔드 검증](docs/12-qa/backend-live-report.md)과 [브라우저 검증](web/QA-real.md)으로 PJ-018의 A→C→B→문의→v2 흐름과 다운로드를 확인했다. |

알파봇과 베타봇은 별도의 LangGraph.js 그래프로 구현했다. 작업본 색인과 승인본 색인을 분리하고 승인 버전별 검색 범위를 고정했다.

## 사용 모델

| 모델 | 쓰임 |
| --- | --- |
| qwen3.7-plus | 자료 값·날짜·출처 추출, 알파봇 초안·보완 질문, 베타봇 답변·문의 초안 생성. AutoRAG Agent 내부 LLM으로도 사용 |
| qwen3.8-max | 검색 실험의 답변 채점 |
| qwen4-max | 1차 부가 실험에서 R3의 최종 답변 생성 모델을 교체해 비교 |
| qwen3-rerank | 실험의 검색 후보 재순위화 |
| text-embedding-v4 | 실험의 밀집 벡터 임베딩 |
| KURE-Sparse-nano | 서비스 기본 희소 검색 임베딩(비LLM, BM25와 결합) |

## AutoRAG Agent 적용 위치

서버는 `@autorag/librarian` 2.16.4의 AutoRAG Agent를 LangGraph.js 노드에서 호출하도록 구현했다. 알파봇의 `search_materials`는 작업본 색인을 대상으로 빈칸의 근거를 찾는다. 베타봇의 `search_approved`는 질문 시작 시 고정한 **승인본 색인**을 검색한다. `read_knowledge`·`decide_unknown`에서 버전과 근거를 확인한 뒤 Qwen이 근거 있는 답을 생성한다. 서비스 기본 검색은 희소 KURE와 BM25 조합이다.

### 알파봇

그래프: [`alpha.mmd`](docs/10-wbs/graphs/alpha.mmd)

```mermaid
%%{init: {'flowchart': {'curve': 'linear'}}}%%
graph TD;
	__start__([<p>__start__</p>]):::first
	read_knowledge(read_knowledge)
	compare_candidates(compare_candidates)
	write_draft(write_draft)
	search_materials(search_materials)
	make_question(make_question)
	apply_reply(apply_reply)
	__end__([<p>__end__</p>]):::last
	apply_reply --> __end__;
	compare_candidates --> write_draft;
	make_question --> __end__;
	read_knowledge --> compare_candidates;
	__start__ -. &nbsp;a_reply&nbsp; .-> apply_reply;
	__start__ -. &nbsp;generate&nbsp; .-> read_knowledge;
	write_draft -. &nbsp;failed&nbsp; .-> __end__;
	write_draft -. &nbsp;draft_ready&nbsp; .-> search_materials;
	search_materials -. &nbsp;none_or_failed&nbsp; .-> __end__;
	search_materials -. &nbsp;evidence_or_A_confirmation&nbsp; .-> make_question;
	classDef default fill:#f2f0ff,line-height:1.2;
	classDef first fill-opacity:0;
	classDef last fill:#bfb6fc;

```

### 베타봇

그래프: [`beta.mmd`](docs/10-wbs/graphs/beta.mmd)

```mermaid
%%{init: {'flowchart': {'curve': 'linear'}}}%%
graph TD;
	__start__([<p>__start__</p>]):::first
	classify_scope(classify_scope)
	search_approved(search_approved)
	read_knowledge(read_knowledge)
	decide_unknown(decide_unknown)
	compose_answer(compose_answer)
	compose_inquiry(compose_inquiry)
	__end__([<p>__end__</p>]):::last
	compose_answer --> __end__;
	compose_inquiry --> __end__;
	__start__ -. &nbsp;inquiry_selected&nbsp; .-> compose_inquiry;
	__start__ -. &nbsp;ask&nbsp; .-> classify_scope;
	classify_scope -. &nbsp;outside_or_failed&nbsp; .-> __end__;
	classify_scope -. &nbsp;in_scope&nbsp; .-> search_approved;
	search_approved -. &nbsp;failed&nbsp; .-> __end__;
	search_approved -. &nbsp;retrieved&nbsp; .-> read_knowledge;
	read_knowledge -. &nbsp;failed&nbsp; .-> __end__;
	read_knowledge -. &nbsp;valid_scope&nbsp; .-> decide_unknown;
	decide_unknown -. &nbsp;unknown_or_failed&nbsp; .-> __end__;
	decide_unknown -. &nbsp;answerable&nbsp; .-> compose_answer;
	classDef default fill:#f2f0ff,line-height:1.2;
	classDef first fill-opacity:0;
	classDef last fill:#bfb6fc;

```

## 실행 방법

Docker와 Docker Compose, Linux용 MinSync 실행 파일을 준비했다. 상세 설정과 검증 명령은 [서버 실행 안내](server/README.md)를 참조한다. `compose.dev.yaml`의 호스트 경로는 환경에 맞게 `MINSYNC_HOST_BINARY`, `MINSYNC_HOST_LIBC`(필요 시), `AUTORAG_HOST_CACHE`, `BOOTCAMP_HOST_DIR`, `BOOTCAMP_HOST_PREP`로 지정할 수 있다. 시연 자료는 별도로 준비하여 브라우저에서 업로드한다.

1. 저장소 루트에서 Qwen API 키를 **서버 환경 변수 `QWEN_API_KEY`** 로 입력하도록 구성했다.
2. 사용량 프록시가 미리 실행된 호스트에서는 기본 `QWEN_BASE_URL`(로컬 서비스 프록시)을 사용했다. 별도 터미널에서 소켓 릴레이를 실행해 컨테이너와 호스트 프록시를 연결한다.

```bash
mkdir -p "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}"
chmod 700 "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}"
python3 server/scripts/proxy-relay.py host "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}/relay.sock"
```

직접 API에 연결하는 환경은 발급받은 Qwen OpenAI 호환 API 주소를 서버 환경 변수 `QWEN_BASE_URL`에 지정한다. MinSync·자료·프록시의 실행 환경은 저장소 외부의 준비 항목이다.

```bash
set +x
read -rsp 'QWEN_API_KEY: ' QWEN_API_KEY; echo
export QWEN_API_KEY
export LANGSMITH_TRACING=false
docker compose -f compose.dev.yaml up --build
```

3. 기본 포트는 8080이며 `HANDOFF_PORT`로 변경할 수 있다. 브라우저에서 [실제 서비스](http://127.0.0.1:8080/?mock=0)를 열고 A → C → B 순서로 역할을 전환한다.

## 검색 실험

### 1차 실험 — 검색 구조 비교

초기 12칸으로 검색 조합을 비교한 뒤 R0-X·R0-K까지 확장했다. 개발 100문항·테스트 200문항을 동일하게 사용해 테스트 분할에서 14개 답변 실험을 완료했다. 기준: ALL300 집계(2026-12-10 17:19:16 KST, JUDGE-v1). G2는 일반 BM25이며 차이는 동일 문항의 exact McNemar 양측 검정입니다. G1은 밀집 임베딩, G2-K는 형태소 BM25, R0는 희소 KURE+BM25 Agent, R1은 밀집 임베딩 추가, R2-in은 리랭커 추가, R3는 Agent와 지식 그래프 후보 결합, R4는 BM25 단독 Agent입니다.

기존 답변 4칸을 경량 JUDGE-v2.4로 재채점했다(검증 완료 4/4칸). 값 맞힘은 전체 테스트 문항, 이유 맞힘은 이유 평가 대상, 이유까지 맞힘은 같은 대상에서 값과 이유가 모두 맞은 비율입니다.

| 실험 칸 | 평가 문항 n | 정답률(v1) | 95% 구간 | G2 대비 | p | 값 맞힘(v2) | 이유 맞힘(v2) | 이유까지 맞힘(v2) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 200/200 | 42.0% (84/200) | 35.4%–48.9% | -11.5%p | 0.000191 | — | — | — |
| G2 | 200/200 | 53.5% (107/200) | 46.6%–60.3% | +0.0%p | 1 | 51.0% (102/200) | 41.5% (44/106) | 40.6% (43/106) |
| G2-K | 200/200 | 49.5% (99/200) | 42.6%–56.4% | -4.0%p | 0.291 | — | — | — |
| R0 Agent | 200/200 | 63.0% (126/200) | 56.1%–69.4% | +9.5%p | 0.00338 | — | — | — |
| R1 Agent | 200/200 | 59.5% (119/200) | 52.6%–66.1% | +6.0%p | 0.0884 | — | — | — |
| R2-in Agent | 200/200 | 63.0% (126/200) | 56.1%–69.4% | +9.5%p | 0.000546 | — | — | — |
| R3 RRF + GEN | 200/200 | 69.0% (138/200) | 62.3%–75.0% | +15.5%p | 3.35e-07 | 68.5% (137/200) | 55.7% (59/106) | 55.7% (59/106) |
| R4 Agent | 200/200 | 66.0% (132/200) | 59.2%–72.2% | +12.5%p | 0.000112 | — | — | — |
| R4-X Agent | 200/200 | 67.5% (135/200) | 60.7%–73.6% | +14.0%p | 2.46e-07 | 69.5% (139/200) | 60.4% (64/106) | 57.5% (61/106) |
| R4-K Agent | 200/200 | 62.5% (125/200) | 55.6%–68.9% | +9.0%p | 0.00792 | — | — | — |
| R5 RRF + GEN | 200/200 | 68.0% (136/200) | 61.2%–74.1% | +14.5%p | 4.87e-06 | 67.0% (134/200) | 53.8% (57/106) | 53.8% (57/106) |
| R5 raw Agent top25 | 200/200 | 63.0% (126/200) | 56.1%–69.4% | +9.5%p | 0.0054 | — | — | — |
| R0-X Agent | 200/200 | 66.5% (133/200) | 59.7%–72.7% | +13.0%p | 1.29e-05 | — | — | — |
| R0-K Agent | 200/200 | 71.0% (142/200) | 64.4%–76.8% | +17.5%p | 7.88e-08 | — | — | — |

답변 생성까지 수행한 칸을 정답률 비교 대상으로 집계했습니다.

테스트 최고 정답률은 **R0-K Agent 71.0% (142/200)**이며, R3(69.0% (138/200))와의 차이는 +2.0%p (McNemar p=0.50)입니다.

#### 1차 부가 비교 — 최종 답변 모델 교체

R3의 검색·후보 결합 및 채점 조건을 유지하고 최종 답변 생성 모델만 qwen4-max로 교체한 동일 300문항 비교입니다.

| 분할 | qwen3.7-plus (R3) | qwen4-max (R3-Q4) | qwen4-max 95% 구간 | R3 대비 | p |
| --- | ---: | ---: | ---: | ---: | ---: |
| 테스트 | 69.0% (138/200) | 67.0% (134/200) | 60.2%–73.1% | -2.0%p | 0.672 |
| 전체 | 69.0% (207/300) | 65.0% (195/300) | 59.4%–70.2% | -4.0%p | 0.175 |

서비스 답변 모델은 이 비교에서 69.0%를 달성한 qwen3.7-plus를 채택했습니다.

### 2차 실험 — 재설계 v2 (19개 조합)

결과 집계: 2026-12-10 17:39:07 KST · 결과 확보 5/19칸. ○는 사용 구성 요소입니다.

공통 조건: 동일한 파싱 문서 976개, 청크 1,000자·겹침 150자, 검색 상위 5개, 답변 qwen3.7-plus(온도 0), 채점 qwen3.8-max JUDGE-v2(값/이유 분리, 온도 0), 300문항.

1차에서 검색 방법, Agent 경로, 채점 기준이 결합된 비교를 확장해 구성 요소별 실험 19칸을 설계했다. 1~6번은 일반 RAG, 7~13번은 AutoRAG Agent 검색, 14~19번은 지식 표·그래프 RAG 결합을 비교하는 설계다. Agent가 포함된 칸의 지식 표·그래프 RAG는 **AutoRAG Agent 결과와 밖에서 결합**했다. 일반 BM25 칸은 BM25 결과와 결합한다.

| 번호·조합 | BM25 | 희소 KURE | 임베딩 | 리랭커 | AutoRAG Agent | 지식 표 | 그래프 RAG | Kiwi | 평가 상태(n/300) | hit@5 다 | hit@5 하나라도 | 값 맞힘 | 이유까지 맞힘 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- | ---: | ---: | ---: | ---: |
| #1 BM25 | ○ | — | — | — | — | — | — | — | 완료 300/300 | 31.4% (80/255) | 59.2% (151/255) | 56.7% (170/300) | 44.7% (71/159) |
| #2 임베딩 | — | — | ○ | — | — | — | — | — | 완료 300/300 | 6.3% (16/255) | 16.9% (43/255) | 36.0% (108/300) | 34.0% (54/159) |
| #4 BM25+임베딩 | ○ | — | ○ | — | — | — | — | — | 완료 300/300 | 22.7% (58/255) | 45.5% (116/255) | 53.3% (160/300) | 47.8% (76/159) |
| #5 BM25+임베딩+리랭커 | ○ | — | ○ | ○ | — | — | — | — | 완료 300/300 | 43.5% (111/255) | 63.5% (162/255) | 61.3% (184/300) | 53.5% (85/159) |
| #6 BM25+Kiwi | ○ | — | — | — | — | — | — | ○ | 완료 300/300 | 24.3% (62/255) | 41.6% (106/255) | 48.0% (144/300) | 51.6% (82/159) |

적중률은 정답 근거가 있는 문항을 분모로 하며, 이유까지 맞힘은 이유 평가 대상 중 값과 이유가 모두 맞은 비율입니다.

![2차 실험 완료 조합의 적중률·값·이유 비교 막대 그래프](docs/experiments/v2-bars.svg)

### 사용량과 실행 기록

사용량 기록 장치(`report.py`)로 호출자별 입력·출력 토큰, 시각·소요 시간, 모델을 집계했다.

**Qwen 비용: 콘솔 기준 약 25달러(2026-12-10 16:26 KST).**

## 자료

직접 만든 가상 자료 1,062건을 검색 실험에 사용했고, 서비스에서는 PJ-018 사업의 인수인계 한 건을 시연했다.

## 벤치마크 향상

일반 BM25를 기준으로 희소 KURE·AutoRAG Agent를 적용하고, 밀집 임베딩과 리랭커 조합, 지식 그래프 외부 결합, Kiwi 형태소 검색까지 비교했다. 같은 테스트 200문항에서 주요 개선 조합의 정답률을 차례로 기록했다. 전체 비교 결과는 1차 실험 표에 담았다.

## 최고 정답률 **71.0%** (142/200)

**R0-K Agent · 일반 BM25 대비 +17.5%p**

| 주요 개선 조합 (시도 순서) | 테스트 정답률 | 막대 (100% = 20칸) |
| --- | ---: | --- |
| G2 · 일반 BM25 기준선 | 53.5% (107/200) | ██████████▊░░░░░░░░░ |
| R0 Agent · BM25 + 희소 KURE + AutoRAG Agent | 63.0% (126/200) | ████████████▋░░░░░░░ |
| R3 RRF + GEN · Agent 밖 지식 그래프 후보 RRF 결합 + 답변 생성 | 69.0% (138/200) | █████████████▊░░░░░░ |
| R0-K Agent · BM25 + 희소 KURE + Kiwi 형태소 검색 Agent | 71.0% (142/200) | ██████████████▎░░░░░ |
