# G1 — 일반 RAG, 임베딩 검색만

## 결과

후속 확인: [임베딩 검색 설정 검증](SANITY.md)에서 입력 잘림·모델·차원·정규화·문서 매핑 오류가 없는지 검사했고, 질문 타입 지정 진단에서도 기존 검색 점수가 유지됐습니다.

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| G1 (S30) | 파싱 결과만 공유 | 30 | 0/26 | 5/26 | 13/30 (2) | 2.887s | text-embedding-v4 724,223; qwen3.7-plus 81,571; qwen3.8-max 8,156 | 가격 미확인 | 1.24분 |
| G1 (F100) | 파싱 결과만 공유 | 100 | 4/85 | 16/85 | 46/100 (11) | 2.643s | text-embedding-v4 725,777; qwen3.7-plus 268,552; qwen3.8-max 28,032 | 가격 미확인 | 2.51분(누적) |

- 검색 지표: [S30 검색 요약](s30.summary.json), [F100 검색 요약](f100.summary.json). 근거 파일 recall은 S30 5/49, F100 16/169입니다([검증 결과](validation.json)). F100의 relation(20문항)과 summary(10문항)에서 hit_all은 각각 0/20, 0/10입니다.
- 답 채점: [S30 채점 요약](s30.judge.summary.json), [F100 채점 요약](f100.judge.summary.json). wrong은 각각 15/30, 43/100입니다. unanswerable은 검색 분모에는 포함하지 않고 답 채점에는 포함했습니다.
- 지연은 코사인 검색, 질문 임베딩 배치 대기, 답 생성까지의 실측 시간 합계이며 채점 시간과 문서 색인 시간은 제외했습니다. 질문 임베딩은 10개씩 배치로 처리했으므로 배치에서 벡터를 얻는 데 걸린 시간을 해당 질문의 지연에 포함했습니다. F100은 S30에서 생성·채점한 30문항을 캐시에서 재사용했습니다. F100의 새로 생성한 70문항 지연 중앙값은 2.926초입니다. 검색만 한 단계의 지연 중앙값은 S30 945.559ms, F100 860.261ms입니다([S30 검색 단계](s30.retrieval.summary.json), [F100 검색 단계](f100.retrieval.summary.json), [검증 결과](validation.json)).
- 토큰과 걸린 시간은 색인·생성·채점까지 해당 표본을 마치는 데 실제 소비한 누적값입니다. S30은 14:20:02.585–14:21:16.829 KST(74.244초), F100 추가 실행은 14:21:17.074–14:22:33.362 KST(76.288초), 처음부터 F100까지 150.777초입니다([S30 시간·사용량](s30.timing.json), [F100 시간·사용량](f100.timing.json)).

## 문서와 검색 설정

- `/home/orca/data/bootcamp-dummynator-scale/documents`의 원본 파일 1,062개 가운데 AutoRAG 스테이징에 986개가 있으며, 이 중 빈 텍스트 10개를 제외한 976개에서 1,428개 청크를 만들었습니다. 스테이징에 없는 원본 파일은 76개(.png 25개, .jpg 25개, .html 26개)입니다([검증 결과](validation.json), [색인 정보](index.json)). 원본 문서와 기존 색인은 변경하지 않았습니다.
- G1과 G2는 청크 1,000자, 겹침 200자, 마지막 청크에서 문서 끝에 도달하면 종료하는 규칙으로 동일한 청크 파일을 만들었습니다. 청크 SHA-256은 두 arm 모두 `cc1d5219e3a34d022792df47363b154ccf3bd2e10e00eada47b69983f430853a`입니다. text-embedding-v4, 1,024차원, 한 호출에 최대 10개 텍스트, 동시 호출 4개로 벡터를 만들었습니다. 청크 1,428개 중 서로 다른 본문은 1,408개로 같은 본문 20개는 벡터를 재사용했습니다. 문서 임베딩 141회와 질문 임베딩 13회를 호출했습니다.
- 벡터는 float32 배열로 저장하고 코사인 상위 5청크를 선택했습니다. 점수가 같으면 청크 ID 오름차순으로 선택했습니다. 생성에는 청크 5개를 순위대로 넘겼으며 검색 지표는 문서 중복을 제거했습니다. S30은 30문항 모두 문서 5개, F100은 문서 3개 1문항·4개 5문항·5개 94문항입니다. 추가 문서로 채우지 않았습니다([검증 결과](validation.json)).
- 생성기는 qwen3.7-plus, 채점기는 qwen3.8-max이며 두 모델 모두 thinking=false, temperature=0으로 고정 지시문 GEN-v1/JUDGE-v1을 사용했습니다.

## Qwen 호출과 캐시

F100까지 누적 사용량([usage.json](usage.json), F100 n=100):

| 모델 | 실제 호출 | 캐시 적중 | prompt tokens | completion tokens | total tokens |
|---|---:|---:|---:|---:|---:|
| text-embedding-v4 | 154 | 30 | 725,777 | 0 | 725,777 |
| qwen3.7-plus | 100 | 30 | 265,232 | 3,320 | 268,552 |
| qwen3.8-max | 100 | 30 | 23,992 | 4,040 | 28,032 |
| 합계 | 354 | 90 | 1,015,001 | 7,360 | 1,022,361 |

S30까지 204회, 813,950토큰, 캐시 적중 0회였고, F100 추가 실행은 150회, 208,411토큰, 캐시 적중 90회였습니다([S30 시간·사용량](s30.timing.json), [F100 시간·사용량](f100.timing.json)). 임베딩 캐시 적중은 배치가 아닌 텍스트 단위입니다. 문서 벡터 파일 재사용 및 색인 내부에서 동일 본문 공유는 캐시 적중 수에 중복 합산하지 않았습니다. 실제 호출 354회 모두 성공했고 호출 응답과 usage를 캐시에 저장했으며, arm의 3,000,000토큰 제한을 넘지 않았습니다([검증 결과](validation.json)).

LangSmith 프로젝트 `autorag-hackathon`에 `G1` 태그로 호출 354회 추적을 모두 전송했습니다(실패 0, 건너뜀 0). 원문·답·임베딩 벡터는 전송하지 않고 본문 전체를 `[MASKED]`로 처리했습니다. 14:24:51 KST에 run 1건을 다시 읽어 프로젝트, 태그, 입력·출력 마스킹을 확인했습니다([추적 검증](trace.validation.json)).

## 산출물·실행 명령

작업 디렉터리: `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp`, 브랜치 `kodonghui/retrieval-exp`. 원시 결과는 `/home/orca/work/qwen-exp/results/G1/`에 있습니다.

- `chunks.jsonl`, `vectors.f32`, `index.json`: 청크와 벡터 색인(벡터 파일 5,849,088바이트).
- `s30.jsonl`, `f100.jsonl`: 검색 결과·모델 답·실제 질문별 지연·usage. `s30.judged.jsonl`, `f100.judged.jsonl`: 채점된 결과.
- `s30.retrieval.jsonl`, `f100.retrieval.jsonl`: 같은 검색 결과에서 검색 단계 지연만 따로 추출한 파일.
- `qwen.calls.jsonl`, `usage.json`, `*.timing.json`, `runner.log`, `runner.exit`: 호출별 사용량·시간·실행 상태. 응답 캐시는 `/home/orca/work/qwen-exp/cache/emb/`(텍스트별·배치별), `/home/orca/work/qwen-exp/cache/G1/`(생성·채점)입니다.

```sh
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export QWEN_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
export LANGSMITH_PROJECT=autorag-hackathon PYTHONDONTWRITEBYTECODE=1
O=/home/orca/work/qwen-exp/results/G1
python3 experiments/lib/g1_dense.py --sample experiments/lib/sample30.txt --out "$O/s30.jsonl"
python3 experiments/lib/judge.py "$O/s30.jsonl"
python3 experiments/lib/summarize.py "$O/s30.jsonl" > "$O/s30.summary.json"
python3 experiments/lib/g1_dense.py --out "$O/f100.jsonl"
python3 experiments/lib/judge.py "$O/f100.jsonl"
python3 experiments/lib/summarize.py "$O/f100.jsonl" > "$O/f100.summary.json"
python3 experiments/lib/validate_g_arms.py --arm G1
python3 experiments/lib/summarize.py "$O/s30.retrieval.jsonl" > "$O/s30.retrieval.summary.json"
python3 experiments/lib/summarize.py "$O/f100.retrieval.jsonl" > "$O/f100.retrieval.summary.json"
```

G2와 동시에 실행했으며, S30 검색·생성·채점 오류가 없는 것을 확인한 뒤 F100을 실행했습니다. 검증 스크립트는 원본 스테이징 재구성, 양 arm의 청크 동일성, 전체 벡터와 캐시 일치, S30·F100 130문항의 코사인 순위·문서 매핑·hit 계산·생성 및 채점의 캐시 일치, S30과 F100의 공통 30문항 재사용 및 호출별 사용량 합계를 검사했습니다. 실행과 검증 종료 코드 모두 0입니다.

## 명세 차이와 제한

- 스테이징 파일은 명세가 지칭한 `ws` 바로 아래가 아니라 `ws/.autorag/.minsync-autorag-staging.json`에 있어 실제 경로를 사용했습니다. 파싱 결과만 공유한다는 조건대로 빈 문서는 청크를 만들지 않았습니다.
- 추적은 PII 부분 마스킹보다 엄격한 전체 본문 마스킹을 적용했습니다. 추적 메타데이터는 prompt_version과 cache_id를 사용했으며 question_id는 별도로 보내지 않았습니다.
- 동일 본문 중복 임베딩을 피하기 위해 텍스트 단위 캐시와 실제 배치 응답 캐시를 분리했습니다. F100에는 S30의 문서 벡터와 공통 질문 응답 캐시를 재사용했습니다. 정확도 표본은 혼합하지 않았으나 F100 지연은 캐시 재사용의 영향을 받으므로 캐시 없는 70문항의 별도 지연도 제시했습니다.
- 검색·생성·채점 설정에 다른 명세 차이는 없습니다. 공식 가격을 확인하지 않았으므로 비용은 기록하지 않았습니다. 남은 실험 작업은 없습니다.
