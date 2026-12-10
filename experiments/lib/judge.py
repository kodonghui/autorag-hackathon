"""Common JUDGE-v1 evaluator. Usage is added to the owning arm's usage.json."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import sys

from g_rag_common import (GOLDEN, JUDGE_MODEL, Qwen, SafeAPIError, atomic_json,
                          judge_messages, now, read_jsonl, write_jsonl)


def parse_verdict(text):
    text = text.strip()
    # JSON code fences occasionally wrap an otherwise exact JSON response.
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I)
    data = json.loads(text)
    if data.get('verdict') not in ('correct', 'partial', 'wrong') or not isinstance(data.get('reason'), str):
        raise ValueError('invalid judge verdict JSON')
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument('input', type=Path)
    p.add_argument('--arm', help='defaults to the input parent directory name')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    rows = read_jsonl(args.input)
    gold = {q['id']: q for q in read_jsonl(GOLDEN)}
    if len(set(r['id'] for r in rows)) != len(rows) or any(r['id'] not in gold for r in rows):
        raise ValueError('judge input has duplicate or unknown question IDs')
    out = args.out or args.input.with_suffix('.judged.jsonl')
    started = now()
    arm = args.arm or args.input.parent.name
    client = Qwen(arm, args.input.parent)

    def judge(row):
        try:
            # A missing/error generation is not silently credited as an abstention.
            answer = row.get('answer', '')
            if not isinstance(answer, str) or not answer.strip():
                raise SafeAPIError('missing model answer')
            text, usage, cached = client.chat(JUDGE_MODEL, 'JUDGE-v1', judge_messages(gold[row['id']], answer))
            verdict = parse_verdict(text)
            return {**row, 'verdict': verdict['verdict'], 'reason': verdict['reason'],
                    'judge_usage': usage, 'judge_cache_hit': cached, 'judge_err': None}
        except Exception as exc:
            error = str(exc) if isinstance(exc, SafeAPIError) else type(exc).__name__
            print(f'{arm} {row["id"]} judge: {error}', file=sys.stderr, flush=True)
            return {**row, 'verdict': None, 'reason': None, 'judge_err': error}

    try:
        judged = [None] * len(rows)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(judge, row): i for i, row in enumerate(rows)}
            for done, future in enumerate(as_completed(futures), 1):
                judged[futures[future]] = future.result()
                if done % 5 == 0 or done == len(rows):
                    print(f'{arm} {args.input.stem}: judged {done}/{len(rows)}', file=sys.stderr, flush=True)
        write_jsonl(out, judged)
        by_type = {}
        for row in judged:
            counts = by_type.setdefault(row['type'], {'n': 0, 'correct': 0, 'partial': 0, 'wrong': 0, 'errors': 0})
            counts['n'] += 1
            counts[row['verdict'] or 'errors'] += 1
        summary = {'n': len(judged), **{v: sum(r['verdict'] == v for r in judged)
                   for v in ('correct', 'partial', 'wrong')},
                   'errors': sum(bool(r.get('judge_err')) for r in judged), 'by_type': by_type}
        summary['accuracy'] = summary['correct'] / max(1, summary['n'])
        atomic_json(args.input.with_suffix('.judge.summary.json'), summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        client.finish(args.input.stem + '.judge', started)


if __name__ == '__main__':
    main()
