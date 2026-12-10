"""Generate owned Agent split/combined tables from measured artifacts."""
import json, math, statistics, shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
E=Path('/home/orca/work/qwen-exp/results/ALL300')
REPO=Path(__file__).resolve().parent.parent/'results'/'ALL300'
ARMS=('R0','R4','R4-X','R4-K')
def obj(p):return json.loads(p.read_text())
def rows(p):
    if not p.exists():return []
    out=[]
    for line in p.read_bytes().splitlines():
        try:out.append(json.loads(line))
        except json.JSONDecodeError:continue
    return out
def correctness(rs):return {r['id']:r.get('verdict')=='correct' and not r.get('err') and not r.get('judge_err') for r in rs}
def compare(a,b):
    ids=a.keys()&b.keys()
    if not ids:return None
    up=sum(a[i] and not b[i] for i in ids);down=sum(b[i] and not a[i] for i in ids)
    n=up+down
    return {'paired_n':len(ids),'delta_pp':100*(up-down)/len(ids),'p_exact':1 if not n else min(1,2*sum(math.comb(n,k) for k in range(min(up,down)+1))/2**n)}
def ci(k,n):
    z=1.959963984540054;p=k/n;den=1+z*z/n;c=(p+z*z/(2*n))/den
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return f'{k}/{n} ({100*p:.1f}%; {100*max(0,c-h):.1f}–{100*min(1,c+h):.1f}%)'
def cmpfmt(x):return f'{x["delta_pp"]:+.1f}pp; p={x["p_exact"]:.4g}; n={x["paired_n"]}' if x else '미확인'
def resources(text):
    mem=next(l.split() for l in text.splitlines() if l.startswith('Mem:'))
    disk=next(l.split() for l in text.splitlines() if l.startswith('/dev/'))
    return f'{mem[1]}/{mem[-1]}GiB',f'{disk[1]}/{disk[3]}'
suffixes=('agent.result.json','agent.stats.json','agent.usage-reconciled.json','agent.validation.json',
    'agent.summary.json','agent.score.judge.summary.json','agent.score.judge.timing.json',
    'agent.question-usage.csv','agent.resources.before.txt','agent.jsonl.concurrency.jsonl')
data={a:{} for a in ARMS}
for arm in ARMS:
    src=E/arm;dst=REPO/arm;dst.mkdir(parents=True,exist_ok=True)
    if (src/'test.freeze.json').exists():shutil.copyfile(src/'test.freeze.json',dst/'test.freeze.json')
    for split in ('dev','test'):
        p=src/(split+'.agent.result.json')
        required=[src/(split+'.'+s) for s in suffixes[:4]]
        if not all(x.exists() for x in required):continue
        data[arm][split]=tuple(obj(x) for x in required)
        for suf in suffixes:
            f=src/(split+'.'+suf)
            if f.exists():shutil.copyfile(f,dst/f.name)
out=['# R0 · R4 · R4-X · R4-K Agent 300문항 평가',
     f'집계 시각: {datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")} (KST). 원본 1,062문서; dev 100, test 200. R4-X/K는 동일 글 미러 976개 기준입니다.',
     '설정: [공통 동결 기록](FREEZE.md), 각 arm의 test.freeze.json. 기존 정상 S30 문항만 dev에 재사용했고 오류 문항은 성공으로 집계하지 않습니다.',
     '정확도는 Wilson 95% 신뢰구간, 기준 대비 차이·p값은 동일 ID의 정답 여부에 대한 양측 exact McNemar(다중비교 보정 없음)입니다. 비용은 공식 Singapore International 정가 기준 확인된 토큰만 환산한 추정값(제공자 컨텍스트 캐시 할인·실제 청구 미확인)입니다.']
for split in ('dev','test'):
    out += ['',f'## {split} 결과',
      '| arm | n / 근거 있는 n | hit_all | hit_any | correct (95% CI) | partial | 실패 | G2 대비 Δ·p | 알려진 US$/문항 | 최대 동시 실행 | Mem 전체/가용 | 디스크 전체/가용 |',
      '|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|---|']
    for arm in ARMS:
        if split not in data[arm]:
            n=len(rows(E/arm/(split+'.agent.jsonl')))
            out.append(f'| {arm} | 미완 {n}/{100 if split=="dev" else 200} | — | — | 채점 미완 | — | — | — | — | — | — | — |');continue
        r,s,u,v=data[arm][split];n=r['n'];e=r['n_with_evidence'];mem,disk=resources(r['resources_before'])
        cost=s['cost_with_seed_S30']['known_list_usd_per_question']
        nlabel=f'{n}/{e}'+(' (미완)' if n<r['target_n'] else '')
        out.append(f'| [{arm}]({arm}/{split}.agent.result.json) | {nlabel} | {r["hit_all"]}/{e} | {r["hit_any"]}/{e} | {ci(r["correct"],n)} | {r["partial"]}/{n} | {r["agent_failed"]+r["judge_failed_nonagent"]} | {cmpfmt(s["paired_accuracy"]["G2"])} | {cost:.5f} | {r["max_concurrency"]} | {mem} | {disk} |')
    if split in data['R4-K']:
        out.append(f'\n동일 미러 Kiwi 대조 R4-K − R4-X: {cmpfmt(data["R4-K"][split][1]["paired_accuracy"].get("R4-X"))}.')
    if split in data['R4']:
        out.append(f'원본 파일 색인 BM25 ablation R4 − R0: {cmpfmt(data["R4"][split][1]["paired_accuracy"].get("R0"))}.')
    out += ['', '### 사용량 및 실행 시간',
      '| arm | qwen3.7-plus 확인 토큰 | qwen3.8-max 확인 토큰 | 실제 호출(관측) | 캐시 적중(관측) | 사용량 미확인 호출(관측) | LangSmith 신규 미등록 확인 / 등록 미확인 | 신규 Agent 실행 시간 | 채점 실행 시간 | 시각(KST) |',
      '|---|---:|---:|---:|---:|---:|---|---:|---:|---|']
    for arm in ARMS:
        if split not in data[arm]:continue
        r,s,u,v=data[arm][split];full=u['full_observed_usage']
        calls=sum(m['calls'] for m in full.values());hits=sum(m['cached_hits'] for m in full.values());missing=sum(m['missing_usage'] for m in full.values())
        t=lambda model:full.get(model,{}).get('total_tokens',0)
        out.append(f'| [{arm} 사용량]({arm}/{split}.agent.usage-reconciled.json) | {t("qwen3.7-plus"):,} | {t("qwen3.8-max"):,} | {calls:,} | {hits:,} | {missing} | {u["langsmith_confirmed_unregistered_new_calls"]:,} / {u["additional_calls_registration_unknown"]:,} | {r["agent_wall_seconds"]/60:.2f}분 | {r["judge_wall_seconds"]/60:.2f}분 | {r["start_kst"][11:19]}–{r["end_kst"][11:19]} |')
    out.append('')
    for arm in ARMS:
        if split in data[arm]:
            out.append(f'- {arm}: [질문별 CSV]({arm}/{split}.agent.question-usage.csv), [통계·비용]({arm}/{split}.agent.stats.json), [검증]({arm}/{split}.agent.validation.json), [동시 실행 이력]({arm}/{split}.agent.jsonl.concurrency.jsonl), [실행 전 자원]({arm}/{split}.agent.resources.before.txt)')
out += ['', '## 전체 300문항 합산',
    '| arm | n / 근거 있는 n | hit_all | hit_any | correct (95% CI) | partial | 실패 | G2 대비 Δ·p | 알려진 US$/문항 | 지연 중앙값 |',
    '|---|---:|---:|---:|---|---:|---:|---|---:|---:|']
base={}
for split in ('dev','test'):
    paths=[E/'G2'/(split+'.judged.jsonl')]
    if split=='dev':paths.insert(0,E.parent/'G2'/'f100.judged.jsonl')
    for p in paths:base.update(correctness(rows(p)))
for arm in ARMS:
    parts=list(data[arm].values())
    if not parts:continue
    rs=[p[0] for p in parts];n=sum(r['n'] for r in rs);e=sum(r['n_with_evidence'] for r in rs)
    k=sum(r['correct'] for r in rs);partial=sum(r['partial'] for r in rs);failed=sum(r['agent_failed']+r['judge_failed_nonagent'] for r in rs)
    raw=[];judged=[]
    for split in data[arm]:
        raw+=rows(E/arm/(split+'.agent.jsonl'));judged+=rows(E/arm/(split+'.agent.judged.jsonl'))
    known=sum(p[1]['cost_with_seed_S30']['known_list_usd'] for p in parts)
    out.append(f'| {arm} | {n}/{e}'+(' (미완)' if n<300 else '')+f' | {sum(r["hit_all"] for r in rs)}/{e} | {sum(r["hit_any"] for r in rs)}/{e} | {ci(k,n)} | {partial}/{n} | {failed} | {cmpfmt(compare(correctness(judged),base))} | {known/n:.5f} | {statistics.median(r["ms"] for r in raw)/1000:.3f}초 |')
def all_correct(arm):
    return correctness([r for split in ('dev','test') for r in rows(E/arm/(split+'.agent.judged.jsonl'))])
out += ['', f'전체 표본 대응 비교 R4-K − R4-X: {cmpfmt(compare(all_correct("R4-K"),all_correct("R4-X")))}; R4 − R0: {cmpfmt(compare(all_correct("R4"),all_correct("R0")))}. 동결 후 test 결과를 별도 우선 확인합니다.']
out += ['', '## 계측 주의와 검증',
    '- dev는 R0 정상 S30 29문항, 나머지 각 30문항을 재사용했습니다. R0의 기존 실패 질문은 새 dev 운영 규칙으로 평가했습니다. dev 사용량은 과거 S30 실제 사용량과 확대 실행을 합산하며 신규 실행 시간에는 기존 S30 실행 시간이 포함되지 않습니다.',
    '- 동시 실행 8에서 16·32까지 증설, 429/시간 초과 시 감속, 오류 재시도 한 차례라는 운영 결정에 따랐습니다. 실패 질문은 원시 결과를 보존하고 별도 scoring 파일에서 hit=0, 답변 미채점을 적용했습니다.',
    '- R0/R4 dev Agent는 기존 URL 포함 캐시를 유지하기 위해 direct 경로를 사용했습니다. test에서는 HTTP route와 cache identity를 분리해 모든 신규 Provider 호출을 프록시로 보냈습니다.',
    '- LangSmith 월간 trace 한도 초과 이후 신규 전송을 끄고 로컬 전체 마스킹 추적을 남겼습니다. 미등록 확인과 프로세스 종료로 등록 여부를 알 수 없는 추가 호출을 구분했습니다.',
    '- 프록시 경유 호출은 로깅 프록시의 실제 요청·usage를 우선하고, direct 호출은 원장과 해당 실행 시간 내 완전하게 저장된 캐시 응답을 합산했습니다. 누락 usage는 실측 토큰으로 채우지 않았으며 질문에 귀속 불가한 추가 호출은 usage-reconciled.json에 별도로 기록했습니다.',
    '- R4-K Agent는 색인과 첫 질문만 Kiwi 처리합니다. Agent의 질문 분해·재작성 하위 검색어는 Kiwi를 거치지 않습니다. 검색 전용 비교는 [R4-K F100 보고서](../R4-K/RETRIEVAL.md)를 사용하고 원본 파일 색인 R4와 혼합하지 않습니다.',
    '- 비용 출처: [Alibaba Cloud 국제 가격표](https://www.alibabacloud.com/help/en/model-studio/model-pricing), 사용량 담당자의 2026-12-10 14:15:25 KST 확인 기록 /home/orca/work/qwen-usage/prices.json; 실제 청구액은 미확인입니다.',
    '- 원시 파일·호출 원장·마스킹 추적: /home/orca/work/qwen-exp/results/ALL300/{R0,R4,R4-X,R4-K}/; 캐시 /home/orca/work/qwen-exp/cache/<arm>/. 시험 질문은 동결된 설정으로 한 번 실행했고 결과로 튜닝하지 않았습니다.']
verified=[v for arm in ARMS for r,s,u,v in data[arm].values()]
out.append(f'- 분할별 구조 검증 {sum(v["structure_passed"] for v in verified)}/{len(verified)} 통과; 검증 대상 파일의 키 값 발견 합계 {sum(v["secret_scan"]["files_with_key"] or 0 for v in verified)}개. test 설정·프롬프트·입력·색인 설정·기존 dev 결과의 동결 해시 검증은 각 test.agent.validation.json에 있습니다.')
for arm in ARMS:
    for split,(r,s,u,v) in data[arm].items():
        if u['recovered_actual_calls_without_local_ledger'] or u['direct_unobserved_calls_possible']:
            out.append(f'- {arm} {split}: 원장 밖 실제 호출 {u["recovered_actual_calls_without_local_ledger"]}건 확인, direct 중단으로 추가 미기록 호출 가능={u["direct_unobserved_calls_possible"]}; [보정 기록]({arm}/{split}.agent.usage-reconciled.json).')
        if not v['structure_passed']:out.append(f'- {arm} {split}: 구조 검증 미통과, [검증 상세]({arm}/{split}.agent.validation.json).')
out += ['', '## 실행 명령', chr(96)*3+'sh',
    'W=/home/orca/work/qwen-prep; E=/home/orca/work/qwen-exp',
    'export PATH="$W/tools/bin:/home/orca/.local/opt/node-v24.22.3-linux-x64/bin:$PATH"',
    'set -a; . ~/.config/qwen-hackathon.env; set +a',
    'export HOME="$W/home" AUTORAG_LITE_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/core.js"',
    'export LIBRARIAN_MODULE="$W/tools/npm/node_modules/@autorag/librarian/dist/index.js" MINSYNC_BINARY="$W/tools/bin/minsync"',
    'export AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1',
    '# arm=R0/R4/R4-X/R4-K; split=dev/test; d=$E/results/ALL300/$arm',
    '# ws=$E/ws/$arm (R4-X: KX-B, R4-K: KK-B); field=question (R4-K: question_k)',
    '# golden=golden-dev/test.jsonl (R4-K: 공유 Kiwi 변환 질문 파일)',
    '# dev: 정상 S30 결과를 dev.agent.jsonl에 먼저 복사; test는 새 파일',
    'export QWEN_BASE_URL="http://127.0.0.1:18765/exp:$arm/compatible-mode/v1"',
    'if [ "$split" = dev ] && { [ "$arm" = R0 ] || [ "$arm" = R4 ]; }; then',
    '  unset AGENT_QWEN_BASE_URL',
    'else export AGENT_QWEN_BASE_URL="$QWEN_BASE_URL"; fi',
    'if [ "$split" = test ] && { [ "$arm" = R0 ] || [ "$arm" = R4 ]; }; then',
    '  export AGENT_CACHE_BASE_URL=https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1',
    'else unset AGENT_CACHE_BASE_URL; fi',
    'unset LANGSMITH_API_KEY AGENT_STOP_AT_EPOCH_MS  # test 실행',
    'node experiments/lib/agent_eval.mjs --config "experiments/configs/$arm.json" --ws "$ws" --golden "$golden" --question-field "$field" --sample all --out "$d/$split.agent.jsonl"',
    'python3 experiments/lib/agent_set_metrics.py "$arm" "$split" prepare',
    'python3 experiments/lib/summarize.py "$d/$split.agent.score.jsonl" > "$d/$split.agent.summary.json"',
    'python3 experiments/lib/agent_set_judge.py --golden "/home/orca/data/bootcamp-dummynator-scale/golden-$split.jsonl" "$d/$split.agent.score.jsonl" --arm "$arm" --workers 8 --out "$d/$split.agent.judged.jsonl"',
    'python3 experiments/lib/agent_set_metrics.py "$arm" "$split" finalize',
    'python3 experiments/lib/agent_set_validate.py "$arm" "$split"',
    'python3 experiments/lib/agent_set_statistics.py "$arm" "$split"',
    chr(96)*3]
path=REPO/'R0-R4-AGENTS-REPORT.md';path.write_text('\n'.join(out)+'\n')
print(str(path))
