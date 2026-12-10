"""R3 S30: reuse R0 ranked documents, expand KT entities, fuse, run GEN-v1.

All required Qwen chat requests use the shared cached/usage-metered client.
The Agent-answer comparison reuses the exact R0 JUDGE-v1 judgements.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import statistics
import time

from g_rag_common import (
    GEN_MODEL, LIB, ROOT, STAGING, Qwen, SafeAPIError, atomic_json, atomic_text,
    gen_messages, gold_files, now, kst, questions, read_jsonl, sha256_file, write_jsonl,
)
from r3_graph import DEFAULT_ROWS, RRF_K, KnowledgeGraph, rrf


OUT = ROOT / 'results' / 'R3'
R0 = ROOT / 'results' / 'R0'
SAMPLE = LIB / 'sample30.txt'


def by_id(path):
    rows = read_jsonl(path)
    result = {row['id']: row for row in rows}
    if len(rows) != len(result):
        raise ValueError(f'duplicate IDs: {path.name}')
    return result


def load_kt_snapshot(out):
    stats_path = DEFAULT_ROWS.parent / 'stats.json'
    log_path = DEFAULT_ROWS.parent / 'run.out'
    stats = json.loads(stats_path.read_text(encoding='utf-8'))
    last = json.loads(log_path.read_text(encoding='utf-8').splitlines()[-1])
    # Use v2 only after its completed run has accounted for every input file.
    if stats != last or stats['calls'] + stats['cached'] != stats['files'] or stats['errors']:
        raise ValueError('KT v2 extraction completion not verified')
    snap = out / 'kt.rows.jsonl'
    if not snap.exists():
        atomic_text(snap, DEFAULT_ROWS.read_text(encoding='utf-8'))
    if sha256_file(snap) != sha256_file(DEFAULT_ROWS):
        raise ValueError('completed KT v2 source differs from snapshot')
    graph = KnowledgeGraph(snap)
    return graph, {
        'source': str(DEFAULT_ROWS), 'snapshot': str(snap),
        'sha256': sha256_file(snap),
        'stats_file': str(stats_path), 'run_log': str(log_path),
        'extraction_stats': stats, **graph.stats(),
    }


def load_parsed():
    entries = json.loads(STAGING.read_text(encoding='utf-8'))['entries']
    return {
        p.lstrip('/'): (Path(v['outputPath']) if Path(v['outputPath']).is_absolute()
                        else STAGING.parent / v['outputPath'])
        for p, v in entries.items()
    }


def judge_summary(rows):
    by_type = {}
    for row in rows:
        counts = by_type.setdefault(row['type'], dict(n=0, correct=0, partial=0, wrong=0, errors=0))
        counts['n'] += 1
        counts[row['verdict'] or 'errors'] += 1
    return {
        'n': len(rows),
        **{v: sum(r['verdict'] == v for r in rows) for v in ('correct', 'partial', 'wrong')},
        'errors': sum(bool(r.get('judge_err')) for r in rows),
        'accuracy': sum(r['verdict'] == 'correct' for r in rows) / len(rows),
        'by_type': by_type,
    }


def prepare(out):
    out.mkdir(parents=True, exist_ok=True)
    start = now()
    qs = questions(SAMPLE)
    if len(qs) != 30:
        raise ValueError('expected fixed S30')
    r0 = by_id(R0 / 's30.jsonl')
    j0 = by_id(R0 / 's30.judged.jsonl')
    required = {q['id'] for q in qs}
    if set(r0) != required or set(j0) != required:
        raise ValueError('R0 and S30 sample mismatch')
    graph, kt_metadata = load_kt_snapshot(out)
    paths = load_parsed()
    all_sources = set(graph.node_rows['source'])
    if all_sources - paths.keys():
        raise ValueError('KT source documents are absent from parsed staging')
    meta = {
        'sample': {'path': str(SAMPLE), 'sha256': sha256_file(SAMPLE), 'n': len(qs)},
        'knowledge_table': kt_metadata,
        'R0': {
            'path': str(R0 / 's30.jsonl'), 'sha256': sha256_file(R0 / 's30.jsonl'),
            'judged': str(R0 / 's30.judged.jsonl'),
            'judged_sha256': sha256_file(R0 / 's30.judged.jsonl'),
        },
        'parsed_staging': {'path': str(STAGING), 'sha256': sha256_file(STAGING),
                           'documents': len(paths)},
        'rrf_k': RRF_K, 'top_k': 5,
        'ranking': 'distinct question/item word + Hangul bigram overlap desc; date desc; source/item/value/row-ID asc',
        'rrf_tie_break': 'Agent rank asc, graph rank asc, document path asc (missing rank last)',
        'evidence': 'full parsed markdown text for each selected document',
    }
    candidate_rows, retrieval_rows, agent_rows, agent_judged, gen_jobs = [], [], [], [], []
    selected_hashes = {}
    for q in qs:
        qid = q['id']
        baseline, baseline_judged = r0[qid], j0[qid]
        # Ensure R0's normalized document paths follow its actual results order.
        agent_docs = baseline['docs']
        if agent_docs != [r['source'] for r in baseline['results']] or len(agent_docs) > 5:
            raise ValueError(f'R0 results order mismatch: {qid}')
        gold = gold_files(q)
        if set(gold) != set(baseline['gold']) or baseline['type'] != q['type']:
            raise ValueError(f'R0 gold/sample mismatch: {qid}')
        if baseline_judged['answer'] != baseline['answer'] or baseline_judged.get('judge_err'):
            raise ValueError(f'R0 judgement not reusable: {qid}')
        t = time.perf_counter()
        expanded = graph.expand(q['question'])
        fused = rrf(agent_docs, expanded['graph_docs'])
        docs = [row['doc'] for row in fused[:5]]
        chunks = []
        for doc in docs:
            content = paths[doc].read_text(encoding='utf-8')
            if not content.strip():
                raise ValueError(f'empty selected parsed evidence: {qid}')
            selected_hashes[doc] = {
                'sha256': hashlib.sha256(content.encode('utf-8')).hexdigest(),
                'chars': len(content),
            }
            chunks.append({'doc': doc, 'text': content})
        graph_ms = (time.perf_counter() - t) * 1000
        candidate_rows.append({
            'id': qid, 'agent_docs': agent_docs, **expanded, 'fused': fused,
            'docs': docs, 'graph_ms': graph_ms,
        })

        retrieval = {
            'id': qid, 'type': q['type'], 'gold': gold, 'docs': docs,
            'hit': len(set(gold) & set(docs)), 'need': len(gold), 'err': None,
            'r0_ms': baseline['ms'], 'r0_err': baseline['err'],
            'graph_ms': graph_ms, 'graph_projects': expanded['projects'],
            'graph_doc_count': len(expanded['graph_docs']),
        }
        retrieval_rows.append({**retrieval, 'ms': graph_ms})
        agent_row = {
            **retrieval, 'ms': baseline['ms'] + graph_ms, 'incremental_ms': graph_ms,
            'err': baseline['err'], 'answer': baseline['answer'], 'usage': {},
            'reused_r0_usage': baseline['usage'], 'answer_source': 'R0',
        }
        agent_rows.append(agent_row)
        agent_judged.append({
            **agent_row,
            **{k: baseline_judged[k] for k in ('verdict', 'reason', 'judge_usage', 'judge_err')},
            'judgement_source': 'R0 JUDGE-v1 (unchanged answer)',
        })
        gen_jobs.append((q, retrieval, chunks))

    meta['selected_parsed_documents'] = dict(sorted(selected_hashes.items()))
    meta['expanded_samples'] = {
        'with_expanded_projects': sum(bool(r['projects']) for r in candidate_rows),
        'with_matched_values': sum(bool(r['entities']['values']) for r in candidate_rows),
        'graph_source_counts': {
            'min': min(len(r['graph_docs']) for r in candidate_rows),
            'median': statistics.median(len(r['graph_docs']) for r in candidate_rows),
            'max': max(len(r['graph_docs']) for r in candidate_rows),
        },
        'fused_doc_counts': dict(Counter(len(r['docs']) for r in candidate_rows)),
        'r0_errors_reused': [r['id'] for r in retrieval_rows if r['r0_err']],
    }
    atomic_json(out / 'inputs.json', meta)
    write_jsonl(out / 's30.graph.jsonl', candidate_rows)
    write_jsonl(out / 's30.retrieval.jsonl', retrieval_rows)
    write_jsonl(out / 's30.agent-answer.jsonl', agent_rows)
    write_jsonl(out / 's30.agent-answer.judged.jsonl', agent_judged)
    atomic_json(out / 's30.agent-answer.judge.summary.json', judge_summary(agent_judged))
    atomic_json(out / 's30.prepare.timing.json', {
        'start_kst': kst(start), 'end_kst': kst(now()),
        'wall_seconds': (now() - start).total_seconds(),
    })
    print(f'R3: {len(graph.rows)} knowledge rows / {len(all_sources)} source documents; '
          f'prepared {len(gen_jobs)} S30 candidate lists', flush=True)
    return gen_jobs


def generate(out, jobs, workers):
    started = now()
    prior = by_id(out / 's30.jsonl') if (out / 's30.jsonl').exists() else {}
    client = Qwen('R3', out)
    completed = {}
    todo = []
    for q, retrieval, chunks in jobs:
        qid = q['id']
        if qid in prior and not prior[qid]['err'] and prior[qid]['answer']:
            if prior[qid]['docs'] != retrieval['docs']:
                raise ValueError(f'resume retrieval differs: {qid}')
            completed[qid] = prior[qid]
        else:
            todo.append((q, retrieval, chunks))

    def one(job):
        q, retrieval, chunks = job
        begin = time.perf_counter()
        answer, usage, cached, err = '', {}, False, None
        try:
            answer, usage, cached = client.chat(
                GEN_MODEL, 'GEN-v1', gen_messages(q['question'], chunks))
        except Exception as exc:
            err = str(exc) if isinstance(exc, SafeAPIError) else type(exc).__name__
            print(f'R3 {q["id"]}: {err}', flush=True)
        gen_ms = (time.perf_counter() - begin) * 1000
        incr = retrieval['graph_ms'] + gen_ms
        return {
            **retrieval, 'answer': answer, 'usage': usage, 'cache_hit': cached, 'err': err,
            'generation_ms': gen_ms, 'incremental_ms': incr,
            # This is the composed path, not a second live Agent execution.
            'ms': retrieval['r0_ms'] + incr,
        }

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(one, job) for job in todo]
            for future in as_completed(futures):
                row = future.result()
                completed[row['id']] = row
                if len(completed) % 5 == 0 or len(completed) == len(jobs):
                    print(f'R3 S30: generated {len(completed)}/{len(jobs)}', flush=True)
        write_jsonl(out / 's30.jsonl', [completed[q['id']] for q, _, _ in jobs])
    finally:
        client.finish('s30.generate', started)
    return int(any(r['err'] for r in completed.values()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, default=OUT)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--prepare-only', action='store_true')
    args = p.parse_args()
    jobs = prepare(args.out)
    if not args.prepare_only:
        if not os.environ.get('LANGSMITH_API_KEY'):
            raise SafeAPIError('LANGSMITH_API_KEY is unset')
        return generate(args.out, jobs, args.workers)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
