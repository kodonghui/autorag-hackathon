"""Validate R1/R2 raw result rows and rebuild arm usage from call ledgers.

Use before the common judge to seed its token guard, and again after judge/
reference. The ledgers (not estimated token counts) are the source of usage.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path

from g_rag_common import atomic_json, read_jsonl

ROOT = Path('/home/orca/work/qwen-exp')
DATA = Path('/home/orca/data/bootcamp-dummynator-scale')
LIB = Path(__file__).resolve().parent
FIELDS = ('calls', 'cached_hits', 'prompt_tokens', 'completion_tokens', 'total_tokens')


def rows(path):
    return read_jsonl(path) if path.exists() else []


def add(summary, model, *, actual, cached, usage, error=False):
    d = summary.setdefault(model, {k: 0 for k in (*FIELDS, 'missing_total_usage_calls',
                                             'missing_prompt_usage_calls', 'missing_completion_usage_calls',
                                             'failed_calls', 'cached_tokens_reported')})
    d['cached_hits'] += cached
    if cached:
        d['cached_tokens_reported'] += int((usage or {}).get('total_tokens', 0) or 0)
    if not actual:
        return
    d['calls'] += 1
    d['failed_calls'] += bool(error)
    for key, missing in [('total_tokens', 'missing_total_usage_calls'),
                         ('prompt_tokens', 'missing_prompt_usage_calls'),
                         ('completion_tokens', 'missing_completion_usage_calls')]:
        if key in (usage or {}) and isinstance(usage[key], (int, float)):
            d[key] += usage[key]
        else:
            d[missing] += 1


def collect_usage(arm):
    d = ROOT / 'results' / arm
    summary, phases = {}, {}
    agent = rows(d / 'agent-calls.jsonl')
    # Smoke calls were executed before S30; row usage counts include cache
    # replays, whereas recent shared runner versions only count actual traces.
    smoke_rows = (rows(d / 'smoke.direct.jsonl') + rows(d / 'smoke.adapter.jsonl')
                  if arm == 'R2' else rows(d / 'smoke.jsonl'))
    smoke_count = sum(sum(u.get('calls', 0) + u.get('cached_hits', 0)
                          for u in r.get('usage', {}).values()) for r in smoke_rows)
    index_end = None
    if (d / 'index-result.json').exists():
        index_end = dt.datetime.fromisoformat(json.loads((d / 'index-result.json').read_text())['ended']).timestamp()
    eval_start = None
    if (d / 's30.eval.start-kst.txt').exists():
        eval_start = dt.datetime.fromisoformat((d / 's30.eval.start-kst.txt').read_text().strip()).timestamp()

    def bump(phase, model, **kwargs):
        add(summary, model, **kwargs)
        add(phases.setdefault(phase, {}), model, **kwargs)

    for i, r in enumerate(agent):
        bump('agent_smoke' if i < smoke_count else 'agent_eval', r['model'],
             actual=r.get('api_called', False), cached=int(r.get('cache_hit', False)), usage=r.get('usage'),
             error=bool(r.get('error') or (r.get('http') or 0) >= 400))
    for r in rows(d / 'embedding-calls.jsonl'):
        phase = ('reindex' if index_end is None or r['time'] <= index_end else
                 'query_embedding_smoke' if eval_start is not None and r['time'] < eval_start else
                 'query_embedding_eval')
        bump(phase, r['model'],
             actual=not r['cache_hit'], cached=int(r['cache_hit']), usage=r.get('usage'),
             error=bool(r.get('error') or (r.get('http') or 0) >= 400))
    for r in rows(d / 'qwen-calls.jsonl'):
        bump(r.get('phase', 'relay'), r['model'], actual=not r['cache_hit'], cached=int(r['cache_hit']),
             usage=r.get('usage'), error=bool(r.get('error') or (r.get('http') or 0) >= 400))
    for r in rows(d / 'qwen.calls.jsonl'):
        # Common GEN/JUDGE client ledger. Cached hits need no provider tokens.
        bump(r.get('version', 'common'), r['model'], actual=not r['cache_hit'],
             cached=int(r.get('count', 1)) if r['cache_hit'] else 0, usage=r.get('usage'),
             error=bool(r.get('err')))
    tr = rows(d / 'qwen-traces.jsonl')
    emb_tr = rows(d / 'embedding-traces.jsonl')
    agent_actual = [a for a in agent if a.get('api_called')]
    relay_actual = [a for a in tr if not a.get('cache_hit')]
    tracing = {
        'agent': {'actual_provider_calls': len(agent_actual), 'success': sum(bool(a.get('trace_ok')) for a in agent_actual)},
        'embedding': {'actual_provider_calls': sum(not r.get('cache_hit') for r in rows(d / 'embedding-calls.jsonl')),
                      'success': sum(bool(a.get('trace_ok')) for a in emb_tr)},
        'rerank_relay_and_reference': {'actual_provider_calls': sum(not r.get('cache_hit') for r in rows(d / 'qwen-calls.jsonl')),
                                       'success': sum(bool(a.get('ok')) for a in relay_actual)},
    }
    for p in d.glob('*.judge.timing.json'):
        o = json.loads(p.read_text())
        tracing[p.name] = o.get('tracing', {})
    atomic_json(d / 'usage.json', summary)
    atomic_json(d / 'usage.by_phase.json', phases)
    atomic_json(d / 'tracing.json', tracing)
    return summary, phases, tracing


def validate(arm, name, sample):
    d = ROOT / 'results' / arm
    result_path = d / name
    rs = rows(result_path)
    qs = read_jsonl(DATA / 'golden-dev.jsonl')
    byid = {q['id']: q for q in qs}
    wanted = [q['id'] for q in qs] if sample == 'all' else Path(sample).read_text().split()
    ids = [r['id'] for r in rs]
    problems = []
    if len(set(ids)) != len(ids):
        problems.append('duplicate question ID')
    if set(ids) - set(wanted):
        problems.append('unexpected question ID')
    invalid_paths, diagnostic_counts = [], collections.Counter()
    for r in rs:
        if r['id'] not in byid:
            continue
        q = byid[r['id']]
        gold = set(e['file'] for e in q['evidence'])
        if set(r['gold']) != gold or r['need'] != len(gold) or r['type'] != q['type']:
            problems.append(f'{r["id"]}: golden/type/need mismatch')
        if len(r['docs']) > 5 or r['hit'] != len(gold.intersection(r['docs'])):
            problems.append(f'{r["id"]}: hit or topK mismatch')
        if r['ms'] < 0:
            problems.append(f'{r["id"]}: negative time')
        for doc in r['docs']:
            if not isinstance(doc, str) or not doc.startswith('documents/') or not (DATA / doc).is_file():
                invalid_paths.append({'id': r['id'], 'doc': doc})
        diagnostic_counts.update(z['code'] for z in r.get('diag', []))
    judged = rows(result_path.with_suffix('.judged.jsonl'))
    judge_errors = sum(bool(r.get('judge_err')) for r in judged)
    if judged and ([r['id'] for r in judged] != ids or any(r.get('verdict') not in ('correct','partial','wrong',None) for r in judged)):
        problems.append('judge result IDs/verdicts mismatch')
    validation = {'requested_n': len(wanted), 'actual_n': len(rs), 'complete': set(wanted) == set(ids) and len(ids) == len(wanted),
                  'ids_match': set(ids) == set(wanted), 'type_counts': dict(collections.Counter(r['type'] for r in rs)),
                  'questions_with_evidence': sum(r['need'] > 0 for r in rs), 'errors': [{'id': r['id'], 'err': r['err']} for r in rs if r.get('err')],
                  'docs_invalid_paths': invalid_paths, 'diagnostics': dict(diagnostic_counts),
                  'judge_n': len(judged), 'judge_errors': judge_errors, 'problems': problems,
                  'source_sha256': hashlib.sha256(result_path.read_bytes()).hexdigest() if result_path.exists() else None,
                  'golden_sha256': hashlib.sha256((DATA/'golden-dev.jsonl').read_bytes()).hexdigest()}
    atomic_json(d / (name + '.validation.json'), validation)
    return validation


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('arm', choices=['R1', 'R2'])
    p.add_argument('--validate', metavar='RESULT_FILENAME')
    p.add_argument('--sample', default=str(LIB / 'sample30.txt'))
    p.add_argument('--sync-budget', action='store_true', help='sync the completed-phase measured usage to the agent budget; requires no live requests')
    args = p.parse_args()
    usage, phases, tracing = collect_usage(args.arm)
    if args.sync_budget:
        bp = ROOT / 'results' / args.arm / 'agent-budget.json'
        state = json.loads(bp.read_text()) if bp.exists() else {'spent': 0, 'unknown_reserved': 0, 'inflight': {}}
        if state['inflight'] or bp.with_name(bp.name+'.lock').exists():
            raise RuntimeError('cannot sync a budget with requests in flight')
        state['spent'] = sum(x['total_tokens'] for x in usage.values())
        atomic_json(bp, state)
    print(json.dumps({'usage': usage, 'tracing': tracing}, ensure_ascii=False, indent=2))
    if args.validate:
        v = validate(args.arm, args.validate, args.sample)
        print(json.dumps(v, ensure_ascii=False, indent=2))
        if not v['complete'] or v['problems']:
            raise SystemExit(1)
