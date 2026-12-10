> **대체됨(12/10 14:09 동희님 결정):** 비교 축이 G1·G2·R0~R5로 바뀌었다. 이 arm A 결과(`/home/orca/work/qwen-exp/results/A/`)는 `DESIGN.md` 4절대로 R0의 retrieval-only 기준과 공유 후보 풀로 쓴다.

# Arm A — 기준선: 희소 검색(KURE-Sparse-nano + BM25), maxChunkSize 4096

목적: 기준선 숫자를 같은 하네스로 다시 재고, 다른 arm이 쓸 **상위 50개 후보 파일**을 만든다. Qwen 호출 없음(비용 0).

## 입력
- 색인: `/home/orca/work/qwen-prep/index/bootcamp1062` (config.json: sparse `native:nlpai-lab/KURE-Sparse-nano`, embedder none, maxChunkSize 4096). 색인을 다시 만들지 않는다.
- 스크립트: `/home/orca/work/qwen-prep/scripts/eval_retrieve.ts` (수정하지 말고, 필요한 변형은 experiments/lib 에 복사본으로).

## 명령
```sh
# (공통 Node 환경 변수 먼저)
O=/home/orca/work/qwen-exp/results/A; mkdir -p $O
cd /home/orca/work/qwen-prep/scripts
node eval_retrieve.ts /home/orca/work/qwen-prep/index/bootcamp1062 /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl $O/dev.top5.jsonl 5
python3 /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/lib/summarize.py $O/dev.top5.jsonl > $O/summary.json
```
후보 파일: `experiments/lib/eval_retrieve_cands.ts` 를 eval_retrieve.ts 복사본으로 만들어, `lite.retrieve(q, {topK: 50})` 결과를 **청크 단위로** `{id, type, gold, cands:[{doc, chunk_text, score, rank}]}` 로 `$O/dev.cands50.jsonl` 에 쓴다 (`r.source` → toDoc, 청크 텍스트는 결과 객체의 본문 필드; 필드 이름은 `console.log(Object.keys(res.results[0]))` 로 확인). B·C·D가 이 파일을 쓴다.

## 확인할 것
- summary.json 이 기준선(34/57/2/0)과 같은지. 다르면 원인(색인 변경, 비결정성)을 REPORT에 적는다.
- top-50 후보에서의 상한(근거 파일이 후보 50 안에 있는 비율 = recall@50)도 summarize 해서 적는다: cands 문서를 순서대로 중복 제거한 상위 50 문서로 `docs`를 채운 별도 jsonl을 만들어 summarize.py 에 넣는다. 이 숫자가 C(리랭커)의 천장이다.

## 예상
시간 약 5분(지난 실행 지연 중앙값 1,715.5ms × 100문항 × 2회). 비용 0.

## 공통 조건 (모든 arm 같음)

- 질문(이 arm A만 옛 공통 조건): `/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl` 100문항(근거 있음 85, unanswerable 15). 다른 질문 파일은 쓰지 않는다.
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
