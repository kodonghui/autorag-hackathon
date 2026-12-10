# Arm C — 지금까지 가장 좋은 검색 + 리랭커(qwen3-rerank)

## 확인된 사실(12/10 14:00 설계자 스모크 테스트)
- `/models` 목록에는 rerank 모델이 없다. 그러나 `POST https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-api/v1/reranks` 에 `{"model":"qwen3-rerank","query":...,"documents":[...]}` 를 보내면 HTTP 200, `results[{index, relevance_score}]`, `usage.total_tokens` 59 (문서 2개)가 왔다. `gte-rerank-v2` 는 `model_not_found`. `compatible-mode/v1/rerank` 경로는 404.
- 대안 LLM 리랭크: `qwen3.8-flash` 는 기본으로 추론 토큰을 쓴다(짧은 순위 질문에 reasoning 106 토큰, 3.24초). 쓸 때는 `"enable_thinking": false` 를 넣는다. `qwen4-max` 는 max_tokens 50 에서 추론만 하고 본문이 비었다.

## 방법
1. 입력 후보: A와 B 중 hit_all 이 높은 쪽의 `dev.cands50.jsonl` (B가 아직이면 A로 먼저 돌리고, B 결과가 나오면 다시). 질문마다 상위 30 **청크**.
2. 리랭크: `qwen3-rerank` 에 질문 + 청크 30개(각 청크 앞 2,000자, 앞에 `[문서 경로]` 를 붙임). 캐시 키 = sha256("qwen3-rerank" + "\n" + "rr-v1" + "\n" + 질문 + 청크 해시 목록).
3. 문서 점수 = 그 문서 청크의 최고 relevance_score. 상위 5 문서.
4. 변형 C2(선택): 리랭크 점수와 원래 순위를 RRF(k=60)로 섞은 것.
5. 폴백: qwen3-rerank 가 실행 중 실패(쿼터 등)하면 `qwen3.8-flash` + `enable_thinking:false` + 고정 지시문 "다음 후보 중 질문의 근거가 되는 순서대로 번호를 JSON 배열로만" 으로 같은 30개를 정렬하고 C-llm 으로 따로 표시한다.
6. 출력: `/home/orca/work/qwen-exp/results/C/dev.top5.jsonl`, `dev.cands50.jsonl`(리랭크 순서).

## 예상(추정)
- 토큰: 100문항 × 30청크 × 약 1,000토큰 ≈ 300만 토큰 이하. 실제 usage 로 적는다.
- 시간: 문항당 1회 호출, 병렬 4로 5분 안팎.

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
