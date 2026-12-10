# 나, 갈게 — AI 인수인계

전임자가 떠나면 흩어진 문서를 다시 찾고, 누락된 내용을 물어볼 사람이 사라집니다. **나, 갈게**는 문서에서 업무 지식을 추출해 승인 가능한 인수인계서로 정리하고, 후임자가 계속 질문하며 지식을 갱신하도록 돕습니다.

- **전임자 A:** 자료를 올리면 알파봇이 초안을 작성하고 빈칸을 자료에서 먼저 찾습니다. 근거가 없는 항목만 A에게 물어봅니다.
- **검토자 C:** 검토 버전을 승인 또는 반려합니다. 승인본을 고정해 공개하고 버전별 검색 색인·워크플로우 패키지를 생성합니다.
- **후임자 B:** 승인본을 읽고 베타봇에게 질문합니다. 근거가 없으면 '모름'으로 답하고, B가 선택하면 C에게 문의합니다. C의 답변 완료 시 새 승인본이 즉시 생성됩니다.

작업본과 승인본의 색인은 분리하며, 새 승인본 색인 생성 중 또는 실패 시 B에게 직전 준비된 승인본의 버전을 밝히고 답합니다.

**시연 영상:** [나, 갈게 — 3분 시연 영상 (MP4)](https://github.com/kodonghui/autorag-hackathon/blob/82d28df5eeafee90ffc99ebfee092e08acdeb769/docs/13-presentation/v1/na-galge-3min-v1.mp4)

## 사용 모델

| 모델 | 쓰임 |
| --- | --- |
| qwen3.7-plus | 자료 값·날짜·출처 추출, 알파봇 초안·보완 질문, 베타봇 답변·문의 초안 생성. AutoRAG Agent 내부 LLM으로도 사용 |
| qwen3.8-max | 검색 실험의 답변 채점 |
| qwen4-max | 2단계 실험에서 R3의 최종 답변 생성 모델만 교체해 비교 |
| qwen3-rerank | 실험의 검색 후보 재순위화 |
| text-embedding-v4 | 실험의 밀집 벡터 임베딩 |
| KURE-Sparse-nano | 희소 검색용 임베딩(BM25와 결합) |

## AutoRAG Agent 적용 위치

서버는 `@autorag/librarian` 2.16.4의 AutoRAG Agent를 LangGraph.js 노드에서 호출합니다. 알파봇의 `search_materials`는 작업본 색인을 대상으로 빈칸의 근거를 찾습니다. 베타봇의 `search_approved`는 질문 시작 시 고정한 **승인본 색인**을 검색합니다. `read_knowledge`·`decide_unknown`에서 버전과 근거를 확인한 뒤 Qwen이 근거 있는 답을 생성합니다. 서비스 기본 검색은 희소 KURE와 BM25 조합입니다.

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

Docker와 Docker Compose, Linux용 MinSync 실행 파일을 준비합니다. 상세 설정과 검증 명령은 [서버 실행 안내](server/README.md)를 참조합니다. `compose.dev.yaml`의 호스트 경로는 환경에 맞게 `MINSYNC_HOST_BINARY`, `MINSYNC_HOST_LIBC`(필요 시), `AUTORAG_HOST_CACHE`, `BOOTCAMP_HOST_DIR`, `BOOTCAMP_HOST_PREP`로 지정할 수 있습니다. 시연 자료는 별도로 준비하여 브라우저에서 업로드합니다.

1. 저장소 루트에서 Qwen API 키를 **서버 환경 변수 `QWEN_API_KEY`** 로만 입력합니다. 실제 값을 파일·화면·로그에 적지 않습니다.
2. 사용량 프록시가 미리 실행된 호스트에서는 기본 `QWEN_BASE_URL`(로컬 서비스 프록시)을 사용합니다. 별도 터미널에서 소켓 릴레이를 실행해 컨테이너와 호스트 프록시를 연결합니다(이미 실행 중이면 생략).

```bash
mkdir -p "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}"
chmod 700 "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}"
python3 server/scripts/proxy-relay.py host "${HANDOFF_PROXY_DIR:-$HOME/.cache/handoff-proxy}/relay.sock"
```

프록시 없이 실행하는 환경은 발급받은 Qwen OpenAI 호환 API 주소를 서버 환경 변수 `QWEN_BASE_URL`에 지정합니다. MinSync·자료·프록시의 실행 환경은 저장소 외부의 준비 항목입니다.

```bash
set +x
read -rsp 'QWEN_API_KEY: ' QWEN_API_KEY; echo
export QWEN_API_KEY
export LANGSMITH_TRACING=false
docker compose -f compose.dev.yaml up --build
```

3. 기본 포트는 8080이며 `HANDOFF_PORT`로 변경할 수 있습니다. 브라우저에서 [실제 서비스](http://127.0.0.1:8080/?mock=0)를 열고 A → C → B 순서로 역할을 전환합니다. 역할 전환은 시연용으로, 실제 서비스의 로그인/인증을 대체하지 않습니다.

## 검색 실험

### 1차 실험 — 검색 구조 비교

동일 개발 100문항·테스트 200문항 중 테스트 분할로 답변 정답률 비교를 완료한 12개 실험 칸입니다. 기준: ALL300 집계(2026-12-10 16:28:55 KST, JUDGE-v1). G2는 일반 BM25이며 차이는 동일 문항의 exact McNemar 양측 검정입니다. G1은 밀집 임베딩, G2-K는 형태소 BM25, R0는 희소 KURE+BM25 Agent, R1은 밀집 임베딩 추가, R2-in은 리랭커 추가, R3는 Agent와 지식 그래프 후보 결합, R4는 BM25 단독 Agent입니다.

기존 답변 4칸을 경량 JUDGE-v2.4로 재채점합니다(검증 완료 4/4칸). 값 맞힘은 전체 테스트 문항, 이유 맞힘은 이유 평가 대상, 이유까지 맞힘은 같은 대상에서 값과 이유가 모두 맞은 비율입니다.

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

별도 검색 전용 칸은 정답률 비교 대상이 아닙니다. R0-X/K Agent는 이 스냅샷에서 미완입니다.

#### 1차 부가 비교 — 최종 답변 모델 교체

R3의 검색·후보 결합 및 채점 조건을 유지하고 최종 답변 생성 모델만 qwen4-max로 교체한 동일 300문항 비교입니다.

| 분할 | qwen3.7-plus (R3) | qwen4-max (R3-Q4) | qwen4-max 95% 구간 | R3 대비 | p |
| --- | ---: | ---: | ---: | ---: | ---: |
| 테스트 | 69.0% (138/200) | 67.0% (134/200) | 60.2%–73.1% | -2.0%p | 0.672 |
| 전체 | 69.0% (207/300) | 65.0% (195/300) | 59.4%–70.2% | -4.0%p | 0.175 |

### 2차 실험 — 재설계 v2 (19개 조합)

결과 집계: 2026-12-10 17:20:10 KST · 완료 5/19칸. ○는 사용 구성 요소, —는 미사용 또는 미집계 수치입니다.

공통 조건: 동일한 파싱 문서 976개, 청크 1,000자·겹침 150자, 검색 상위 5개, 답변 qwen3.7-plus(온도 0), 채점 qwen3.8-max JUDGE-v2(값/이유 분리, 온도 0), 300문항.

1~6번은 일반 RAG, 7~13번은 AutoRAG Agent 검색 비교입니다. 14~19번은 지식 표·그래프 RAG 결합 비교이며, Agent가 포함된 칸의 지식 표·그래프 RAG는 **AutoRAG Agent 결과와 밖에서 결합**합니다. 일반 BM25 칸은 BM25 결과와 결합합니다.

| 번호·조합 | BM25 | 희소 KURE | 임베딩 | 리랭커 | AutoRAG Agent | 지식 표 | 그래프 RAG | Kiwi | 평가 상태(n/300) | hit@5 다 | hit@5 하나라도 | 값 맞힘 | 이유까지 맞힘 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- | ---: | ---: | ---: | ---: |
| #1 BM25 | ○ | — | — | — | — | — | — | — | 완료 300/300 | 31.4% (80/255) | 59.2% (151/255) | 56.7% (170/300) | 44.7% (71/159) |
| #2 임베딩 | — | — | ○ | — | — | — | — | — | 완료 300/300 | 6.3% (16/255) | 16.9% (43/255) | 36.0% (108/300) | 34.0% (54/159) |
| #3 KURE | — | ○ | — | — | — | — | — | — | 미완 —/300 | — | — | — | — |
| #4 BM25+임베딩 | ○ | — | ○ | — | — | — | — | — | 완료 300/300 | 22.7% (58/255) | 45.5% (116/255) | 53.3% (160/300) | 47.8% (76/159) |
| #5 BM25+임베딩+리랭커 | ○ | — | ○ | ○ | — | — | — | — | 완료 300/300 | 43.5% (111/255) | 63.5% (162/255) | 61.3% (184/300) | 53.5% (85/159) |
| #6 BM25+Kiwi | ○ | — | — | — | — | — | — | ○ | 완료 300/300 | 24.3% (62/255) | 41.6% (106/255) | 48.0% (144/300) | 51.6% (82/159) |
| #7 Agent+BM25 | ○ | — | — | — | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #8 Agent+KURE | — | ○ | — | — | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #9 Agent+임베딩 | — | — | ○ | — | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #10 Agent+BM25+KURE(기본) | ○ | ○ | — | — | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #11 Agent+BM25+임베딩 | ○ | — | ○ | — | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #12 Agent+BM25+임베딩+리랭커 | ○ | — | ○ | ○ | ○ | — | — | — | 미완 —/300 | — | — | — | — |
| #13 Agent+BM25+Kiwi | ○ | — | — | — | ○ | — | — | ○ | 미완 —/300 | — | — | — | — |
| #14 BM25+지식 표 | ○ | — | — | — | — | ○ | — | — | 미완 —/300 | — | — | — | — |
| #15 BM25+그래프 RAG | ○ | — | — | — | — | — | ○ | — | 미완 —/300 | — | — | — | — |
| #16 Agent+BM25+지식 표 | ○ | — | — | — | ○ | ○ | — | — | 미완 —/300 | — | — | — | — |
| #17 Agent+BM25+그래프 RAG | ○ | — | — | — | ○ | — | ○ | — | 미완 —/300 | — | — | — | — |
| #18 Agent 기본+지식 표 | ○ | ○ | — | — | ○ | ○ | — | — | 미완 —/300 | — | — | — | — |
| #19 Agent 기본+그래프 RAG | ○ | ○ | — | — | ○ | — | ○ | — | 미완 —/300 | — | — | — | — |

적중률은 정답 근거가 있는 문항을 분모로 하며, 이유까지 맞힘은 이유 평가 대상 중 값과 이유가 모두 맞은 비율입니다. 미완 칸은 정확도를 집계하지 않습니다.

![2차 실험 19개 조합의 적중률·값·이유 비교 막대 그래프](docs/experiments/v2-bars.svg)

### 사용량과 실행 기록

LangSmith 대신 사용량 기록 장치(`report.py`)에서 호출자별 입력·출력 토큰, 호출 시각·소요 시간, 모델을 집계합니다.

**Qwen 실제 사용액: 콘솔 기준 약 25달러(2026-12-10 16:26 KST).**

`report.py`의 2026-12-10 16:20:12 KST 집계(당일 전체 기록, 실험·전처리·서비스 합산):

| 호출 수 | 입력 토큰 | 출력 토큰 | 토큰 미확인 호출 | 정가표 기준 추정 비용(USD) |
| ---: | ---: | ---: | ---: | ---: |
| 24,582 | 117,784,748 | 2,953,908 | 204 | $29.74 |

report.py 비용은 정가표 기반 추정 29.74달러(16:20:12)입니다. [모델 정가표](https://www.alibabacloud.com/help/en/model-studio/model-pricing)·캐시 할인 가정에 따른 추정치이며 일부 호출은 미포함될 수 있습니다.

## 통합 검증

실제 Docker 서비스와 Chromium에서 PJ-018 지원 자료 19건 처리 및 미지원 PNG 1건 거절, A 작성·C 승인·B v1 질문, 미확인 답 문의 및 C 답변에 따른 v2 생성, v2 동일 질문과 ZIP/MD 다운로드를 확인했습니다. 실패·재시도 후에도 검증을 이어 갔으며 모의 응답과 실제 Qwen/Agent 호출을 구분했습니다. 자세한 결과: [백엔드 실제 검증](docs/12-qa/backend-live-report.md), [브라우저 실제 검증](web/QA-real.md).

## 자료 및 알려진 한계

- 직접 만든 가상 자료 1,062건을 검색 실험에 사용하고, 서비스 시연에서는 PJ-018 사업 자료로 인수인계 한 건을 처리합니다.
- 지원 형식의 텍스트 중심 처리와 정규식 마스킹은 제공하나 OCR 및 이름·주소의 완전한 가리기는 검증 범위 밖입니다.
- 검토에서 남은 계약·문서 정합성: API-19의 404, 미지원 형식 415 표기, API-16/22/23의 409 분기 정리(M1·M2·M13); 감사 동작·문의 그래프 enum, 화면 이동과 정책 참조, `searchableVersion` 계산 설명(M3·M4·M5·L1·L3); 고정 질문 중복 방지 및 v1 알림 규칙 문서 보완(M6·M7); 모의 예시·검색 시간 표기와 작업 일정 정리(L2·L4·L5).
- 통합 확인 범위: B 대화는 역할 전환 시 탭 메모리에 유지하지만 새로고침 뒤에는 복원되지 않습니다(M8); 검색은 출처·승인 행·값 유효성을 검사하며 별도 수치 기준은 미확정입니다(M9). 시연 자료 세트와 실제 Agent 호출 수는 통합 검증에서 확인했으며, prefetch 검색일 때 명시적 도구 호출 수는 0일 수 있습니다(M10·M11). 45초 전체 검색 제한 안에서는 느린 요청의 재시도 여유가 좁습니다(M12). 동일 검토 ID 재전송은 명세와 모의 계약에 반영했습니다(M14).
- 생성 ZIP과 Linux 설치 경로는 테스트로 확인했고 Windows `install.ps1` 실제 실행은 미확인입니다. 프론트 모의 검증과 실제 서버·AI 실행 검증을 구분합니다.
