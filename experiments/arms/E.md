# Arm E — 가장 좋은 조합 (+ 가능하면 AutoRAG Agent 경로 측정)

A~D 결과가 모두 나온 뒤 시작한다(14:45 첫 결과 이후).

## 방법
1. 조합 후보(캐시를 다시 쓰므로 새 Qwen 호출은 거의 없다):
   - E1 = 희소 + 밀집(B 최고 변형) + 그래프(D 최고 변형) 3-way RRF(k=60)
   - E2 = E1 후보 상위 30 청크 → qwen3-rerank (C 방식)
   - E3 = E2 결과에 그래프 후보를 RRF로 다시 섞기(리랭커가 그래프 문서를 밀어낸 경우 대비)
2. 각 변형을 같은 summarize.py 로 점수 내고, hit_all 최고를 E로 고른다. 동점이면 Qwen 토큰이 적은 쪽.
3. **과적합 주의:** 변형 선택을 dev 85문항으로 했으므로, 고른 설정 하나만 `/home/orca/data/bootcamp-dummynator-scale/golden-test.jsonl` 에도 한 번 돌려 숫자를 따로 적는다(A도 같은 test 파일로). 발표에 쓰는 숫자는 test 쪽을 우선한다.
4. 출력: `/home/orca/work/qwen-exp/results/E/`.

## AutoRAG Agent 경로(@autorag/librarian 2.16.4) — 가능하면
- 게이트 스크립트: `/home/orca/work/qwen-prep/agent-gate/gate.mjs` (환경 변수 `GATE_WORKSPACE, BOOTCAMP_DIR, MINSYNC_BINARY, LIBRARIAN_MODULE, GATE_QUESTION, QWEN_API_KEY`). 지난 실행 `/home/orca/work/qwen-prep/agent-gate/host-043406/gate-result.json`: 질문 1개에 27,120ms, qwen3.7-plus 호출 여러 번.
- 그래서 전체 100문항이 아니라 **dev 20문항(유형별 비례 표본, 고정 시드 0)** 만, A 설정과 E 설정 두 가지로 돌려 Agent가 실제로 인용한 문서로 hit 를 잰다. 질문당 약 30초 × 40회 ≈ 20분(추정). E 설정을 Agent에 넣는 방법(리랭커·그래프를 Agent 도구로 붙일 수 있는지)이 안 되면, 안 된다고 적고 A 설정 Agent 측정만 한다.
- Agent 경로 측정 결과는 retrieval-only 표와 섞지 말고 별도 표로 적는다(n=20 명시).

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
