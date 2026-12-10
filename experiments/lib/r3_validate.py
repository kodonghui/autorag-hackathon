"""Validate R3's frozen sample, graph/RRF, source text, caches and usage.

Also reconciles the loopback proxy and reads the masked LangSmith runs back.
No golden answer or evidence enters the graph ranking.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import datetime as dt
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import statistics
import urllib.parse
import urllib.request

from g_rag_common import (
    GEN_MODEL, JUDGE_MODEL, ROOT, USAGE_FIELDS, atomic_json, cache_key, canonical,
    gen_messages, gold_files, judge_messages, questions, read_jsonl, sha256_file,
)
from judge import parse_verdict
from pii_mask import mask_obj
from r3_eval import OUT, R0, SAMPLE, by_id, load_parsed, judge_summary

PROXY_LOG = Path('/home/orca/work/qwen-usage/usage.jsonl')


def obj(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def aggregate(calls):
    out = defaultdict(Counter)
    for c in calls:
        d = out[c['model']]
        if c['cache_hit']:
            d['cached_hits'] += 1
        else:
            d['calls'] += 1
            for f in USAGE_FIELDS[2:]:
                d[f] += (c.get('usage') or {}).get(f, 0)
    return {m: {f: d[f] for f in USAGE_FIELDS} for m, d in out.items()}


def secret_scan(paths):
    values = [os.environ[k].encode() for k in ('QWEN_API_KEY', 'LANGSMITH_API_KEY')
              if os.environ.get(k)]
    n = matches = 0
    for p in paths:
        if p.is_file():
            data = p.read_bytes()
            n += 1
            matches += any(secret in data for secret in values)
    return {'both_keys_present_for_check': len(values) == 2,
            'files_checked': n, 'files_with_key': matches}


def proxy_rows(out):
    start = float((out / 'start.epoch').read_text())
    end = float((out / 'end.epoch').read_text())
    return [r for r in read_jsonl(PROXY_LOG)
            if r.get('caller') == 'exp:R3'
            and start <= dt.datetime.fromisoformat(r['started_at']).timestamp() <= end]


def proxy_summary(out, expected):
    rows = proxy_rows(out)
    measured = defaultdict(Counter)
    for row in rows:
        measured[row['model']]['calls'] += 1
        measured[row['model']]['prompt_tokens'] += row.get('input_tokens') or 0
        measured[row['model']]['completion_tokens'] += row.get('output_tokens') or 0
    summed = {m: dict(d) for m, d in measured.items()}
    matches = set(summed) == set(expected) and all(
        summed[m][f] == expected[m][f]
        for m in expected for f in ('calls', 'prompt_tokens', 'completion_tokens'))
    return {'caller': 'exp:R3', 'source': str(PROXY_LOG), 'calls': len(rows),
            'http_status': dict(Counter(str(r.get('http_status')) for r in rows)),
            'all_success': all(r.get('outcome') == 'success' for r in rows),
            'usage': summed, 'matches_local_actual_usage': matches}


def trace_verify(out, calls, arm='R3', agent_calls=None):
    key = os.environ['LANGSMITH_API_KEY']
    endpoint = os.environ.get('LANGSMITH_ENDPOINT',
                              'https://api.smith.langchain.com').rstrip('/')
    headers = {'x-api-key': key, 'Content-Type': 'application/json'}

    def req(path, body=None):
        request = urllib.request.Request(endpoint + path, headers=headers,
            data=json.dumps(body).encode() if body is not None else None)
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    sessions = req('/sessions?' + urllib.parse.urlencode({'name': 'autorag-hackathon'}))
    session = next(s['id'] for s in sessions if s.get('name') == 'autorag-hackathon')
    start = dt.datetime.fromtimestamp(float((out / 'start.epoch').read_text()),
                                      dt.timezone.utc).isoformat()
    result = {'project': 'autorag-hackathon', 'project_verified': True,
              'arm': arm, 'chat_phases': {}}
    tags = {'R3'} if arm == 'R3' else {'R3', arm}
    for ver in sorted({c['version'] for c in calls}):
        # PII regexes can also match long numeric substrings in hexadecimal
        # hashes. Reapply the exact outbound mask before comparing cache IDs.
        expected = {mask_obj(c['cache_id']): c for c in calls if c['version'] == ver and not c['cache_hit']}
        body = {'session': [session], 'start_time': start, 'limit': 100,
                'filter': f'and(has(tags, "{arm}"), eq(name, "{ver}"))'}
        runs = req('/runs/query', body).get('runs', [])
        # Cache hashes link actual provider calls to the masked trace metadata.
        matches = {}
        for run in runs:
            metadata = (run.get('extra') or {}).get('metadata') or {}
            cache_id = metadata.get('cache_id')
            if metadata.get('arm') != arm or cache_id not in expected:
                continue
            matches[cache_id] = run
        checks = []
        for cache_id, run in matches.items():
            c = expected[cache_id]
            usage = (run.get('outputs') or {}).get('usage_metadata') or {}
            u = c.get('usage') or {}
            checks.append(
                set(run.get('tags') or []) == tags
                and (run.get('inputs') or {}).get('input') == '[MASKED]'
                and (run.get('outputs') or {}).get('output') == '[MASKED]'
                and usage == {'input_tokens': u.get('prompt_tokens', 0),
                              'output_tokens': u.get('completion_tokens', 0),
                              'total_tokens': u.get('total_tokens', 0)})
        result['chat_phases'][ver] = {
            'expected_actual_calls': len(expected), 'runs_read_back': len(matches),
            'tags_masking_usage_match': sum(checks),
            'all_match': len(matches) == len(expected) and all(checks),
        }
    if agent_calls is not None:
        # The common Agent runner already records trace IDs per real request;
        # read a bounded representative sample rather than issuing hundreds of
        # additional LangSmith GETs. The complete success count is from its log.
        real = [c for c in agent_calls if c.get('api_called')]
        traceable = [c for c in real if c.get('trace_run_id')]
        examined = [traceable[0], traceable[-1]] if len(traceable) >= 2 else traceable
        received = []
        for c in examined:
            if not c.get('trace_run_id'):
                received.append(False)
                continue
            r = req('/runs/' + c['trace_run_id'])
            received.append(set(r.get('tags') or []) == tags
                and (r.get('inputs') or {}).get('text') == '[본문 전체 마스킹]'
                and (r.get('outputs') or {}).get('text') == '[본문 전체 마스킹]'
                and (r.get('outputs') or {}).get('usage_metadata', {}).get('total_tokens')
                    == (c.get('usage') or {}).get('total_tokens'))
        result['agent'] = {
            'actual_calls': len(real),
            'successful_trace_posts': sum(bool(c.get('trace_ok')) for c in real),
            'representative_runs_read_back': len(examined),
            'representative_runs_matching': sum(received),
            'all_posts_succeeded': all(c.get('trace_ok') for c in real),
        }
    return result


def independent_ranking(question, table):
    """Direct table scan and rational RRF check, independent of graph traversal."""
    def tokens(s):
        a = {('word', x.lower()) for x in re.findall(r'[^\W_]+', s)}
        b = {('bigram', x[i:i+2]) for x in re.findall(r'[가-힣]+', s)
             for i in range(len(x)-1)}
        return a | b
    explicit = list(dict.fromkeys(re.findall(r'PJ-\d{3}', question)))
    qtext = re.sub(r'PJ-\d{3}', ' ', question)
    value_projects = defaultdict(set)
    values = set()
    for r in table:
        v = r['value']
        if len(v) >= 2 and v in qtext:
            value_projects[r['project']].add(v)
            values.add(v)
    known = {r['project'] for r in table}
    value_order = sorted(value_projects, key=lambda p: (
        -len(value_projects[p]), -sum(map(len, value_projects[p])), p))
    projects = list(dict.fromkeys([p for p in explicit if p in known] + value_order))[:3]
    qterms = tokens(question)
    rows = []
    for i, r in enumerate(table, 1):
        if r['project'] not in projects:
            continue
        src = r['source'].lstrip('/')
        if not src.startswith('documents/'):
            src = 'documents/' + src
        overlap = len(tokens(r['item']) & qterms)
        date_number = int(r['date'].replace('-', '')) if r['date'] else 0
        rank = (-overlap, -date_number, src, r['item'], r['value'], i)
        rows.append((rank, {'row_id': i, 'item_overlap': overlap, 'date': r['date'], 'source': src}))
    ordered = [r for _, r in sorted(rows)]
    return ({'projects': explicit, 'values': sorted(values, key=lambda v: (-len(v), v))},
            projects, ordered, list(dict.fromkeys(r['source'] for r in ordered)))


def main():
    out = OUT
    qs = questions(SAMPLE)
    ids = [q['id'] for q in qs]
    candidates = read_jsonl(out / 's30.graph.jsonl')
    rows = read_jsonl(out / 's30.jsonl')
    judged = read_jsonl(out / 's30.judged.jsonl')
    a = read_jsonl(out / 's30.agent-answer.jsonl')
    aj = read_jsonl(out / 's30.agent-answer.judged.jsonl')
    baseline = by_id(R0 / 's30.jsonl')
    baseline_j = by_id(R0 / 's30.judged.jsonl')
    table = read_jsonl(out / 'kt.rows.jsonl')
    inputs = obj(out / 'inputs.json')
    paths = load_parsed()
    cache = ROOT / 'cache' / 'R3'
    events = read_jsonl(out / 'qwen.calls.jsonl')
    event_map = {(c['version'], c['cache_id']): c for c in events}
    checks = {
        'fixed_S30_exact_order': len(ids) == 30 and all(
            [r['id'] for r in group] == ids for group in (candidates, rows, judged, a, aj)),
        'kt_snapshot_sha256': sha256_file(out / 'kt.rows.jsonl') == inputs['knowledge_table']['sha256']
            == sha256_file(inputs['knowledge_table']['source']),
        'graph_entity_and_row_order': True, 'rrf_math_and_top5': True,
        'gold_type_hit_and_need': True, 'parsed_source_content': True,
        'generation_cache_matches_fixed_prompt_and_answer': True,
        'judge_cache_matches_fixed_prompt_and_verdict': True,
        'answer_reuse_and_judgement_match_R0': True,
        'latency_composition': True,
        'no_generation_or_judge_errors': all(not r['err'] and not j['judge_err']
                                               for r, j in zip(rows, judged)),
    }
    measured_usage = obj(out / 'usage.json')

    for q, cand, row, jrow, ar, ajr in zip(qs, candidates, rows, judged, a, aj):
        qid = q['id']
        orig = baseline[qid]
        ents, projs, ranked, docs = independent_ranking(q['question'], table)
        checks['graph_entity_and_row_order'] &= (
            cand['agent_docs'] == orig['docs'] and cand['entities'] == ents
            and cand['projects'] == projs and cand['ranked_rows'] == ranked
            and cand['graph_docs'] == docs)
        a_rank = {d: i for i, d in enumerate(orig['docs'], 1)}
        g_rank = {d: i for i, d in enumerate(docs, 1)}
        scores = {d: sum((Fraction(1, 60 + n) for n in (a_rank.get(d), g_rank.get(d))
                         if n is not None), Fraction(0)) for d in a_rank.keys() | g_rank.keys()}
        expected_order = sorted(scores, key=lambda d: (
            -scores[d], a_rank.get(d, math.inf), g_rank.get(d, math.inf), d))
        checks['rrf_math_and_top5'] &= (
            [f['doc'] for f in cand['fused']] == expected_order
            and all(math.isclose(f['score'], float(scores[f['doc']]), abs_tol=1e-15)
                    and f['agent_rank'] == a_rank.get(f['doc'])
                    and f['graph_rank'] == g_rank.get(f['doc']) for f in cand['fused'])
            and cand['docs'] == row['docs'] == ar['docs'] == expected_order[:5]
            and len(row['docs']) == 5)
        gold = gold_files(q)
        checks['gold_type_hit_and_need'] &= all(
            r['type'] == q['type'] and r['gold'] == gold and r['need'] == len(gold)
            and r['hit'] == len(set(gold) & set(r['docs'])) for r in (row, jrow, ar, ajr))
        chunks = []
        for doc in row['docs']:
            path = paths[doc]
            content = path.read_text(encoding='utf-8')
            meta = inputs['selected_parsed_documents'][doc]
            checks['parsed_source_content'] &= (
                path.suffix == '.md' and sha256_file(path) == meta['sha256']
                and len(content) == meta['chars'] and bool(content.strip()))
            chunks.append({'doc': doc, 'text': content})
        for model, ver, messages, usage, answer in (
            (GEN_MODEL, 'GEN-v1', gen_messages(q['question'], chunks), row['usage'], row['answer']),
            (JUDGE_MODEL, 'JUDGE-v1', judge_messages(q, row['answer']), jrow['judge_usage'], None),
        ):
            key = cache_key(model, ver, canonical(messages))
            c = obj(cache / (key + '.json'))
            raw = c['response']['choices'][0]['message']['content']
            common = (c['model'] == model and c['prompt_version'] == ver
                      and c['usage'] == usage and c['response']['usage'] == usage
                      and event_map[(ver, key)]['usage'] == usage)
            if ver == 'GEN-v1':
                checks['generation_cache_matches_fixed_prompt_and_answer'] &= common and raw == answer
            else:
                verdict = parse_verdict(raw)
                checks['judge_cache_matches_fixed_prompt_and_verdict'] &= (
                    common and verdict['verdict'] == jrow['verdict']
                    and verdict['reason'] == jrow['reason'])
        bj = baseline_j[qid]
        checks['answer_reuse_and_judgement_match_R0'] &= (
            ar['answer'] == orig['answer'] == bj['answer'] == ajr['answer']
            and all(ajr[k] == bj[k] for k in ('verdict', 'reason', 'judge_usage', 'judge_err'))
            and ar['usage'] == {} and ar['err'] == orig['err'])
        checks['latency_composition'] &= (
            math.isclose(row['ms'], orig['ms'] + row['incremental_ms'])
            and math.isclose(row['incremental_ms'], row['graph_ms'] + row['generation_ms'])
            and row['r0_ms'] == orig['ms'] and row['r0_err'] == orig['err']
            and math.isclose(ar['ms'], orig['ms'] + ar['graph_ms']))

    checks['call_ledger_and_token_cap'] = (
        aggregate(events) == measured_usage and len(events) == 60
        and all(not e['cache_hit'] and not e['err'] for e in events)
        and sum(v['total_tokens'] for v in measured_usage.values()) < 3_000_000)
    checks['summaries_match_raw'] = (
        judge_summary(judged) == obj(out / 's30.judge.summary.json')
        and judge_summary(aj) == obj(out / 's30.agent-answer.judge.summary.json')
        and all(obj(out / name)['ms_median'] == statistics.median(r['ms'] for r in data)
                for name, data in (('s30.summary.json', rows), ('s30.agent-answer.summary.json', a)))
        and obj(out / 's30.summary.json')['all_found'] == sum(r['need'] > 0 and r['hit'] == r['need'] for r in rows)
        and obj(out / 's30.summary.json')['any_found'] == sum(r['hit'] > 0 for r in rows))
    proxy = proxy_summary(out, measured_usage)
    checks['proxy_matches_all_calls'] = proxy['matches_local_actual_usage'] and proxy['all_success']
    atomic_json(out / 'proxy-verification.json', proxy)
    trace = trace_verify(out, events)
    checks['trace_readback_all_actual_calls'] = all(
        p['all_match'] for p in trace['chat_phases'].values())
    atomic_json(out / 'trace-verification.json', trace)
    scan = secret_scan(list(out.rglob('*')) + list(cache.rglob('*')))
    checks['no_keys_in_outputs_or_caches'] = scan['both_keys_present_for_check'] and not scan['files_with_key']

    latency = {k: statistics.median(r[k] for r in rows)
               for k in ('r0_ms', 'graph_ms', 'generation_ms', 'incremental_ms', 'ms')}
    timing = {'start_kst': (out / 'start.kst').read_text().strip(),
              'end_kst': (out / 'end.kst').read_text().strip(),
              'wall_seconds': float((out / 'end.epoch').read_text())
                            - float((out / 'start.epoch').read_text()),
              'latency_ms_median': latency,
              'agent_answer_ms_median': statistics.median(r['ms'] for r in a)}
    atomic_json(out / 'timing.json', timing)
    validation = {'sample': 'S30', 'n': len(rows), 'checks': checks,
                  'all_checks_passed': all(checks.values()), 'secret_scan': scan,
                  'raw_sha256': {name: sha256_file(out / name) for name in (
                      's30.jsonl', 's30.judged.jsonl', 's30.graph.jsonl', 'qwen.calls.jsonl',
                      's30.agent-answer.jsonl', 's30.agent-answer.judged.jsonl')}}
    atomic_json(out / 'validation.json', validation)
    print(json.dumps(validation, ensure_ascii=False, indent=2))
    return 0 if validation['all_checks_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
