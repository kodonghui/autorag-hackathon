"""Paired correctness statistics and observed list-price estimates for R3.

G2 is the common accuracy baseline; R0 is R3's matched control. Failed model
outputs are not counted as correct. Costs distinguish the additional R3 calls
from the full R0-Agent + R3 path, and never double-bill reused local caches.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal
import json
import math
from pathlib import Path
import sys

from g_rag_common import ROOT, GEN_MODEL, JUDGE_MODEL, atomic_json, read_jsonl, sha256_file
from r3_all300 import OUT, R0, S30
from r3_all300_validate import phase_events

ALL = ROOT / 'results' / 'ALL300'
PRICE_PATH = Path('/home/orca/work/qwen-usage/prices.json')


def obj(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def rows(path):
    return read_jsonl(path) if Path(path).exists() else []


def correct(row):
    return row.get('verdict') == 'correct' and not row.get('err') and not row.get('judge_err')


def wilson(k, n):
    if not n:
        return None
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0, center - half), min(1, center + half)]


def paired(x, y):
    a = {r['id']: correct(r) for r in x}
    b = {r['id']: correct(r) for r in y}
    common = a.keys() & b.keys()
    if not common:
        return None
    up = sum(a[i] and not b[i] for i in common)
    down = sum(b[i] and not a[i] for i in common)
    d = up + down
    p = min(1, 2 * sum(math.comb(d, k) for k in range(min(up, down) + 1)) / 2 ** d) if d else 1.0
    return {
        'paired_n': len(common), 'R3_correct_baseline_not': up, 'baseline_correct_R3_not': down,
        'R3_correct': sum(a[i] for i in common), 'baseline_correct': sum(b[i] for i in common),
        'delta_pp': 100 * (up - down) / len(common), 'p_exact': p,
        'method': 'paired exact two-sided McNemar, unadjusted',
    }


def cost(model, usage, prices):
    if not usage or usage.get('prompt_tokens') is None or usage.get('completion_tokens') is None:
        return None
    info = prices['models'].get(prices.get('aliases', {}).get(model, model))
    if not info:
        return None
    p, c = usage['prompt_tokens'], usage['completion_tokens']
    tier = next((t for t in info['tiers'] if t['max_input'] is None or p <= t['max_input']), None)
    if not tier:
        return None
    return (Decimal(p) * Decimal(tier['input']) + Decimal(c) * Decimal(tier['output'])) / Decimal(prices['unit_tokens'])


def cost_summary(events, n, prices):
    by_model = defaultdict(list)
    for e in events:
        by_model[e['model']].append(cost(e['model'], e.get('usage'), prices))
    out = {}
    for model, values in by_model.items():
        known = sum((v for v in values if v is not None), Decimal(0))
        out[model] = {'actual_calls': len(values),
                      'unknown_price_or_usage_calls': sum(v is None for v in values),
                      'known_list_usd': float(known)}
    known = sum((v for e in events if (v := cost(e['model'], e.get('usage'), prices)) is not None),
                Decimal(0))
    return {
        'actual_calls': len(events),
        'unknown_price_or_usage_calls': sum(v['unknown_price_or_usage_calls'] for v in out.values()),
        'known_list_usd': float(known),
        'known_list_usd_per_question': float(known / n) if n else None,
        'by_model': out,
    }


def r3_events(split):
    timing = obj(OUT / f'{split}.genjudge.timing.json')
    events = phase_events(split, timing)
    actual = [e for e in events if not e.get('cache_hit')]
    history = []
    if split == 'dev':
        prior = [e for e in rows(S30 / 'qwen.calls.jsonl') if not e.get('cache_hit')]
        # All 30 S30 outcomes are represented by either an exact reused row
        # or a cache replay in dev. Verify the total response usage before
        # attributing the old calls to the full dev set.
        state = obj(OUT / 'dev.state.json')
        represented = state['reused_S30_questions'] * 2
        old_ids = {e['cache_id'] for e in prior}
        replayed = {e['cache_id'] for e in events if e.get('cache_hit')} & old_ids
        if represented + len(replayed) == len(prior):
            history = prior
        else:
            # Do not invent historical attribution when a different input
            # was used. In this case the new-call cost remains exact.
            raise ValueError('S30 cost attribution does not match reused dev responses')
    return actual, history


def r0_agent_events(split, ids):
    path = ALL / 'R0' / 'agent-calls.jsonl'
    actual = [c for c in rows(path) if c.get('api_called') and c['question_id'] in ids]
    history = []
    if split == 'dev':
        old = {r['id']: r for r in rows(R0 / 's30.jsonl') if not r.get('err')}
        latest = {r['id']: r for r in rows(ALL / 'R0' / 'dev.agent.jsonl')}
        seed_ids = {i for i in ids if i in old and latest.get(i) == old[i]}
        history = [c for c in rows(R0 / 'agent-calls.jsonl')
                   if c.get('api_called') and c['question_id'] in seed_ids]
    return actual + history


def stats(split):
    if split == 'test' and not (OUT / 'test.run.started.json').is_file():
        raise ValueError('test has not been run')
    validation = obj(OUT / f'{split}.validation.json')
    judged = rows(OUT / f'{split}.judged.jsonl')
    retrieval = rows(OUT / f'{split}.retrieval.jsonl')
    n = len(judged)
    ids = {r['id'] for r in judged}
    k = sum(correct(r) for r in judged)
    ev = [r for r in retrieval if r['need'] > 0]
    all_hit = sum(r['hit'] == r['need'] and not r.get('err') for r in ev)
    any_hit = sum(r['hit'] > 0 and not r.get('err') for r in ev)
    baseline_paths = {
        'R0': ALL / 'R0' / f'{split}.agent.judged.jsonl',
        'G2': ALL / 'G2' / f'{split}.judged.jsonl',
    }
    pair = {m: paired(judged, rows(path)) for m, path in baseline_paths.items()}
    actual, historical = r3_events(split)
    r3 = historical + actual
    r0 = r0_agent_events(split, ids)
    prices = obj(PRICE_PATH)
    result = {
        'arm': 'R3', 'split': split, 'n': n, 'target_n': validation['sample_n'],
        'n_with_evidence': len(ev), 'correct': k, 'correct_rate': k / n if n else None,
        'wilson95': wilson(k, n), 'hit_all': all_hit, 'hit_all_wilson95': wilson(all_hit, len(ev)),
        'hit_any': any_hit, 'hit_any_wilson95': wilson(any_hit, len(ev)),
        'paired_accuracy': pair,
        'cost_new_calls': cost_summary(actual, n, prices),
        'cost_with_seed_S30': cost_summary(r3, n, prices),
        'R3_generator_only_cost': cost_summary([e for e in r3 if e['model'] == GEN_MODEL], n, prices),
        'R3_judge_evaluation_cost': cost_summary([e for e in r3 if e['model'] == JUDGE_MODEL], n, prices),
        'R0_agent_only_reused_cost': cost_summary(r0, n, prices),
        'full_R0_agent_plus_R3_eval_cost': cost_summary(r0 + r3, n, prices),
        'full_R0_agent_plus_R3_generation_cost': cost_summary(
            r0 + [e for e in r3 if e['model'] == GEN_MODEL], n, prices),
        'price_source': prices['source'], 'price_checked_at_kst': prices['read_at_kst'],
        'price_sha256': sha256_file(PRICE_PATH),
        'cost_policy': 'Observed token list-price estimate, before context-cache discounts; unknown usage excluded, actual invoice unverified.',
        'source_sha256': {str(p): sha256_file(p) for p in baseline_paths.values() if p.is_file()},
    }
    atomic_json(OUT / f'{split}.stats.json', result)
    return result


def combined():
    a, b = obj(OUT / 'dev.stats.json'), obj(OUT / 'test.stats.json')
    judged = rows(OUT / 'dev.judged.jsonl') + rows(OUT / 'test.judged.jsonl')
    n, k = len(judged), sum(correct(x) for x in judged)
    pair = {}
    for ref, name in (('R0', 'agent.judged.jsonl'), ('G2', 'judged.jsonl')):
        base = rows(ALL / ref / ('dev.' + name)) + rows(ALL / ref / ('test.' + name))
        pair[ref] = paired(judged, base)
    out = {
        'arm': 'R3', 'n': n, 'target_n': 300, 'correct': k, 'correct_rate': k/n,
        'wilson95': wilson(k, n), 'paired_accuracy': pair,
        'with_evidence': a['n_with_evidence'] + b['n_with_evidence'],
        'hit_all': a['hit_all'] + b['hit_all'], 'hit_any': a['hit_any'] + b['hit_any'],
        'cost_policy': a['cost_policy'], 'price_source': a['price_source'],
        'price_checked_at_kst': a['price_checked_at_kst'],
    }
    for field in ('cost_new_calls', 'cost_with_seed_S30', 'R3_generator_only_cost',
                  'R3_judge_evaluation_cost', 'R0_agent_only_reused_cost',
                  'full_R0_agent_plus_R3_eval_cost', 'full_R0_agent_plus_R3_generation_cost'):
        known = a[field]['known_list_usd'] + b[field]['known_list_usd']
        out[field] = {
            'known_list_usd': known,
            'known_list_usd_per_question': known / n,
            'actual_calls': a[field]['actual_calls'] + b[field]['actual_calls'],
            'unknown_price_or_usage_calls': a[field]['unknown_price_or_usage_calls']
                                             + b[field]['unknown_price_or_usage_calls'],
        }
    atomic_json(OUT / 'all.stats.json', out)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('split', choices=('dev', 'test', 'all'))
    a = p.parse_args()
    result = combined() if a.split == 'all' else stats(a.split)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
