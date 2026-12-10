# G1 임베딩 검색 설정 검증

**기존 F100 결과를 유지합니다.** 확인한 입력 길이, 모델·차원, 배치 응답과 문서 매핑, 코사인 계산에서 오류를 찾지 못했습니다. 별도로 문서·질문 타입을 구분한 조회에서도 hit_all 4/85, hit_any 16/85가 그대로였습니다. 비교 대상은 이 데이터와 이 임베딩 검색 설정이며, 이 결과를 모든 임베딩 검색 방식의 성능으로 일반화할 수 없습니다.

## 지정된 네 가지 검증

| 확인 항목 | 실측 결과 | 판단 |
|---|---|---|
| 입력 길이·잘림 | G1 청크 1,428개 중 최대 1,000자(UTF-8 1,704바이트), 질문 100개 중 최대 50자(106바이트), 실제 154개 임베딩 배치 중 최대 전체 6,139토큰 | 잘림 근거 없음 |
| 모델·차원 | 원래 배치 응답 154/154개에서 text-embedding-v4 확인, 문서 벡터 1,428개와 질문 벡터 100개 모두 1,024차원, 유한한 값·0이 아닌 norm | 동일 설정 |
| 코사인과 내적 | 문서 norm 0.999999898–1.000000172, 질문 norm 0.999999885–1.000000112; 코사인·내적 top-5 순서 100/100문항 일치 | 정규화 또는 점수 계산 오류 없음 |
| 문서·배치 매핑 | 원본 스테이징에서 청크를 독립 재구성하여 1,428/1,428개 일치, 실제 호출 캐시 154개 배치의 인덱스·본문 순서를 재구성, float32 색인 1,428개 일치, 질문별 코사인 순위 100/100문항 일치 | 매핑 오류 없음 |

출처: [sanity.json](sanity.json), `experiments/lib/g1_sanity.py`, `/home/orca/work/qwen-exp/results/G1/`의 원본 벡터·질문별 결과와 `/home/orca/work/qwen-exp/cache/emb/batches/`의 실제 응답. 2026-12-10 14:31:09.635–14:31:14.153 KST에 오프라인 검증했습니다(Qwen 호출 0회).

- G1 명세의 청크는 1,000자/겹침 200자입니다. `maxChunkSize=4096`는 G1의 설정이 아닙니다. Alibaba Cloud의 [OpenAI 호환 임베딩 API 문서](https://www.alibabacloud.com/help/en/model-studio/embedding-interfaces-compatible-with-openai)는 싱가포르 text-embedding-v4에 입력당 최대 8,192토큰, 한 배치 최대 10개를 명시합니다. 실제 배치 전체의 최대 토큰 수도 8,192보다 작으며 입력 텍스트를 자르는 코드는 없습니다. 이 확인은 G1에만 해당하며 R1의 청크 설정은 검사하지 않았습니다.
- F100의 고유 정답 근거 파일 136개 중 5개는 청크가 없습니다. 따라서 근거가 있는 85문항 가운데 모든 근거를 색인한 문항은 80개입니다. 파일 경로 비교에는 원본 `documents/...`를 사용했으며 누락 파일을 맞은 것으로 처리하지 않았습니다.
- F100 코사인·내적 상위 5청크 결과는 모두 hit_all 4/85, hit_any 16/85입니다. 코사인 상위 50청크까지 넓힌 참고 결과는 hit_all 18/85, hit_any 31/85입니다. 검색 가능한 근거가 있는 80문항에서 첫 정답 근거 청크 순위의 중앙값은 75.5입니다. 상위 5청크의 정답 근거 순위가 낮다는 관측이며 잘림이나 벡터 매핑 문제가 아닙니다.
- 질문 100/100개에 PJ 번호가 포함됩니다. 따라서 프로젝트 식별자가 중요한 이 표본에서 관측한 결과입니다. 다른 질의 유형이나 임베딩 모델로 확장한 결과는 확인하지 않았습니다.

## 질문 타입 지정 추가 검증

Alibaba Cloud [DashScope 임베딩 API 명세](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/text-embedding-synchronous-api)는 검색에서 문서와 질문의 `text_type`을 구분할 수 있다고 설명합니다. 기존 OpenAI 호환 API 명세에 이 옵션이 나와 있지 않아 같은 Qwen 호스트의 공식 네이티브 경로를 별도 진단했습니다.

| 검증 | n | 결과 |
|---|---:|---|
| 네이티브 `text_type=document`과 원래 문서 벡터 대조 | 청크 10개 | 최소 코사인 0.999999132, 중앙값 1.0 |
| 네이티브 `text_type=query`와 원래 질문 벡터 대조 | 질문 100개 | 최소 코사인 0.999998284, 중앙값 1.0 |
| 원래 G1과 질문 타입 지정 순위 대조 | 질문 100개 | top-5 청크·문서 순서 99/100 일치 |
| 질문 타입 지정 F100 검색 점수 | 질문 100개(근거 85개) | hit_all 4/85, hit_any 16/85 |

출처: [질문 타입 진단 요약](query-role.summary.json), `/home/orca/work/qwen-exp/results/G1-Q/f100.retrieval.jsonl`, `query_rank_inputs.jsonl`. 비교용 문서 10개는 전체 청크에서 일정한 간격으로 선택했습니다. 문서 벡터 대조 후 원래 1,428청크 벡터에 질문 타입을 지정한 질문 벡터만 사용했습니다. 이 API 호출에서 질문 타입 지정 여부가 결과를 바꾸지 않았다는 관측이며, 내부적으로 그 파라미터가 적용됐는지는 확인할 수 없습니다. 추가 instruct와 다른 임베딩 설정을 최적화한 실험은 하지 않았습니다.

진단은 14:32:27.605–14:32:36.052 KST(8.447초), text-embedding-v4 11회(문서 대조 1회, 질문 10회), 입력 7,994토큰, 캐시 적중 0회, 호출 실패 0회입니다([진단 사용량](query-role.usage.json), [진단 시간](query-role.timing.json)). 원본 G1 점수·사용량은 바꾸지 않았습니다. 호출 11개의 응답 캐시가 모두 있습니다. LangSmith `autorag-hackathon`, 태그 `G1`·`G1-Q`로 11회 성공 전송했고 원격 run 1건의 두 태그와 전체 본문 마스킹을 확인했습니다([추적 검증](query-role.trace-validation.json)). 네이티브 응답은 total_tokens만 반환해서 당시 추적의 input_tokens가 0으로 표시된 것을 확인했습니다. 로컬 사용량은 임베딩의 total_tokens 전부를 입력으로 계상했으며 향후 호출의 추적도 이를 반영하도록 처리했습니다.

## 재현 명령과 결론

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 experiments/lib/g1_sanity.py
set -a; . ~/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export QWEN_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
python3 experiments/lib/g1_query_role_check.py
```

지정된 설정 오류를 찾지 못해 G1 F100 생성·채점을 다시 호출하지 않았습니다. 원본 G1 보고서는 [REPORT.md](REPORT.md)이며 추가 진단은 별도 산출물입니다.
