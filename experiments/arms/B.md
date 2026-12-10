# Arm B — 하이브리드: A + 밀집 임베딩(dense), RRF 결합

## 확인된 사실(12/10 14:00 설계자 스모크 테스트)
- `GET $QWEN_BASE_URL/models` 에 `text-embedding-v4`, `qwen3.7-text-embedding`, `text-embedding-v3` 가 있다.
- `POST $QWEN_BASE_URL/embeddings` 두 모델 모두 HTTP 200, 차원 1024. 같은 2문장 입력에 usage가 text-embedding-v4 17토큰, qwen3.7-text-embedding 45토큰으로 달랐다(토큰 계산 방식 차이로 보임, 추정).

## 방법
1. 청크: A의 색인이 만든 파싱 결과(.md, 색인 `ws` 아래 `.minsync-autorag-staging.json` 의 `outputPath`)를 읽어 4096자 단위(겹침 0)로 자른다. 문서 이름은 staging 키(`documents/...`)를 쓴다. 파싱 결과가 없는 파일(png 4개 등)은 빠진 채로 둔다고 적는다.
2. 임베딩: 청크 전체를 `text-embedding-v4` 로 임베딩(배치 10개씩, dimensions 1024). 질문 100개도 같은 모델로. 캐시 키 = sha256(model + "\n" + "emb-v1" + "\n" + 청크 텍스트). 벡터는 `/home/orca/work/qwen-exp/cache/B/vectors.npy` + `chunks.jsonl`.
   - 시간이 남으면 `qwen3.7-text-embedding` 으로 B2 를 따로 돌린다(같은 방법). 먼저 질문 20개 + 청크 전체로 비교하지 말고, 두 모델 모두 전체로 돌릴 시간이 없으면 v4 하나만 한다.
3. 밀집 검색: 질문 벡터와 청크 코사인 유사도 상위 50 청크 → 문서 단위로 합친다(문서 점수 = 그 문서 청크의 최고 점수).
4. 결합: A의 `dev.cands50.jsonl` 문서 순위와 밀집 문서 순위를 RRF(k=60)로 합쳐 상위 5 문서. 가중치 변형 2개도 기록: (희소 1.0, 밀집 1.0) 기본, (희소 1.0, 밀집 0.5).
5. 출력: `/home/orca/work/qwen-exp/results/B/dev.top5.<variant>.jsonl`, 후보 50 `dev.cands50.jsonl`(C가 쓸 수 있게 같은 형식).

## 명령 예
```sh
set -a; . ~/.config/qwen-hackathon.env; set +a
python3 experiments/lib/b_embed.py --model text-embedding-v4 --out /home/orca/work/qwen-exp/results/B
python3 experiments/lib/summarize.py /home/orca/work/qwen-exp/results/B/dev.top5.rrf11.jsonl
```
(`b_embed.py` 는 이 arm이 만든다. 표준 라이브러리 + numpy만 쓴다.)

## 예상(추정)
- 토큰: 지식 표 추출 실행이 986 파일에 prompt 853,213 토큰을 썼다(`kt-bootcamp/stats.json`, 지시문 포함). 그래서 본문 전체 임베딩은 대략 100만 토큰 안팎으로 추정한다. 실제 값은 usage 합계로 적는다.
- 시간: 배치 10개 × 약 300회 호출, 병렬 4로 10~15분(추정).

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
