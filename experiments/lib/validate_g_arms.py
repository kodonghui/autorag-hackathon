"""Offline verification of the G1/G2 experiments; never calls Qwen or LangSmith.

Validates the exact input chunks, all top-five rankings, generation/judge
responses against the caches, question/evidence arithmetic, and the usage
ledger. Writes small auditable results to the arm directories.
"""
from array import array
from collections import Counter
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import re
import statistics

from g_rag_common import (DATASET, EMBED_MODEL, GEN_MODEL, GOLDEN, JUDGE_MODEL,
                          LIB, ROOT, STAGING, USAGE_FIELDS, atomic_json, cache_key,
                          canonical, gen_messages, judge_messages, read_jsonl,
                          sha256_file, write_jsonl)
from judge import parse_verdict


def independently_build_chunks():
    result = []
    entries = json.loads(STAGING.read_text(encoding='utf-8'))['entries']
    for name in sorted(entries):
        assert name.startswith('/documents/') and (DATASET / name[1:]).is_file()
        path = Path(entries[name]['outputPath'])
        if not path.is_absolute():
            path = STAGING.parent / path
        text = path.read_text(encoding='utf-8')
        # No redundant terminal chunk containing only the preceding overlap.
        count = 0 if not text else 1 + max(0, math.ceil((len(text) - 1000) / 800))
        for i in range(count):
            pos = i * 800
            result.append({'id': len(result), 'doc': name[1:], 'start': pos, 'text': text[pos:pos+1000]})
    return result, entries


def read_embedding(text):
    path = ROOT / 'cache' / 'emb' / (cache_key(EMBED_MODEL, 'emb-v1', text) + '.json')
    row = json.loads(path.read_text(encoding='utf-8'))
    response = row.get('response', row)
    result = response.get('embedding') or response['data'][0]['embedding']
    assert len(result) == 1024 and all(math.isfinite(v) for v in result)
    return result


def dense_ranker(chunks, folder):
    vectors = array('f')
    p = folder / 'vectors.f32'
    assert p.stat().st_size == len(chunks) * 1024 * 4
    with p.open('rb') as f:
        vectors.fromfile(f, len(chunks) * 1024)
    rows = [vectors[i:i+1024] for i in range(0, len(vectors), 1024)]
    for c, vector in zip(chunks, rows):
        assert vector == array('f', read_embedding(c['text'])), 'corpus vector does not match cache'
    norms = [math.sqrt(math.sumprod(row, row)) for row in rows]
    assert all(n > 0 and math.isfinite(n) for n in norms)

    def rank(question):
        vector = read_embedding(question)
        qnorm = math.sqrt(math.sumprod(vector, vector))
        assert qnorm > 0 and math.isfinite(qnorm)
        scores = [math.sumprod(row, vector)/(n*qnorm) for row, n in zip(rows, norms)]
        return sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:5]

    return rank


def bm25_ranker(chunks):
    def tokenize(text):
        # Independent straight-line formula; same specified word/2-gram types.
        text = text.lower()
        words = re.findall(r'[^\W_]+', text)
        grams = ['ko2:' + word[i:i+2] for word in re.findall('[가-힣]+', text)
                 for i in range(len(word)-1)]
        return words + grams

    freqs = [Counter(tokenize(c['text'])) for c in chunks]
    lengths = [sum(counts.values()) for counts in freqs]
    n = len(chunks)
    avgdl = sum(lengths) / n
    df = Counter(term for counts in freqs for term in counts)

    def rank(question):
        query = Counter(tokenize(question))
        scores = []
        for terms, dl in zip(freqs, lengths):
            score = 0.0
            for token, qtf in query.items():
                if token in terms:
                    idf = math.log1p((n-df[token]+0.5)/(df[token]+0.5))
                    tf = terms[token]
                    score += idf * qtf * tf * 2.5/(tf+1.5*(0.25+0.75*dl/avgdl))
            scores.append(score)
        return sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:5]

    return rank


def chat_cache(arm, model, version, messages):
    p = ROOT / 'cache' / arm / (cache_key(model, version, canonical(messages)) + '.json')
    entry = json.loads(p.read_text(encoding='utf-8'))
    assert entry['model'] == model and entry['prompt_version'] == version
    response = entry['response']
    assert entry['usage'] == response['usage']
    return response['choices'][0]['message']['content'], response['usage']


def verify_sample(arm, folder, sample, source_rows, chunks, rank):
    rows = read_jsonl(folder / (sample + '.jsonl'))
    judged = read_jsonl(folder / (sample + '.judged.jsonl'))
    assert len(rows) == len(judged) == len(source_rows)
    seen = {}
    for row, jr, original in zip(rows, judged, source_rows):
        assert row['id'] == jr['id'] == original['id'] and row['type'] == original['type']
        assert not row['err'] and not jr['judge_err']
        gold = {ev['file'].lstrip('/') for ev in original['evidence']}
        assert set(row['gold']) == gold and len(row['gold']) == len(gold)
        indexes = rank(original['question'])
        selected = [chunks[i] for i in indexes]
        assert [c['id'] for c in row['chunks']] == indexes
        assert all(c == {k: chunk[k] for k in ('id', 'doc', 'start')}
                   for c, chunk in zip(row['chunks'], selected))
        docs = list(dict.fromkeys(c['doc'] for c in selected))
        assert row['docs'] == docs and row['hit'] == len(gold & set(docs)) and row['need'] == len(gold)
        answer, usage = chat_cache(arm, GEN_MODEL, 'GEN-v1', gen_messages(original['question'], selected))
        assert answer == row['answer'] and usage == row['usage']
        verdict, usage = chat_cache(arm, JUDGE_MODEL, 'JUDGE-v1', judge_messages(original, answer))
        verdict = parse_verdict(verdict)
        assert all(jr[k] == v for k, v in row.items())
        assert jr['verdict'] == verdict['verdict'] and jr['reason'] == verdict['reason'] and jr['judge_usage'] == usage
        assert math.isfinite(row['ms']) and row['ms'] >= row['retrieval_ms'] >= 0
        seen[row['id']] = jr
    ev = [r for r in rows if r['need'] > 0]
    counts = Counter(r['verdict'] for r in judged)
    summary = json.loads((folder / (sample + '.summary.json')).read_text(encoding='utf-8'))
    accuracy = json.loads((folder / (sample + '.judge.summary.json')).read_text(encoding='utf-8'))
    assert summary['questions'] == accuracy['n'] == len(rows)
    assert not summary['errors'] and not accuracy['errors']
    assert summary['with_evidence'] == len(ev)
    assert summary['all_found'] == sum(r['hit'] == r['need'] for r in ev)
    assert summary['any_found'] == sum(r['hit'] > 0 for r in ev)
    assert summary['evidence_recall'] == round(sum(r['hit'] for r in ev) / sum(r['need'] for r in ev), 3)
    assert summary['ms_median'] == statistics.median(r['ms'] for r in rows)
    assert all(accuracy[k] == counts[k] for k in ('correct', 'partial', 'wrong'))
    assert accuracy['accuracy'] == counts['correct']/len(rows)
    uncached = [r for r in rows if not r['cache_hit']]
    # Pure retrieval timings from the exact evaluated chunks (no extra Qwen calls).
    retrieval_rows = [{k: r[k] for k in ('id', 'type', 'gold', 'docs', 'hit', 'need', 'err')} |
                      {'ms': r['retrieval_ms']} for r in rows]
    write_jsonl(folder / (sample + '.retrieval.jsonl'), retrieval_rows)
    return ({'n': len(rows), 'with_evidence': len(ev),
             'evidence_files': sum(r['need'] for r in ev), 'found_evidence_files': sum(r['hit'] for r in ev),
             'ranking_checked': len(rows), 'generation_cache_checked': len(rows), 'judge_cache_checked': len(rows),
             'documents_per_top5_chunks': dict(sorted(Counter(len(r['docs']) for r in rows).items())),
             'generation_cache_hits': len(rows)-len(uncached),
             'judge_cache_hits': sum(r['judge_cache_hit'] for r in judged),
             'ms_median': summary['ms_median'],
             'uncached_generation_n': len(uncached),
             'uncached_generation_ms_median': statistics.median(r['ms'] for r in uncached) if uncached else None,
             'retrieval_ms_median': statistics.median(r['retrieval_ms'] for r in rows),
             'types': Counter(r['type'] for r in rows), 'valid': True}, seen)


def add_usage(total, increment):
    for model, row in increment.items():
        dest = total.setdefault(model, {key: 0 for key in USAGE_FIELDS})
        for key in USAGE_FIELDS:
            dest[key] += int(row.get(key, 0))
    return total


def verify_ledger(arm, folder):
    known = json.loads((folder / 'usage.json').read_text(encoding='utf-8'))
    events = read_jsonl(folder / 'qwen.calls.jsonl')
    aggregate = {}
    success = failures = 0
    for event in events:
        model = event['model']
        if event['cache_hit']:
            delta = {'cached_hits': event.get('count', 1)}
        else:
            delta = {'calls': 1, **event.get('usage', {})}
            if event['err']:
                failures += 1
            else:
                success += 1
                root = ROOT / 'cache' / ('emb/batches' if model == EMBED_MODEL else arm)
                p = root / (event['cache_id'] + '.json')
                entry = json.loads(p.read_text(encoding='utf-8'))
                assert entry['usage'] == event['usage'] == entry['response']['usage']
        add_usage(aggregate, {model: delta})
    assert aggregate == known, 'usage discrepancy: per-call ledger and usage.json'
    assert sum(row['total_tokens'] for row in known.values()) <= 3_000_000
    phase_totals = {}
    phases = []
    for sample in ('s30', 'f100'):
        phase_records = [json.loads((folder / f'{sample}.{phase}.timing.json').read_text(encoding='utf-8'))
                         for phase in ('index', 'generate', 'judge')]
        incremental = {}
        traces = Counter()
        for record in phase_records:
            add_usage(incremental, record['usage'])
            traces.update(record['tracing'])
        phases.extend(phase_records)
        add_usage(phase_totals, incremental)
        phase_elapsed = (dt.datetime.fromisoformat(phase_records[-1]['end_kst']) -
                         dt.datetime.fromisoformat(phase_records[0]['start_kst'])).total_seconds()
        cumulative_elapsed = (dt.datetime.fromisoformat(phase_records[-1]['end_kst']) -
                              dt.datetime.fromisoformat(phases[0]['start_kst'])).total_seconds()
        atomic_json(folder / (sample + '.timing.json'),
                    {'sample': sample, 'start_kst': phase_records[0]['start_kst'],
                     'end_kst': phase_records[-1]['end_kst'], 'elapsed_seconds': phase_elapsed,
                     'cumulative_elapsed_seconds': cumulative_elapsed, 'incremental_usage': incremental,
                     'cumulative_usage': {model: dict(values) for model, values in phase_totals.items()},
                     'tracing': dict(traces), 'phases': phase_records})
    assert phase_totals == known, 'usage discrepancy: phases and usage.json'
    all_traces = Counter()
    for record in phases:
        all_traces.update(record['tracing'])
    assert sum(all_traces.values()) == success + failures == sum(row['calls'] for row in known.values())
    return {'actual_calls': success+failures, 'successful_calls': success, 'failed_calls': failures,
            'successful_response_caches_verified': success, 'usage_verified': True,
            'tracing': all_traces, 'per_call_ledger_events': len(events)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--arm', choices=['G1', 'G2'], required=True)
    args = p.parse_args()
    arm = args.arm
    folder = ROOT / 'results' / arm
    original_chunks, entries = independently_build_chunks()
    chunks = read_jsonl(folder / 'chunks.jsonl')
    assert chunks == original_chunks
    other_chunks = ROOT / 'results' / ('G2' if arm == 'G1' else 'G1') / 'chunks.jsonl'
    assert sha256_file(folder / 'chunks.jsonl') == sha256_file(other_chunks)
    index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
    assert index['chunks'] == len(chunks) and index['parsed_documents'] == len(entries)
    assert index['chunks_sha256'] == sha256_file(folder / 'chunks.jsonl')
    assert index['staging_sha256'] == sha256_file(STAGING)
    if arm == 'G1':
        assert index['vectors_sha256'] == sha256_file(folder / 'vectors.f32')
        rank = dense_ranker(chunks, folder)
    else:
        rank = bm25_ranker(chunks)
    full = read_jsonl(GOLDEN)
    lookup = {r['id']: r for r in full}
    sample_ids = (LIB / 'sample30.txt').read_text(encoding='utf-8').split()
    sample = [lookup[qid] for qid in sample_ids]
    assert len(sample) == 30 and len(full) == 100
    validation30, small = verify_sample(arm, folder, 's30', sample, chunks, rank)
    validation100, big = verify_sample(arm, folder, 'f100', full, chunks, rank)
    for qid, old in small.items():
        new = big[qid]
        assert all(old[k] == new[k] for k in ('docs', 'chunks', 'answer', 'verdict', 'reason'))
        assert new['cache_hit'] and new['judge_cache_hit']
    inventory = list((DATASET / 'documents').rglob('*'))
    inventory = [p for p in inventory if p.is_file()]
    missing = {str(p.relative_to(DATASET)) for p in inventory} - {k[1:] for k in entries}
    result = {'arm': arm, 'valid': True,
              'source_document_files': len(inventory), 'parsed_documents': len(entries), 'chunks': len(chunks),
              'unparsed_documents': len(missing), 'unparsed_suffixes': Counter(Path(x).suffix for x in missing),
              'chunk_parity_g1_g2': True, 's30_f100_overlapping_cache_reused': len(small),
              'inputs_sha256': {'golden': sha256_file(GOLDEN), 'sample30': sha256_file(LIB / 'sample30.txt'),
                                'prompts': sha256_file(LIB / 'prompts.md'), 'staging': sha256_file(STAGING),
                                'chunks': sha256_file(folder / 'chunks.jsonl')},
              's30': validation30, 'f100': validation100,
              'ledger': verify_ledger(arm, folder)}
    atomic_json(folder / 'validation.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
