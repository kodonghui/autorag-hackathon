# LangSmith 추적(실험 Qwen 호출)

- 결정: 동희님 12/10 14:13, 실험 Qwen 호출에 LangSmith 추적을 붙인다. 프로젝트 `autorag-hackathon`, run 마다 arm 태그(G1, G2, R0 …).
- 보내는 글은 모두 PII 마스킹을 거친다: 이메일, 주민번호, 카드번호, 사업자번호, 전화, 그리고 `world.json` 연락처의 사람 이름 → `[이메일]` `[주민번호]` `[카드번호]` `[사업자번호]` `[전화]` `[이름]`. 환경 변수 `QWEN_API_KEY`·`LANGSMITH_API_KEY` 값이 글에 섞이면 `[SECRET]`. 임베딩 벡터는 보내지 않는다.
- 회사 이름·주소·프로젝트 번호·장비명·금액은 마스킹하지 않는다(개인정보가 아니라 판단, 바꿀 수 있음).

## 키 넣기
```sh
. /home/orca/orca/workspaces/autorag-hackathon/retrieval-exp/experiments/lib/load_langsmith_key.sh
```
`/home/orca/.config/corthex/ai-keys.env` 에서 `LANGSMITH_API_KEY` 한 줄만 읽어 환경 변수로 둔다. 그 파일의 다른 키는 읽지 않는다. 값을 출력·파일·로그·커밋에 쓰지 않는다. Docker 로 돌리면 호스트 환경 변수를 그대로 넘긴다(compose `environment: - LANGSMITH_API_KEY`). 키 파일을 복사하지 않는다.

## 쓰는 법
- Python(G1·G2·채점·리랭크·임베딩 스크립트): `from lstrace import trace_llm` → Qwen 호출이 끝날 때마다
  `trace_llm(arm, name, model, inputs, outputs, usage, start, end, error=None, metadata={"question_id": …, "prompt_version": …, "cached": False})`.
  캐시에서 꺼낸 결과는 보내지 않는다(실제 호출만). 실패해도 실험은 계속된다(stderr 에 상태만).
- Node(Agent 실행기 `agent_eval.mjs`): `import { wrapFetchForQwen, setTraceContext } from './lstrace.mjs'` →
  프로세스 시작 때 `wrapFetchForQwen({ arm, base: QWEN_BASE_URL, rerankBase: '<compatible-api/v1>' })`, 질문마다 `setTraceContext({ question_id })`. Agent 안의 chat·embeddings·reranks 호출이 각각 run 하나로 올라간다(스트리밍 응답은 복제본에서 읽음).
- 사용량 기록(`usage.jsonl`, 병렬 worker 가 `/home/orca/work/qwen-usage/` 에 만드는 로깅 프록시)은 따로 유지한다. 프록시 주소가 오면 `QWEN_BASE_URL` 을 그 주소로 바꾸고, `wrapFetchForQwen` 의 `base` 도 같은 주소로 준다.

## 확인(12/10 14:18 KST)
- Python: qwen3.7-plus 호출 1회를 tag `SMOKE` 로 보냄 → `GET /runs/<id>` 로 다시 읽어 이름 `smoke-chat`, tags `['SMOKE']`, 입력이 `[이름]([전화])` 로 마스킹된 것, total_tokens 41 을 확인. 프로젝트 `autorag-hackathon` 이 생김(`GET /sessions?name=autorag-hackathon`).
- Node: `traceLLM` 1회 POST 성공(run id 받음), 마스킹 함수가 이름·전화·이메일을 바꾼 것 확인. `wrapFetchForQwen` 의 스트리밍 경로는 Agent 실행에서 처음 쓰이므로 R0 runner 가 첫 질문 뒤 LangSmith 에서 run 이 보이는지 확인한다.
- 테스트 run 2개(tag `SMOKE`)가 프로젝트에 남아 있다. 결과 표에는 영향 없음.
