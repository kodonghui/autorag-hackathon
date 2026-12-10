"""Check R0/R4 S30 artifacts against the frozen sample and provider call ledger."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import statistics

LIB = Path(__file__).resolve().parent
SOURCE = Path('/home/orca/data/bootcamp-dummynator-scale')
EXP = Path('/home/orca/work/qwen-exp')
FIELDS = ('calls', 'cached_hits', 'prompt_tokens', 'completion_tokens', 'total_tokens')


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def obj(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def usage(calls):
    out = defaultdict(Counter)
    for c in calls:
        u = out[c['model']]
        if c.get('cache_hit'):
            u['cached_hits'] += 1
        elif c.get('api_called'):
            u['calls'] += 1
            for k in FIELDS[2:]:
                u[k] += (c.get('usage') or {}).get(k, 0)
    return {m: {k: u[k] for k in FIELDS} for m, u in out.items()}


def same_usage(measured, expected):
    return all(measured.get(m, {}).get(k, 0) == expected.get(m, {}).get(k, 0)
               for m in measured.keys() | expected.keys() for k in FIELDS)


def secret_scan(paths):
    secrets = [os.environ[k].encode() for k in ('QWEN_API_KEY', 'LANGSMITH_API_KEY') if os.environ.get(k)]
    scanned = matches = 0
    if not secrets:
        return {'checked': False}
    for path in paths:
        if not path.is_file():
            continue
        content = path.read_bytes()
        scanned += 1
        matches += any(secret in content for secret in secrets)
    return {'checked': True, 'files_checked': scanned, 'files_with_key': matches}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('arm', choices=['R0', 'R4', 'R4-X', 'R4-K'])
    args = p.parse_args()
    arm = args.arm
    out = EXP / 'results' / arm
    sample = LIB / 'sample30.txt'
    golden = SOURCE / 'golden-dev.jsonl'
    config = LIB.parent / 'configs' / (arm + '.json')
    ids = sample.read_text().split()
    questions = {q['id']: q for q in rows(golden)}
    agent = rows(out / 's30.jsonl')
    judged = rows(out / 's30.judged.jsonl')
    calls = rows(out / 'agent-calls.jsonl')
    budget = obj(out / 'agent-budget.json')
    aggregated = usage(calls)
    agent_usage = obj(out / 'agent-usage.json')
    combined = obj(out / 'usage.json')
    judge_timing = obj(out / 's30.judge.timing.json')
    judge_summary = obj(out / 's30.judge.summary.json')
    judge_calls = [c for c in rows(out / 'qwen.calls.jsonl') if c.get('version') == 'JUDGE-v1']
    docs = [d for r in agent for d in r['docs']]
    sessions = [r['sessionId'] for r in agent if r.get('sessionId')]
    actual = [c for c in calls if c.get('api_called')]
    cached = [c for c in calls if c.get('cache_hit')]
    cache_dir = EXP / 'cache' / arm
    missing_cache = []
    interrupted = []
    for c in actual + cached:
        f = cache_dir / (c['cache_key'] + '.json')
        if c.get('api_called') and not c.get('cached_written') and c.get('error'):
            interrupted.append(c['call_id'])
            continue
        if not f.exists() or obj(f).get('usage') != c.get('usage'):
            missing_cache.append(c['call_id'])
    missing_judge_cache = [
        c['cache_id'] for c in judge_calls
        if (c.get('cache_hit') or not c.get('err'))
        and not (cache_dir / (c['cache_id'] + '.json')).is_file()
    ]
    checks = {
        'exact_frozen_S30_ids_in_order': len(ids) == 30 and [r['id'] for r in agent] == ids,
        'gold_and_type_match': all(r['type'] == questions[r['id']]['type'] and r['gold'] == list(dict.fromkeys(e['file'] for e in questions[r['id']]['evidence'])) for r in agent),
        'top5_and_document_paths': all(len(r['docs']) <= 5 for r in agent) and all(d.startswith('documents/') and (SOURCE / d).is_file() for d in docs),
        'hit_and_need_recomputed': all(r['need'] == len(r['gold']) and r['hit'] == len(set(r['gold']) & set(r['docs'])) for r in agent),
        'valid_latency_and_answer': all(isinstance(r['ms'], (int, float)) and r['ms'] >= 0 and isinstance(r['answer'], str) for r in agent),
        'distinct_sessions': len(sessions) == len(set(sessions)),
        'per_question_usage_matches_ledger': all(same_usage(r['usage'], usage([c for c in calls if c['question_id'] == r['id']])) for r in agent),
        'agent_usage_matches_ledger': same_usage(agent_usage, aggregated),
        'all_provider_call_usage_observed': all(c.get('usage') is not None for c in actual),
        'all_completed_responses_cached': not missing_cache,
        'budget_matches_usage_and_below_limit': budget['spent'] == sum(u['total_tokens'] for u in aggregated.values()) and budget['spent'] + budget['unknown_reserved'] <= 3_000_000 and not budget['inflight'],
        'judge_exact_frozen_S30': [r['id'] for r in judged] == ids and judge_summary['n'] == 30,
        'judge_verdict_counts_match': all(judge_summary[v] == sum(r.get('verdict') == v for r in judged) for v in ('correct', 'partial', 'wrong')) and judge_summary['errors'] == sum(bool(r.get('judge_err')) for r in judged),
        'judge_completed_responses_cached': not missing_judge_cache,
        'agent_tokens_preserved_in_combined_usage': all(combined[m][k] >= agent_usage[m][k] for m in agent_usage for k in FIELDS),
        'judge_tokens_in_combined_usage': all(combined.get(m, {}).get(k, 0) == agent_usage.get(m, {}).get(k, 0) + judge_timing['usage'].get(m, {}).get(k, 0) for m in agent_usage.keys() | judge_timing['usage'].keys() for k in FIELDS),
        'combined_tokens_below_limit': sum(u['total_tokens'] for u in combined.values()) + budget['unknown_reserved'] < 3_000_000,
    }
    secret_paths = list(out.rglob('*')) + list(cache_dir.rglob('*'))
    workspace = {'R4-X':'KX-B','R4-K':'KK-B'}.get(arm,arm)
    for w in [EXP / 'ws' / workspace, EXP / 'ws' / (workspace + '-b')]:
        secret_paths.extend((w / 'experiment-sessions').rglob('*'))
    scan = secret_scan(secret_paths)
    checks['no_keys_in_owned_outputs_and_session_files'] = scan.get('checked') and scan.get('files_with_key') == 0
    # An interrupted provider stream is not a completed replayable response.
    # Keep missing usage visible rather than fabricating measured tokens.
    structure_checks = {k:v for k,v in checks.items() if k != 'all_provider_call_usage_observed'}
    result = {
        'arm': arm, 'sample': 'S30', 'n': len(agent),
        'types': dict(Counter(r['type'] for r in agent)),
        'document_count': sum(f.is_file() for f in (SOURCE / 'documents').rglob('*')),
        'checks': checks, 'all_checks_passed': all(checks.values()),
        'structure_checks_passed': all(structure_checks.values()),
        'errors': {'agent': sum(bool(r.get('err')) for r in agent), 'judge': judge_summary['errors']},
        'distinct_sessions': len(set(sessions)),
        'returned_document_counts': dict(sorted(Counter(map(len, [r['docs'] for r in agent])).items())),
        'agent_http_status': dict(Counter(str(c.get('http', 'none')) for c in actual)),
        'agent_qwen_usage': aggregated,
        'agent_call_errors': dict(Counter(c.get('error') for c in calls if c.get('error'))),
        'cache_missing_or_usage_mismatch': len(missing_cache),
        'interrupted_unreplayable_calls': len(interrupted),
        'unknown_usage_reserved_token_upper_bound': budget['unknown_reserved'],
        'judge_cache_missing': len(missing_judge_cache),
        'judge_provider_call_errors': sum(not c.get('cache_hit') and bool(c.get('err')) for c in judge_calls),
        'tracing': {
            'agent_actual_calls': len(actual),
            'agent_actual_succeeded': sum(bool(c.get('trace_ok')) for c in actual),
            'agent_actual_failed': sum(not c.get('trace_ok') for c in actual),
            'agent_extra_cache_replay_traces': sum(bool(c.get('trace_ok')) for c in cached),
            'judge': judge_timing['tracing'],
        },
        'secret_scan': scan,
        'input_sha256': {str(golden): sha(golden), str(sample.relative_to(LIB.parent.parent)): sha(sample), str(config.relative_to(LIB.parent.parent)): sha(config)},
        'raw_sha256': {f.name: sha(f) for f in [out / 's30.jsonl', out / 's30.judged.jsonl', out / 'agent-calls.jsonl']},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result['all_checks_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
