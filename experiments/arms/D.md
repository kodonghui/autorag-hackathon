# Arm D — GraphRAG 방식: 지식 표를 개체·관계 그래프로 써서 질문 확장 + 문서 검색과 결합

## 입력
- 지식 표: `/home/orca/work/qwen-prep/kt-bootcamp/rows.jsonl` (2,845행, 이미 만들어 둠, qwen3.7-plus, prompt_version kt-v1). 필드: `project, item, value, date, previous_value, reason, status, source` (`source` 는 `PJ-xxx/파일명`, 평가용으로 앞에 `documents/` 를 붙인다). 다시 추출하지 않는다.
- 문서 후보: A(또는 B)의 `dev.cands50.jsonl`.

## 그래프
- 노드: 프로젝트(PJ-xxx), 항목(item 값: 사양, 장비 수량, 납품일 …), 값(value), 원본 파일(source).
- 간선: 프로젝트—행, 행—파일, 행—항목, 같은 값을 가진 행끼리(예: 같은 사양·같은 고객명).
- 메모리 안 dict 로 충분하다(networkx 필요 없음).

## 질문 확장(개체 → 프로젝트 → 관련 행)
1. 개체 찾기: 질문에서 `PJ-\d{3}` 정규식, 그리고 지식 표 `value` 문자열(2자 이상)과 정확히 겹치는 것(고객명·장비명·번호). LLM 없이 먼저 한다(D-rule).
2. 프로젝트: 개체가 속한 행의 project 집합(최대 3개).
3. 관련 행: 그 프로젝트의 모든 행 중 질문 어휘와 item 이 겹치는 행을 먼저, 없으면 전체. → 행의 source 파일 목록 = 그래프 후보 문서(순위 = 항목 겹침 → 날짜 최신 순).
4. 결합: 그래프 후보 순위와 문서 검색 후보 순위를 RRF(k=60)로 합쳐 상위 5. 변형: (그래프 1.0, 문서 1.0), (그래프 0.5, 문서 1.0).
5. 변형 D-llm(선택, 시간이 남을 때만): `qwen3.8-flash`(`enable_thinking:false`)로 질문에서 `{project_ids, items, entities}` JSON을 뽑아 1번을 대신한다. 캐시 키 prompt_version `kg-q-v1`.
6. 출력: `/home/orca/work/qwen-exp/results/D/dev.top5.<variant>.jsonl`, `graph_stats.json`(노드·간선 수, 질문당 개체를 찾은 비율).

## 확인할 것
- relation(20), summary(10) 유형의 변화를 따로 본다. 이 arm의 목적이 여러 문서를 함께 찾는 것이기 때문이다.
- 지식 표에 없는 파일 형식(png 등)은 그래프로도 못 찾는다고 적는다.

## 예상
D-rule: Qwen 호출 0, 5분 안팎. D-llm: 100호출, 약 5만 토큰 이하(추정).

## 공통 조건 (모든 arm 같음)

- 질문: `/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl` 100문항(근거 있음 85, unanswerable 15). 다른 질문 파일은 쓰지 않는다.
- 문서: `/home/orca/data/bootcamp-dummynator-scale/documents` (1,062 파일). 읽기만 한다.
- 지표: 질문마다 최종 문서 목록 **상위 5개(문서 단위, 중복 제거)**를 정답 근거 파일(`evidence[].file`)과 비교한다. 점수는 `python3 /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/lib/summarize.py <out.jsonl>` 하나로 낸다. 출력 줄 형식은 `eval_retrieve.ts`와 같다: `{"id","type","gold","docs","hit","need","ms","err"}` (`docs` 최대 5개, `documents/PJ-xxx/파일명` 형식).
  - hit_all = 근거 파일을 모두 찾은 질문 수 / 85, hit_any = 하나라도 찾은 질문 수 / 85, relation = relation 유형 hit_all / 20, summary = summary 유형 hit_all / 10, evidence_recall = 찾은 근거 파일 수 / 전체 근거 파일 수.
  - 기준선(arm A 원본, `/home/orca/work/qwen-prep/eval/dev.out.jsonl`을 summarize.py로 다시 계산해 확인, 12/10 14:00 KST): hit_all 34/85, hit_any 57/85, relation 2/20, summary 0/10, evidence_recall 0.414, 지연 중앙값 1,715.5ms.
- 엔드포인트: `QWEN_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` (OpenAI 호환). 키는 `set -a; . ~/.config/qwen-hackathon.env; set +a` 로 환경 변수 `QWEN_API_KEY`에만 넣는다. 키 값을 파일·로그·커밋·보고에 쓰지 않는다.
- 모델: Qwen 계열만(qwen4-max, qwen3.8-max, qwen3.8-flash, qwen3.7-plus, text-embedding-v4, qwen3.7-text-embedding, qwen3-rerank). glm·kimi·deepseek 금지.
- 캐시: Qwen 호출은 모두 `/home/orca/work/qwen-exp/cache/<arm>/<sha256(model + "\n" + prompt_version + "\n" + input)>.json` 에 응답과 usage를 저장하고, 있으면 다시 부르지 않는다. 프롬프트는 고정 앞부분(지시문) + 바뀌는 뒷부분(질문·후보) 순서로 둔다.
- 사용량: arm마다 `/home/orca/work/qwen-exp/results/<arm>/usage.json` 에 `{model: {calls, cached_hits, prompt_tokens, completion_tokens, total_tokens}}` 를 남긴다. 달러 환산은 공식 가격표를 확인한 경우에만 적고, 출처 링크를 붙인다. 확인 못 하면 토큰 수만 적는다. 전체 크레딧 US$100은 서비스와 공유한다.
- 작업 위치: 코드는 `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/` (브랜치 `kodonghui/retrieval-exp`), 큰 산출물은 `/home/orca/work/qwen-exp/`. main에 커밋하지 않는다. 커밋 이메일 `208608866+kodonghui@users.noreply.github.com`, Co-Authored-By 줄 없음. 서비스 문서·코드는 건드리지 않는다.
- Node 실행 환경(기존 스크립트와 같음):
  ```sh
  W=/home/orca/work/qwen-prep
  export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"
  export HOME="$W/home"
  export AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"
  ```
- 결과 표(보고에 그대로 붙인다):

  | arm | 설정 | n | hit_all | hit_any | relation | summary | evidence_recall | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | A | … | 85 | x/85 | x/85 | x/20 | x/10 | 0.xxx | ms | … | US$ 또는 "가격 미확인" | 분 |

  표 아래에 출처(결과 파일 경로, 실행 명령, 시각 KST)를 적는다. 숫자는 결과 파일에서만 옮긴다.
- 끝나면 `/home/orca/work/qwen-exp/results/<arm>/REPORT.md` 에 표·명령·실패·남은 일을 쓴다.
