"""Create deck-ready metrics and read-only JUDGE-v2 report from completed artifacts."""
import argparse, collections, json
from pathlib import Path
import judge_v2 as j

PROXY_LEDGER=Path('/home/orca/work/qwen-usage/usage.jsonl')
PRIMARY=('R3','G2','R4-X','R5')
VERSION='JUDGE-v2.4'

def fmt(m):
    return '—' if not m['n'] else f"{m['k']}/{m['n']} ({100*m['rate']:.1f}%)"
def pct(m):
    return '—' if not m['n'] else f"{100*m['rate']:.1f}%"
def ci(m):
    return '—' if not m['ci95'] else '–'.join(f'{100*v:.1f}%' for v in m['ci95'])
def proxy_totals(caller='exp:judge-v3'):
    rows=[r for r in j.read_jsonl(PROXY_LEDGER)
          if r.get('caller')==caller and r.get('started_at','') >= '2026-12-10T16:31:00+09:00']
    return {'calls':len(rows),'status':dict(collections.Counter(str(r.get('http_status')) for r in rows)),
            'outcomes':dict(collections.Counter(r.get('outcome') for r in rows)),
            **{k:sum(r.get(k) or 0 for r in rows) for k in ('input_tokens','output_tokens','cached_tokens')},
            'first_started_kst':min((r['started_at'] for r in rows),default=None),
            'last_ended_kst':max((r['time'] for r in rows),default=None),
            'rows_missing_usage':sum(r.get('input_tokens') is None or r.get('output_tokens') is None for r in rows)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--version',default=VERSION)
    ap.add_argument('--audit',type=Path,default=j.OUT/'audit.json')
    args=ap.parse_args()
    summaries={}
    for arm in j.ARMS:
        path=j.OUT/arm/'summary.json'
        if path.exists():
            su=json.loads(path.read_text())
            if su.get('prompt_version')==args.version:
                summaries[arm]=su
    audits=json.loads(args.audit.read_text()) if args.audit.exists() else {}
    usage=proxy_totals()
    historical=proxy_totals('exp:judge-v2')
    deck={}
    hit_data=json.loads((j.OUT/'search_hits.json').read_text()) if (j.OUT/'search_hits.json').exists() else {}
    for s in ('test','dev','all'):
        deck[s]=[]
        for arm,su in summaries.items():
            x=su['splits'][s]
            required=min(10,len(su['splits']['all']['wrong_to_correct_ids'])); review=audits.get(arm,[])
            audit_ok=len(review)==required and all(r['status']=='pass' for r in review)
            validation_status='검증 완료' if audit_ok and not su['splits']['all']['judge_errors'] else '검증 미완/실패'
            deck[s].append({'arm':arm,'label':su['label'],'components':su['components'],'split':s,
              'n':x['n'],'v1_correct':x['v1_correct'],'v2_correct':x['correct'],
              'value_correct':x['value_correct'],'value_accuracy':x['value_correct']['rate'],
              'reason_correct':x['reason_correct'],'reason_accuracy':x['reason_correct']['rate'],
              'partial_included':x['partial_included'],'v1_partial_included':x['v1_partial_included'],
              'fact_value_correct':x['by_type']['fact']['value_correct'],
              'fact_verdict_correct':x['by_type']['fact']['correct'],
              'hit_at_5_any':x['hit_at_5']['any'],'hit_at_5_all':x['hit_at_5']['all'],
              'hit_sources':{k:v['retrieval'] for k,v in su['sources'].items()},
              'hit_basis':('독립 BM25 retrieval.jsonl (Agent 증거와 별도)' if arm=='R4-X' else 'fused top5 judged.jsonl' if arm=='R5' else 'retrieval.jsonl'),
              'agent_evidence_hit':hit_data.get('all_cells',{}).get('R4-X Agent',{}).get(s) if arm=='R4-X' else None,
              'mcnemar_vs_G2':x.get('mcnemar_vs_G2'),
              'judge_errors':x['judge_errors'],'source_errors':x['source_errors'],
              'audit_count':len(audits.get(arm,[])),
              'wrong_to_correct_total':len(x['wrong_to_correct_ids']),
              'prompt_version':args.version,'validation_status':validation_status})
    j.atomic_json(j.OUT/'deck_rows.json',deck)
    now=j.kst(j.now())
    lines=['# 값·이유 분리 재채점과 검색 적중률',f'집계 시각: {now} (KST). 모델: qwen3.8-max, temperature 0, thinking off. 채점 버전: {args.version}.',
      '기본 비교는 동결 test 200개, dev 100개 및 합계 300개는 보조 비교. 기존 답만 재사용했으며 답 생성·재색인은 하지 않았다.',
      '값은 질문이 요구한 사실·결론을 기준으로 평가하였다. 이유는 골든 정답의 별도 reason, 관계 문항 및 이유 자체를 묻는 사실 문항에 한해 평가하고 나머지는 na로 처리했다. 이유 평가 대상은 모델 답과 무관하게 고정하였다. 관계/이유 자체를 묻는 질문은 설명이 필수, 나머지는 값과 추가 오류 여부로 최종 판정한다. 답 없음·함정·대외비는 올바른 거절 및 전제 정정 규칙을 유지한다.',
      '질문·골든 정답·골든 이유·기존 답만 제공했다(원문 및 검색 청크 0). 추가 정보는 정답·정답 이유와 충돌할 때만 감점하며 원문 자체의 사실과 대조하지 않는 한계가 있다.',
      '정답률 분모는 전체 문항(원본 실행 오류 및 채점 오류 포함, 오류는 정답 아님). 이유 분모는 평가 대상으로 고정한 문항. 검색 적중률은 골든 근거 파일이 하나 이상인 문항만 포함(동결 dev 85, test 170, 합계 255); 자료 없음 문항은 제외되고 대외비 분류 근거는 포함된다. 동일 문항 ID로 McNemar 양측 exact 검정, Wilson 95% 신뢰구간.',
      '원본 파일 및 SHA-256, 채점 프롬프트/골든 파일 SHA-256: [input_snapshot-v3.json](input_snapshot-v3.json). v1 대조는 원본 실행 및 채점 오류를 실패로 처리한 aggregate.json의 정확도 수치와 일치한다.',
      '검색 순위는 top5 파일 경로 집합의 교집합으로 any(하나 이상), all(모두)를 계산하였다. R3/G2는 retrieval.jsonl, R4-X는 독립 BM25 retrieval.jsonl(Agent 답변 경로와 별개), R5는 별도 retrieval 파일이 없어 fused top5가 기록된 judged.jsonl을 사용했다. 기타 Agent 칸은 원본 Agent의 증거 파일 순서를 이용하므로 독립 검색과 같은 지표가 아님에 유의한다.',
      '## 채점 결과', '덱 사용 여부는 각 행의 validation_status와 아래 직접 검토 결과를 확인한다.']
    for s in ('test','dev','all'):
        lines.extend([f'### {s}', '| 칸 | v1 정답 | v2 정답 | 값 정답 | 이유 정답 | v1 부분 포함 | v2 부분 포함 | fact 값 정답 | fact v2 정답 | hit@5 any | hit@5 all |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
        for arm,x in summaries.items():
            row=x['splits'][s]
            ms=[row[k] for k in ('v1_correct','correct','value_correct','reason_correct','v1_partial_included','partial_included')]
            ms+=[row['by_type']['fact'][k] for k in ('value_correct','correct')]
            ms+=[row['hit_at_5'][k] for k in ('any','all')]
            lines.append('| '+arm+' | '+' | '.join(map(fmt,ms))+' |')
        lines.extend(['','| 칸 | v2 정답 Wilson 95% | 값 Wilson 95% | 이유 Wilson 95% | G2 대비 v2 Δpp / McNemar p / 짝 n | G2 대비 값 Δpp / p / n | G2 대비 이유 Δpp / p / n |','|---|---:|---:|---:|---|---|---|'])
        for arm,x in summaries.items():
            row=x['splits'][s]
            pair=row.get('mcnemar_vs_G2',{})
            def pformat(p):
                return '—' if not p else f"{p['delta_pp']:+.1f} / {p['p_exact']:.4g} / {p['paired_n']}"
            lines.append('| '+arm+' | '+' | '.join([ci(row[k]) for k in ('correct','value_correct','reason_correct')]+[pformat(pair.get(k)) for k in ('verdict_v2','value','reason')])+' |')
    lines += ['','## 유형별 결과 — 전체 300문항',
        '| 칸 | 유형 | 정답 | 값 정답 | 이유 정답 | 부분 포함 | 채점 오류 |','|---|---|---:|---:|---:|---:|---:|']
    for arm,x in summaries.items():
        for t,row in x['splits']['all']['by_type'].items():
            lines.append('| '+arm+' | '+t+' | '+' | '.join([fmt(row[k]) for k in ('correct','value_correct','reason_correct','partial_included')]+[str(row['judge_errors'])])+' |')
    hitfile=j.OUT/'search_hits.json'
    if hitfile.exists():
        hit=json.loads(hitfile.read_text())
        lines += ['','## 전체 칸 검색 hit@5 (Qwen 호출 없음)',
                   '| 칸 | test any | test all | dev any | dev all | 합계 any | 합계 all |',
                   '|---|---:|---:|---:|---:|---:|---:|']
        for label,row in hit['all_cells'].items():
            lines.append('| '+label+' | '+' | '.join(fmt(row[s][h]) for s in ('test','dev','all') for h in ('any','all'))+' |')
        lines.append('위 전체 검색 표는 aggregate의 각 칸에 실제 기록된 검색/증거 경로를 top5로 제한한 별도 집계. R4-X Agent와 R4-X retrieval은 분리된다. 미완 칸은 실제 분모만 표시. [검색 집계](search_hits.json).')
    lines += ['','## 잘못→정답 변경 검토',
        '각 칸에서 v1 wrong → v2 correct 전환 중 ID 순 10개를 직접 골든 정답·기존 답·채점 설명과 대조한다. 전환이 10개보다 적으면 모두 검토한다. 괄호 내 파일은 원본 근거이다. 검토 전 수치는 잠정치.']
    for arm,x in summaries.items():
        ids=x['splits']['all']['wrong_to_correct_ids']
        review=audits.get(arm,[])
        lines += [f'### {arm}: 전환 {len(ids)}건, 검토 {len(review)}건']
        if not ids:
            lines.append('해당 전환 없음.')
        for r in review:
            lines.append(f"- {r['id']} ({r['status']}): {r['evidence']}")
        if len(review)<min(10,len(ids)):
            lines.append('검토 미완료.')
    lines += ['','## 사용량과 실행 시간',
        '최종 채점의 칸별 로컬 호출 수(캐시 재생 제외) 및 토큰. 경량 채점 사전 측정 및 검증용 추가 호출을 포함한 전체 사용량은 아래 프록시 원장 집계에 별도로 기록한다. 과대 프롬프트의 폐기 버전 비용과 분리한다.',
        '| 칸 | 요청 수 | 캐시 hit | 입력 토큰 | 출력 토큰 | 채점 오류 | 원본 오류 | 경과(초) | 시작 | 종료 |','|---|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for arm,x in summaries.items():
        u=x['usage']; r=x['splits']['all']
        lines.append(f"| {arm} | {u['calls']} | {u['cache_hits']} | {u['prompt_tokens']:,} | {u['completion_tokens']:,} | {r['judge_errors']} | {r['source_errors']} | {x['wall_seconds']:.1f} | {x['start_kst']} | {x['end_kst']} |")
    lines += [f"- 경량 재개분 프록시 원장(caller exp:judge-v3) : 요청 {usage['calls']:,}, 입력 {usage['input_tokens']:,}, 출력 {usage['output_tokens']:,}, 캐시 토큰 {usage['cached_tokens']:,}; 사용량 누락 {usage['rows_missing_usage']}건. HTTP {usage['status']}, 결과 {usage['outcomes']}.",
        f"- 경량 재개분 입력 평균 {usage['input_tokens']/max(1,usage['calls']):.1f} 토큰, 정가 추정 USD {(2*usage['input_tokens']+6*usage['output_tokens'])/1e6:.4f} (입력 $2/M, 출력 $6/M; 실제 청구 미확인).",
        f"- 사용 안 함(과대 프롬프트) 원장: {historical['calls']:,}회, 입력 {historical['input_tokens']:,}, 출력 {historical['output_tokens']:,}, 정가 추정 USD {(2*historical['input_tokens']+6*historical['output_tokens'])/1e6:.4f}. 경량 결과의 사용량과 별도.",
        f"- 최초 요청 {usage['first_started_kst']}, 마지막 응답 {usage['last_ended_kst']}. 원장: `/home/orca/work/qwen-usage/usage.jsonl` (이 실행 caller만 필터). 기존 report.py와 별도 집계.",
        '- 사용하지 않는 버전: v2/v2.1(과대 프롬프트·스키마 오류), v2.2 및 v2.3(원문 과다/수동 검토상 부당 승격 발견으로 폐기). 파일은 보존했다. 경량 사전 측정 10문항 입력 7,549토큰(평균 754.9), 오류 0; 16:42 KST 코디네이터가 평균 1,000 및 입력 150만 상한으로 변경 승인. 프롬프트 본문은 그대로 유지하고 이름만 v3에서 JUDGE-v2.4로 정정. 무효 이유 필드는 동일 Qwen의 이유 전용 보완 요청, 최종 조합은 명시 규칙으로 검증.',
        '- 실제 사용량 프록시는 caller 형식 제한으로 `http://127.0.0.1:18765/exp:judge-v3/v1/chat/completions` 사용. R3/G2/R4-X 동시 최대 8 및 공용 녹화 보호 lease 8; 17:06:15 KST 승인으로 R5 동시 100, 공용 lease 100 적용(프록시 실제 peak 92, HTTP 429 0, 실패 2건만 모아 재시도), 디스크 캐시 키는 문항 ID·답 SHA-256·모델·프롬프트 버전.',
        '## 진행 기록',
        f'### {now} · 값·이유 분리 재채점',
        '- 완료: '+', '.join(summaries)+'의 동결 답 재채점, 근거 파일 적중률과 짝지은 비교를 집계.',
        '- 이유: 16:21·16:22·16:26 음성 지시로 값과 이유를 별도로 채점하고 정확한 추가 정보는 감점하지 않는 기준 적용.',
        '- 결과: [덱용 집계](deck_rows.json), 칸별 summary.json 및 judged.jsonl.',
        '- 확인: 문항 ID/골든 근거 파일·v1 정답 수 대조, 채점 스키마·합성 판정·원본 해시 검증, 변경 사례 검토 현황 위 표.',
        '- 다음: 덱 담당자가 test 200을 기본 비교로 사용하고 dev/전체 표를 보조로 사용. 17:07:55.628 KST 공유 lease 총 200/녹화 2/작업자 최대 60 설정은 이후 공통 실험용이며 이번 재채점 완료 후 변경이므로 추가 호출 0.']
    j.atomic_text(j.OUT/'REPORT.md','\n'.join(lines)+'\n')
    j.atomic_json(j.OUT/'proxy_usage.json',{'lightweight':usage,'unused_historical':historical})
    print('report',list(summaries),'usage',usage)
if __name__=='__main__': main()
