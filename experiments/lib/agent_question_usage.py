"""Emit per-question observed provider-token usage for an evaluated S30 arm."""
import argparse
import csv
import json
from pathlib import Path
import statistics
from g_rag_common import GOLDEN, cache_key, canonical, judge_messages, read_jsonl

EXP = Path('/home/orca/work/qwen-exp')
SAMPLE = Path(__file__).with_name('sample30.txt')
AGENT = 'qwen3.7-plus'
JUDGE = 'qwen3.8-max'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('arm', choices=['R0', 'R4', 'R4-X', 'R4-K'])
    args = p.parse_args()
    out = EXP / 'results' / args.arm
    rows = [json.loads(line) for line in (out / 's30.judged.jsonl').read_text().splitlines() if line.strip()]
    assert [r['id'] for r in rows] == SAMPLE.read_text().split() and len(rows) == 30
    golden = {q['id']: q for q in read_jsonl(GOLDEN)}
    judge_calls = [c for c in read_jsonl(out / 'qwen.calls.jsonl') if c.get('version') == 'JUDGE-v1']
    hashes = [cache_key(JUDGE, 'JUDGE-v1', canonical(judge_messages(golden[r['id']], r['answer']))) for r in rows]
    assert len(set(hashes)) == len(hashes), 'Two distinct questions have the same judge request'
    report = []
    for r, digest in zip(rows, hashes):
        gen = r['usage'].get(AGENT, {})
        # The call ledger attributes even retry/parse-failure usage to the
        # exact JUDGE-v1 request; a cache replay is not an actual API call.
        judge = [c for c in judge_calls if c['cache_id'] == digest]
        judge_actual = sum((c.get('usage') or {}).get('total_tokens', 0) for c in judge if not c.get('cache_hit'))
        report.append({
            'n': 30, 'id': r['id'], 'type': r['type'],
            'agent_calls': gen.get('calls', 0),
            'agent_cache_hits': gen.get('cached_hits', 0),
            'agent_missing_usage_calls': gen.get('missing_usage', 0),
            'agent_prompt_tokens': gen.get('prompt_tokens', 0),
            'agent_completion_tokens': gen.get('completion_tokens', 0),
            'agent_total_tokens': gen.get('total_tokens', 0),
            'judge_calls': sum(not c.get('cache_hit') for c in judge),
            'judge_cache_hits': sum(bool(c.get('cache_hit')) for c in judge),
            'judge_actual_tokens': judge_actual,
            'total_actual_tokens': gen.get('total_tokens', 0) + judge_actual,
            'agent_latency_ms': r['ms']
        })
    with (out / 's30.question-usage.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(report[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(report)
    totals = json.loads((out / 'usage.json').read_text())
    summary = {'n': 30, 'sample': 'S30', 'agent_model': AGENT, 'judge_model': JUDGE,
               'agent_calls_missing_usage': sum(r['agent_missing_usage_calls'] for r in report),
               'source': [str(out / 's30.judged.jsonl'), str(out / 'qwen.calls.jsonl')]}
    for field, model in [('agent_total_tokens', AGENT), ('judge_actual_tokens', JUDGE),
                         ('total_actual_tokens', None)]:
        vals = [r[field] for r in report]
        summed = sum(vals)
        expected = totals[model]['total_tokens'] if model else sum(u['total_tokens'] for u in totals.values())
        summary[field] = {'sum': summed, 'mean': statistics.mean(vals), 'median': statistics.median(vals),
                          'min': min(vals), 'max': max(vals),
                          'max_id': next(r['id'] for r in report if r[field] == max(vals)),
                          'matches_arm_usage': summed == expected, 'unattributed_tokens': expected - summed}
    (out / 's30.question-usage.summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
