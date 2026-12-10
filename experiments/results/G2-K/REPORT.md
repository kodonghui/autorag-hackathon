# G2-K — 일반 RAG, BM25 + Kiwi 형태소 분석

## 결과

| arm | AutoRAG 경유 범위 | n | hit_all | hit_any | 답 정확도(correct/partial) | 지연 중앙값 | Qwen 토큰(모델별) | 비용 | 걸린 시간 |
|---|---|---|---|---|---|---|---|---|---|
| G2.retrieval (F100, 대조) | 파싱 결과만 공유 | 100 | 30/85 | 50/85 | — | 2.811ms | 0 | US$0 | 별도 미측정 |
| G2-K.retrieval (F100) | 파싱 결과만 공유 | 100 | 18/85 | 39/85 | — | 3.250ms | 0 | US$0 | 0.22분 |
| G2 (F100, 대조) | 파싱 결과만 공유 | 100 | 30/85 | 50/85 | 66/100 (25) | 2.323s | qwen3.7-plus 259,696; qwen3.8-max 32,344 | 가격 미확인 | 2.14분(누적) |
| G2-K (F100) | 파싱 결과만 공유 | 100 | 18/85 | 39/85 | 58/100 (11) | 2.421s | qwen3.7-plus 209,452; qwen3.8-max 30,509 | 가격 미확인 | 2.21분 |

- 검색 출처: [G2 검색 단계](../G2/f100.retrieval.summary.json), [G2-K 검색 단계](f100.retrieval.summary.json), [G2-K 검색+생성 요약](f100.summary.json). 답 출처: [G2 채점 요약](../G2/f100.judge.summary.json), [G2-K 채점 요약](f100.judge.summary.json). G2-K의 근거 파일 recall은 43/169(0.254), 틀린 답은 31/100입니다. G2의 근거 recall은 62/169, 틀린 답은 9/100입니다.
- 검색만 측정한 G2-K는 색인 포함 13.251초, 색인 12.906초, 질문 100개 검색 0.345초입니다. 전체 실행은 14:34:07.113–14:36:19.755 KST, 132.642초입니다([시간 기록](f100.timing.json)). G2 검색 단계는 기존 G2 실행에서 측정한 값을 가져왔으므로 별도 검색-only 전체 경과 시간은 측정하지 않았습니다.
- G2-K의 전체 지연은 실제 검색 단계에서 측정한 시간과 동일 근거로 답 생성한 시간을 질문별 합산한 값입니다. 채점·색인은 제외했습니다. G2 F100은 S30 30문항 생성 응답을 캐시로 재사용했으나 G2-K는 100문항을 새로 생성했습니다. 두 실측 중앙값을 캐시 없는 동일 조건의 속도 비교로 취급하지 않습니다.

## PJ 번호가 포함된 질문

golden-dev 100문항 모두 PJ 번호를 한 개씩 포함합니다. PJ 번호가 없는 대조 문항은 0개입니다([PJ 분석](pj_analysis.json)). 같은 문자열 `PJ-018`의 실제 토큰은 다음과 같습니다([색인 정보](index.json)).

| 토큰화 | 토큰 |
|---|---|
| G2, 단어 + 한글 2-gram | `pj`, `018` |
| G2-K, Kiwi | `pj`, `-`, `018` |

두 방식 모두 100/100문항에서 `pj`와 요청한 숫자 토큰이 남았습니다. 문자열 전체가 한 토큰이 아니므로 번호의 결합을 직접 보존하는 방식은 두 arm 모두 아닙니다.

| 지표 | 분모 | G2 | G2-K |
|---|---:|---:|---:|
| 상위 5청크의 문서 중 요청된 PJ 폴더가 있는 질문 | 100 | 94 | 84 |
| hit_all | 85 | 30 | 18 |
| hit_any | 85 | 50 | 39 |
| correct | 100 | 66 | 58 |

출처: [PJ 분석](pj_analysis.json). PJ 폴더 지표는 질문의 번호와 문서 경로의 `documents/PJ-xxx/`가 맞는지 확인한 보조 지표이며 정답 근거 적중률은 아닙니다. 같은 질문별로 hit_all은 2문항 개선·14문항 하락·69문항 동일, hit_any는 3문항 개선·14문항 하락·68문항 동일(각 n=85), correct는 5문항 개선·13문항 하락·82문항 동일(n=100)입니다.

Kiwi가 숫자 토큰을 없앤 결과는 아닙니다. 이 표본에서 G2-K는 G2보다 PJ 폴더 일치와 근거 적중이 낮았습니다. 형태소 분석은 PJ 토큰 이외의 단어와 문서 길이도 변경하며, PJ 번호 없는 대조 문항도 없으므로 감소분을 하이픈 분리 자체의 영향으로 단정할 수 없습니다.

## 설정·검증

- G2의 원본 청크 파일 `/home/orca/work/qwen-exp/results/G2/chunks.jsonl`을 그대로 읽었습니다. 1,062개 원본 중 비어 있지 않은 파싱 문서 976개, 청크 1,428개(1,000자/겹침 200자), SHA-256 `cc1d5219e3a34d022792df47363b154ccf3bd2e10e00eada47b69983f430853a`로 G2와 동일합니다([색인 정보](index.json)).
- `/home/orca/work/qwen-kiwi-exp/.venv/bin/python3`, kiwipiepy 0.25.1, `Kiwi(model_type='cong')`, 각 줄에서 `t.form`을 선택해 소문자로 변환하고 품사는 거르지 않았습니다. 질문과 청크 모두 같은 토큰화를 사용했습니다.
- G2의 Okapi BM25 구현에 토크나이저만 선택할 수 있게 했습니다. k1=1.5, b=0.75, IDF=`log(1+(N-df+0.5)/(df+0.5))`, 청크 top-5 및 동점 처리, 순위 순서의 문서 중복 제거는 동일합니다. G2의 기본 토크나이저를 다시 실행하여 F100 100/100문항의 기존 상위 5청크 순위가 그대로임을 확인했습니다.
- G2-K top-5의 중복 제거 후 문서 4개인 질문은 17개, 문서 5개인 질문은 83개입니다. 추가 문서를 넣지 않았습니다. 100개 검색의 독립 BM25 순위 검증, 검색 단계와 생성 근거 일치, 생성 응답 및 채점 응답 캐시 일치 모두 100/100입니다([검증 결과](validation.json)).
- 질문 100개는 동일 golden-dev이며 먼저 검색만 실행했습니다. 이후 같은 순위·근거로 GEN-v1(qwen3.7-plus) 및 JUDGE-v1(qwen3.8-max), thinking=false, temperature=0을 사용했습니다. 검색·생성·채점 오류는 0/100입니다.

## 사용량·추적

F100 실제 사용량([usage.json](usage.json)):

| 모델 | 실제 호출 | 캐시 적중 | prompt tokens | completion tokens | total tokens |
|---|---:|---:|---:|---:|---:|
| qwen3.7-plus | 100 | 0 | 203,853 | 5,599 | 209,452 |
| qwen3.8-max | 100 | 0 | 26,284 | 4,225 | 30,509 |
| 합계 | 200 | 0 | 230,137 | 9,824 | 239,961 |

모든 실제 호출의 응답·usage를 `/home/orca/work/qwen-exp/cache/G2-K/`에 저장했으며 200/200개 응답 캐시와 호출별 사용량 합계를 검증했습니다. 3,000,000토큰 제한을 넘지 않았습니다. 공식 가격표를 확인하지 않았으므로 생성·채점 비용은 표시하지 않았습니다.

LangSmith `autorag-hackathon`, `G2` 및 `G2-K` 두 태그로 200회 추적 전송(실패 0회, 건너뜀 0회), 본문 전체 마스킹, 14:36:51 KST에 run 1개를 다시 읽어 두 태그와 프로젝트, 입력·출력 마스킹을 확인했습니다([추적 검증](trace.validation.json)).

## 산출물·실행 명령

작업 디렉터리는 `/home/orca/orca/workspaces/autorag-hackathon/retrieval-exp`, 브랜치 `kodonghui/retrieval-exp`입니다. 원시 결과는 `/home/orca/work/qwen-exp/results/G2-K/`의 `f100.retrieval.jsonl`, `f100.jsonl`, `f100.judged.jsonl`, `qwen.calls.jsonl`, `runner.log`, `*.timing.json`에 있습니다.

```sh
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export QWEN_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
export LANGSMITH_PROJECT=autorag-hackathon PYTHONDONTWRITEBYTECODE=1
O=/home/orca/work/qwen-exp/results/G2-K
/home/orca/work/qwen-kiwi-exp/.venv/bin/python3 experiments/lib/g2k_bm25.py --tokenizer kiwi --questions /home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl --out "$O/f100.jsonl"
python3 experiments/lib/summarize.py "$O/f100.jsonl" > "$O/f100.summary.json"
python3 experiments/lib/judge.py "$O/f100.jsonl"
/home/orca/work/qwen-kiwi-exp/.venv/bin/python3 experiments/lib/validate_g2k.py
```

## 명세 차이와 제한

- G2-K 명세 및 후속 요청의 n=100 조건에 따라 별도 S30 실행 없이 F100 검색 단계와 생성·채점을 순서대로 실행했습니다. G2와 똑같은 청크와 동일한 BM25 식을 사용했으며 검색 설정에서 토크나이저 외 차이는 없습니다.
- LangSmith는 개인 정보 부분 마스킹보다 엄격한 전체 본문 마스킹을 사용했고 질문 ID 대신 cache_id와 prompt_version으로 호출을 식별했습니다.
- 실행 후에 사용량 로깅 프록시 안내를 받았으므로 기존 캐시와 실행을 바꾸지 않았습니다. 원래 Qwen 엔드포인트를 사용한 호출은 로컬 호출 기록·usage로 검증했습니다.
- 별도 검색-only 대조 실행이 이미 필요한 지표를 제공하는 기존 G2 결과를 재사용했습니다. 기존 G2의 검색 단계 wall time은 별도 측정하지 않았습니다. 남은 실험 작업은 없습니다.
