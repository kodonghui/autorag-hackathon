"""Check optional in-Agent KG tool experiment without changing Agent results."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics

from g_rag_common import (
    DATASET, JUDGE_MODEL, ROOT, USAGE_FIELDS, atomic_json, cache_key, canonical,
    gold_files, judge_messages, questions, read_jsonl, sha256_file,
)
from judge import parse_verdict
from r3_eval import OUT as PRIMARY, SAMPLE, judge_summary
from r3_graph import KnowledgeGraph
from r3_validate import aggregate, obj, proxy_rows, proxy_summary, secret_scan, trace_verify

OUT = ROOT / 'results' / 'R3-tool'


def agent_usage(calls):
    return aggregate([c for c in calls if c.get('cache_hit') or c.get('api_called')])


def equal_usage(a, b):
    return all(a.get(m, {}).get(k, 0) == b.get(m, {}).get(k, 0)
               for m in a.keys() | b.keys() for k in USAGE_FIELDS)


def main():
    out = OUT
    qs = questions(SAMPLE)
    ids = [q['id'] for q in qs]
    rows = read_jsonl(out / 's30.jsonl')
    judged = read_jsonl(out / 's30.judged.jsonl')
    by_id = {r['id']: r for r in rows}
    judged_by_id = {r['id']: r for r in judged}
    calls = read_jsonl(out / 'agent-calls.jsonl')
    real = [c for c in calls if c.get('api_called')]
    judge_calls = read_jsonl(out / 'qwen.calls.jsonl') if (out / 'qwen.calls.jsonl').exists() else []
    kg = read_jsonl(out / 'kg.calls.jsonl') if (out / 'kg.calls.jsonl').exists() else []
    graph = KnowledgeGraph(PRIMARY / 'kt.rows.jsonl')
    cache = ROOT / 'cache' / 'R3-tool'
    usage = obj(out / 'usage.json')
    local_agent_usage = obj(out / 'agent-usage.json')
    budget = obj(out / 'agent-budget.json')
    offset = obj(out / 'budget-offset.json')
    budget_snapshot = budget['spent'] + budget['unknown_reserved'] + sum(budget['inflight'].values())
    summary = obj(out / 's30.summary.json')
    judge_s = obj(out / 's30.judge.summary.json')
    calls_by_q = defaultdict(list)
    for c in calls:
        calls_by_q[c['question_id']].append(c)

    checks = {
        'fixed_S30_ids_in_order': len(ids) == 30 and [r['id'] for r in rows] == ids
                                  and [r['id'] for r in judged] == ids,
        'gold_type_and_hit': True, 'top5_agent_returned_sources': True,
        'question_usage_matches_ledger': True,
        'agent_usage_matches_ledger': equal_usage(local_agent_usage, agent_usage(calls)),
        'judge_cache_matches_fixed_prompt': True,
        'judge_summary_matches_raw': judge_s == judge_summary(judged),
        'search_summary_matches_raw': (
            summary['questions'] == len(rows)
            and summary['all_found'] == sum(r['need'] > 0 and r['hit'] == r['need'] for r in rows)
            and summary['any_found'] == sum(r['hit'] > 0 for r in rows)
            and summary['ms_median'] == statistics.median(r['ms'] for r in rows)),
        'kg_calls_return_valid_rows_and_sources': True,
        'kg_call_ids_found_in_agent_responses': True,
    }
    missing_cache, incomplete = [], []
    for c in calls:
        if not (c.get('api_called') or c.get('cache_hit')):
            continue
        p = cache / (c['cache_key'] + '.json')
        if not p.is_file():
            missing_cache.append({'question_id': c['question_id'], 'call_id': c['call_id']})
            if c.get('api_called') and c.get('http') is None:
                incomplete.append(c['call_id'])
            continue
        if obj(p).get('usage') != c.get('usage'):
            missing_cache.append({'question_id': c['question_id'], 'call_id': c['call_id']})
    # Calls interrupted before a response are reported separately, not treated
    # as having been cached or as zero-token successful calls.
    checks['all_completed_agent_responses_cached'] = all(
        c['call_id'] in incomplete for c in missing_cache)
    checks['combined_usage_matches_agent_plus_judge'] = all(
        usage.get(m, {}).get(k, 0)
        == local_agent_usage.get(m, {}).get(k, 0) + aggregate(judge_calls).get(m, {}).get(k, 0)
        for m in usage for k in USAGE_FIELDS)

    for q in qs:
        r = by_id[q['id']]
        j = judged_by_id[q['id']]
        checks['gold_type_and_hit'] &= (
            r['type'] == q['type'] and set(r['gold']) == set(gold_files(q))
            and r['need'] == len(r['gold']) and r['hit'] == len(set(r['gold']) & set(r['docs'])))
        checks['top5_agent_returned_sources'] &= (
            len(r['docs']) <= 5 and all((DATASET / d).is_file() for d in r['docs'])
            and r['docs'] == [x['source'] for x in r.get('results', [])])
        # A timeout can interrupt usage bookkeeping; the call ledger remains
        # the authoritative per-call record and is checked above.
        if not r.get('err'):
            checks['question_usage_matches_ledger'] &= equal_usage(
                r['usage'], agent_usage(calls_by_q[q['id']]))
        if r.get('answer'):
            key = cache_key(JUDGE_MODEL, 'JUDGE-v1', canonical(judge_messages(q, r['answer'])))
            c = obj(cache / (key + '.json'))
            verdict = parse_verdict(c['response']['choices'][0]['message']['content'])
            checks['judge_cache_matches_fixed_prompt'] &= (
                c['usage'] == j['judge_usage'] and verdict['verdict'] == j['verdict']
                and verdict['reason'] == j['reason'])
        else:
            checks['judge_cache_matches_fixed_prompt'] &= (
                j.get('judge_err') == 'missing model answer' and j.get('verdict') is None)

    for c in kg:
        if not c.get('ok'):
            continue
        projects = set(c['projects'])
        eligible = [r for r in graph.rows.values() if r['project'] in projects]
        checks['kg_calls_return_valid_rows_and_sources'] &= (
            c['matched_rows'] == len(eligible)
            and all(graph.rows[i]['project'] in projects for i in c['row_ids'])
            and len(c['row_ids']) <= 12 and len(c['source_documents']) <= 12
            and set(c['source_documents']) <= {r['source'] for r in eligible})
        # The tool's invocation ID must come from an actual Agent Qwen
        # response, not a separate test of the Python lookup.
        bodies = []
        for call in calls_by_q[c['question_id']]:
            p = cache / (call['cache_key'] + '.json')
            if p.is_file():
                bodies.append(obj(p).get('body', ''))
        checks['kg_call_ids_found_in_agent_responses'] &= any(
            c['tool_call_id'] in body and 'kg_lookup' in body for body in bodies)

    expected_spent = (offset['primary_R3_tokens'] + offset['reserved_for_R3_tool_judge']
                      + sum(x['total_tokens'] for x in local_agent_usage.values()))
    actual_combined = offset['primary_R3_tokens'] + sum(x['total_tokens'] for x in usage.values())
    checks['budget_guard_and_combined_known_tokens_below_cap'] = (
        budget['spent'] == expected_spent and budget_snapshot <= 3_000_000
        and actual_combined < 3_000_000)
    proxy = proxy_summary(out, usage)
    p_rows = proxy_rows(out)
    proxy['outcomes'] = dict(Counter(r.get('outcome', 'unknown') for r in p_rows))
    proxy['missing_usage_rows'] = sum(r.get('input_tokens') is None or r.get('output_tokens') is None
                                      for r in p_rows)
    atomic_json(out / 'proxy-verification.json', proxy)

    trace = trace_verify(out, judge_calls, arm='R3-tool', agent_calls=calls)
    checks['completed_agent_trace_posts_match_readback'] = (
        trace['agent']['representative_runs_read_back'] == trace['agent']['representative_runs_matching'])
    checks['judge_trace_readback'] = all(p['all_match'] for p in trace['chat_phases'].values())
    atomic_json(out / 'trace-verification.json', trace)
    scans = list(out.rglob('*')) + list(cache.rglob('*'))
    for name in ('R3-tool', 'R3-tool-b'):
        scans += list((ROOT / 'ws' / name / 'experiment-sessions').rglob('*'))
    scan = secret_scan(scans)
    checks['no_keys_in_outputs_caches_or_sessions'] = (
        scan['both_keys_present_for_check'] and scan['files_with_key'] == 0)

    kg_ids = sorted({c['question_id'] for c in kg if c.get('ok')})
    tool_summary = {
        'calls': len(kg), 'successful_calls': sum(bool(c.get('ok')) for c in kg),
        'questions_with_successful_lookup': kg_ids,
        'questions_with_lookup_and_final_answer': [i for i in kg_ids if by_id[i].get('answer')],
        'questions_with_lookup_and_agent_error': [i for i in kg_ids if by_id[i].get('err')],
        'kg_tool_latency_ms_median': statistics.median(c['ms'] for c in kg) if kg else None,
        'judgements_for_called_questions': {i: judged_by_id[i].get('verdict') for i in kg_ids},
        'n': len(rows), 'input_kt_sha256': sha256_file(PRIMARY / 'kt.rows.jsonl'),
    }
    atomic_json(out / 'kg.summary.json', tool_summary)
    timing = {
        'start_kst': (out / 'start.kst').read_text().strip(),
        'agent_end_kst': (out / 'agent.end.kst').read_text().strip(),
        'end_kst': (out / 'end.kst').read_text().strip(),
        'agent_wall_seconds': float((out / 'agent.end.epoch').read_text()) - float((out / 'start.epoch').read_text()),
        'total_wall_seconds': float((out / 'end.epoch').read_text()) - float((out / 'start.epoch').read_text()),
        'agent_latency_ms_median': summary['ms_median'],
    }
    atomic_json(out / 'timing.json', timing)
    result = {
        'sample': 'S30', 'n': len(rows), 'checks': checks,
        'artifact_checks_passed': all(checks.values()),
        'execution_errors': {
            'agent': [{'id': r['id'], 'err': r['err'], 'has_answer': bool(r.get('answer'))}
                      for r in rows if r.get('err')],
            'judge': [r['id'] for r in judged if r.get('judge_err')],
            'actual_agent_calls_without_usage': sum(c.get('usage') is None for c in real),
            'actual_agent_calls_without_trace': sum(not c.get('trace_ok') for c in real),
            'agent_call_errors': dict(Counter(c.get('error') for c in real if c.get('error'))),
        },
        'missing_agent_cache_responses': missing_cache,
        'incomplete_agent_calls': incomplete,
        'proxy_matches_local_known_usage': proxy['matches_local_actual_usage'],
        'budget_offset': offset, 'budget_snapshot': budget,
        'combined_R3_known_tokens': actual_combined,
        'secret_scan': scan,
        'raw_sha256': {name: sha256_file(out / name) for name in (
            's30.jsonl', 's30.judged.jsonl', 'agent-calls.jsonl', 'qwen.calls.jsonl',
            *(['kg.calls.jsonl'] if kg else []))},
    }
    atomic_json(out / 'validation.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['artifact_checks_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
