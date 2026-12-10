"""Read-only validation and summaries for the R3 300-question extension."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import datetime as dt
import json
import math
import os
from pathlib import Path
import statistics
import urllib.parse
import urllib.request

from g_rag_common import (
    DATASET, GEN_MODEL, JUDGE_MODEL, ROOT, USAGE_FIELDS, atomic_json, cache_key,
    canonical, gen_messages, judge_messages, gold_files, now, kst, read_jsonl,
    sha256_file, write_jsonl,
)
from judge import parse_verdict
from r3_all300 import (
    OUT, R0, S30, SPLIT_SIZE, available_rows, build_candidates, dependency_signature,
    obj, summarize_retrieval, verify_freeze,
)
from r3_eval import judge_summary, load_parsed
from r3_graph import KnowledgeGraph
from r3_validate import aggregate, secret_scan

PROXY_LOG = Path('/home/orca/work/qwen-usage/usage.jsonl')


def phase_events(split, timing):
    start = dt.datetime.fromisoformat(timing['start_kst'])
    end = dt.datetime.fromisoformat(timing['end_kst'])
    path = OUT / 'qwen.calls.jsonl'
    return [r for r in (read_jsonl(path) if path.exists() else [])
            if start <= dt.datetime.fromisoformat(r['at']) <= end]


def actual_proxy(timing):
    start = dt.datetime.fromisoformat(timing['start_kst'])
    end = dt.datetime.fromisoformat(timing['end_kst'])
    rows = [r for r in read_jsonl(PROXY_LOG) if r.get('caller') == 'exp:R3'
            and start <= dt.datetime.fromisoformat(r['started_at']) <= end]
    by = defaultdict(Counter)
    for r in rows:
        d = by[r['model']]
        d['calls'] += 1
        d['prompt_tokens'] += r.get('input_tokens') or 0
        d['completion_tokens'] += r.get('output_tokens') or 0
        d['missing_usage'] += r.get('input_tokens') is None or r.get('output_tokens') is None
    return {
        'rows': len(rows), 'outcomes': dict(Counter(r.get('outcome') for r in rows)),
        'by_model': {m: dict(v) for m, v in by.items()},
    }


def trace_readback(split, actual):
    path = OUT / 'trace.calls.jsonl'
    traces = [r for r in read_jsonl(path) if r['split'] == split] if path.exists() else []
    successes = [r for r in traces if r.get('ok')]
    key = os.environ.get('LANGSMITH_API_KEY')
    endpoint = os.environ.get('LANGSMITH_ENDPOINT',
                              'https://api.smith.langchain.com').rstrip('/')
    checked = []
    # Read a representative successful run per model and first/last phase
    # calls. Every real request's POST result is already in trace.calls.jsonl.
    pick = []
    for v in ('GEN-v1', 'JUDGE-v1'):
        xs = [r for r in successes if r['version'] == v]
        if xs:
            pick.append(xs[0])
            if xs[-1]['trace_run_id'] != xs[0]['trace_run_id']:
                pick.append(xs[-1])
    if key and pick:
        headers = {'x-api-key': key}
        with urllib.request.urlopen(urllib.request.Request(
                endpoint + '/sessions?' + urllib.parse.urlencode({'name': 'autorag-hackathon'}),
                headers=headers), timeout=30) as resp:
            sessions = json.load(resp)
        sid = next(r['id'] for r in sessions if r.get('name') == 'autorag-hackathon')
        for t in pick:
            with urllib.request.urlopen(urllib.request.Request(
                    endpoint + '/runs/' + t['trace_run_id'], headers=headers), timeout=30) as resp:
                r = json.load(resp)
            u = t.get('usage') or {}
            output = r.get('outputs') or {}
            meta = (r.get('extra') or {}).get('metadata') or {}
            checked.append(
                'R3' in (r.get('tags') or [])
                and r.get('session_id', sid) == sid
                and meta.get('split') == split
                and (r.get('inputs') or {}).get('input') == '[MASKED]'
                and (not u or (output.get('output') == '[MASKED]'
                    and output.get('usage_metadata', {}).get('total_tokens') == u.get('total_tokens')))
            )
    local_only = split == 'test' and (OUT / 'trace.policy.json').exists()
    return {
        'actual_calls': actual, 'local_masked_trace_records': len(traces),
        'remote_post_mode': 'disabled_after_monthly_limit' if local_only else 'attempted',
        'remote_post_attempts': 0 if local_only else len(traces),
        'trace_posts_succeeded': len(successes),
        'LangSmith_unregistered': actual - len(successes),
        'representative_runs_read_back': len(checked),
        'representative_runs_matching': sum(checked),
        'every_real_call_recorded_locally': len(traces) == actual,
        'every_trace_succeeded': len(successes) == actual,
        'readback_skipped_reason': ('no registered trace for this split; monthly trace limit'
                                   if not successes else None),
    }


def attach_reused_answer(split, rows, r0_judged_paths):
    if not r0_judged_paths:
        return None
    baseline_judged = {}
    for p in r0_judged_paths:
        if not p.is_file():
            continue
        for r in read_jsonl(p):
            if r['id'] in baseline_judged and baseline_judged[r['id']] != r:
                raise ValueError('conflicting R0 judged inputs')
            baseline_judged[r['id']] = r
    judged = []
    for r in rows:
        other = baseline_judged.get(r['id'])
        if other is None:
            continue
        if r.get('err'):
            # R0's 15:08 error rule clears failed Agent answers before scoring.
            # Preserve the actual raw answer for audit, but never credit it.
            if other.get('verdict') is not None or not other.get('judge_err'):
                raise ValueError(f'failed R0 answer was scored: {r["id"]}')
            judged.append({
                **r, 'verdict': None, 'reason': None, 'judge_usage': {},
                'judge_err': other.get('judge_err'),
                'judgement_source': 'R0 failed question, no credit',
            })
            continue
        if (other.get('answer') or '') != r['answer']:
            raise ValueError(f'R0 answer changed before judgement: {r["id"]}')
        judged.append({
            **r, **{k: other.get(k) for k in ('verdict', 'reason', 'judge_usage', 'judge_err')},
            'judgement_source': 'R0 JUDGE-v1 (unchanged answer)',
        })
    write_jsonl(OUT / f'{split}.agent-answer.judged.jsonl', judged)
    if judged:
        ret = summarize_retrieval(judged)
        js = judge_summary(judged)
        atomic_json(OUT / f'{split}.agent-answer.summary.json', ret)
        atomic_json(OUT / f'{split}.agent-answer.judge.summary.json', js)
        return {'n': len(judged), 'retrieval': ret, 'judgement': js,
                'R0_judged_input_files': [str(p) for p in r0_judged_paths if p.is_file()]}
    return {'n': 0}


def validate(split, r0_paths, judged_paths):
    if split == 'test':
        if (OUT / 'test.operational.policy.json').exists():
            from r3_all300_operations import verify_operational_freeze
            frozen = verify_operational_freeze()
        else:
            frozen = verify_freeze()
        marker = obj(OUT / 'test.run.started.json')
        assert marker['attempt'] == 1 and marker['freeze_sha256'] == sha256_file(OUT / 'config.freeze.json')
        assert dt.datetime.fromisoformat(marker['started_kst']) >= dt.datetime.fromisoformat(frozen['frozen_at_kst'])
    qs = read_jsonl(DATASET / f'golden-{split}.jsonl')
    ids = [q['id'] for q in qs]
    all_ids = set(ids)
    if split == 'test' and (OUT / 'test.operational.policy.json').exists():
        from r3_all300_operations import normalized_r0_rows
        r0 = normalized_r0_rows(r0_paths, all_ids)
    else:
        r0 = available_rows(r0_paths, all_ids)
    bundles = read_jsonl(OUT / f'{split}.progress.jsonl')
    by_id = {b['id']: b for b in bundles}
    generated = read_jsonl(OUT / f'{split}.generated.jsonl')
    judged = read_jsonl(OUT / f'{split}.judged.jsonl')
    retrieval = read_jsonl(OUT / f'{split}.retrieval.jsonl')
    candidates = read_jsonl(OUT / f'{split}.graph.jsonl')
    agent_answer = read_jsonl(OUT / f'{split}.agent-answer.jsonl')
    qmap = {q['id']: q for q in qs}
    expected = [i for i in ids if i in by_id]
    checks = {
        'fixed_split_ids_in_order': len(ids) == SPLIT_SIZE[split] and len(bundles) == len(by_id)
            and all([r['id'] for r in rs] == expected for rs in (
                generated, judged, retrieval, candidates, agent_answer)),
        'R0_final_inputs_unchanged': True, 'graph_and_rrf_recomputed': True,
        'gold_hit_and_need_recomputed': True, 'source_evidence_hashes_match': True,
        'GEN_v1_cache_and_response_match': True, 'JUDGE_v1_cache_and_verdict_match': True,
        'failed_answers_not_credited': True, 'unchanged_R0_answer': True,
        'single_retry_max': True,
    }
    graph = KnowledgeGraph(S30 / 'kt.rows.jsonl')
    paths = load_parsed()
    cache = ROOT / 'cache' / 'R3'
    for g, j, ret, c, a in zip(generated, judged, retrieval, candidates, agent_answer):
        i = g['id']
        q, b = qmap[i], by_id[i]
        parent = r0[i]
        checks['R0_final_inputs_unchanged'] &= b['r0_signature'] == dependency_signature(parent)
        exp, cand, chunks = build_candidates(q, parent, graph, paths)
        checks['graph_and_rrf_recomputed'] &= (
            c['agent_docs'] == cand['agent_docs']
            and c['projects'] == cand['projects']
            and c['ranked_rows'] == cand['ranked_rows']
            and c['graph_docs'] == cand['graph_docs'] and c['fused'] == cand['fused']
            and ret['docs'] == exp['docs'] == g['docs'] == j['docs'])
        checks['source_evidence_hashes_match'] &= ret['evidence'] == exp['evidence']
        gold = gold_files(q)
        checks['gold_hit_and_need_recomputed'] &= all(
            r['type'] == q['type'] and r['gold'] == gold and r['need'] == len(gold)
            and r['hit'] == len(set(gold) & set(r['docs'])) for r in (g, ret, j, a))
        checks['single_retry_max'] &= b.get('attempts', 1) in (1, 2)
        checks['unchanged_R0_answer'] &= a['answer'] == (parent.get('answer') or '')
        if g.get('answer') and not g['err']:
            key = cache_key(GEN_MODEL, 'GEN-v1', canonical(gen_messages(q['question'], chunks)))
            res = obj(cache / (key + '.json'))
            checks['GEN_v1_cache_and_response_match'] &= (
                res['response']['choices'][0]['message']['content'] == g['answer']
                and res['usage'] == g['usage'])
            if not j.get('judge_err'):
                key = cache_key(JUDGE_MODEL, 'JUDGE-v1', canonical(judge_messages(q, g['answer'])))
                res = obj(cache / (key + '.json'))
                verdict = parse_verdict(res['response']['choices'][0]['message']['content'])
                checks['JUDGE_v1_cache_and_verdict_match'] &= (
                    verdict['verdict'] == j['verdict'] and verdict['reason'] == j['reason']
                    and res['usage'] == j['judge_usage'])
        else:
            checks['failed_answers_not_credited'] &= j.get('verdict') is None
        if j.get('judge_err'):
            checks['failed_answers_not_credited'] &= j.get('verdict') is None
    state = obj(OUT / f'{split}.state.json')
    checks['state_and_counts_match'] = state['completed_n'] == len(judged) <= len(qs)
    checks['summaries_match_raw'] = (
        summarize_retrieval(retrieval) == obj(OUT / f'{split}.retrieval.summary.json')
        and summarize_retrieval(generated) == obj(OUT / f'{split}.summary.json')
        and judge_summary(judged) == obj(OUT / f'{split}.judge.summary.json'))
    timing = obj(OUT / f'{split}.genjudge.timing.json')
    events = phase_events(split, timing)
    actual = [r for r in events if not r.get('cache_hit')]
    usage = aggregate(events)
    checks['new_call_ledger_matches_phase_usage'] = usage == timing['usage']
    missing_cache = [r['cache_id'] for r in events
                     if not r.get('err') and not (cache / (r['cache_id'] + '.json')).is_file()]
    checks['completed_Qwen_responses_cached'] = not missing_cache
    proxy = actual_proxy(timing)
    proxy['matches_local_known_counts_and_tokens'] = all(
        proxy['by_model'].get(m, {}).get(k, 0) == u.get(k, 0)
        for m, u in usage.items() for k in ('calls', 'prompt_tokens', 'completion_tokens'))
    traces = trace_readback(split, len(actual))
    checks['all_actual_calls_local_trace_recorded'] = traces['every_real_call_recorded_locally']
    checks['representative_trace_readback'] = (
        traces['representative_runs_read_back'] == traces['representative_runs_matching'])
    scan = secret_scan(list(OUT.rglob('*')) + list(cache.rglob('*')))
    checks['no_keys_in_outputs_or_caches'] = scan['both_keys_present_for_check'] and not scan['files_with_key']
    a_result = attach_reused_answer(split, agent_answer, judged_paths)
    source = obj(OUT / f'{split}.summary.json')
    js = obj(OUT / f'{split}.judge.summary.json')
    configs = {str(p): sha256_file(p) for p in r0_paths if p.is_file()}
    result = {
        'arm': 'R3', 'split': split, 'sample_n': len(qs), 'measured_n': len(judged),
        'status': 'complete' if len(judged) == len(qs) else 'incomplete',
        'checks': checks, 'artifact_checks_passed': all(checks.values()),
        'metrics': {'hit_all': source['all_found'], 'hit_any': source['any_found'],
                    'with_evidence': source['with_evidence'], 'correct': js['correct'],
                    'partial': js['partial'], 'wrong': js['wrong'], 'judge_errors': js['errors'],
                    'graph_retrieval_ms_median': obj(OUT / f'{split}.retrieval.summary.json')['ms_median'],
                    'composed_answer_ms_median': source['ms_median'],
                    'incremental_ms_median': state['incremental_latency_median_ms'],
                    'R0_input_errors': state['R0_input_errors'],
                    'failed_questions': state['failed_questions'],
                    'retried_questions': state['retried_questions']},
        'usage': {'logical_response_tokens': state['logical_response_tokens'],
                  'new_actual_usage': usage, 'reused_S30_questions': state['reused_S30_questions'],
                  'new_call_errors': sum(bool(r.get('err')) for r in actual),
                  'missing_usage_calls': sum(not r.get('usage') for r in actual)},
        'proxy': proxy, 'tracing': traces, 'secret_scan': scan,
        'R0_inputs_sha256': configs,
        'raw_sha256': {name: sha256_file(OUT / f'{split}.{name}.jsonl') for name in (
            'generated', 'judged', 'retrieval', 'graph', 'progress')},
        'agent_answer_reuse': a_result,
        'resources_before': (OUT / f'{split}.resources.before.txt').read_text(),
        'timing': timing, 'reason': state['status'],
        'concurrency': state['concurrency_waves'],
    }
    atomic_json(OUT / f'{split}.validation.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['artifact_checks_passed'] else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument('split', choices=('dev', 'test'))
    p.add_argument('--r0', type=Path, nargs='+', required=True)
    p.add_argument('--r0-judged', type=Path, nargs='*', default=[])
    args = p.parse_args()
    return validate(args.split, args.r0, args.r0_judged)


if __name__ == '__main__':
    raise SystemExit(main())
