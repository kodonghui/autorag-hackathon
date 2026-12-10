"""Extend R3 to dev100, freeze, and one test200 pass.

Consume final R0 Agent rows as they become available. The graph sees only the
question text; scoring/answer grading use the golden record only afterwards.
S30 outcomes are retained exactly when the R0 inputs match. All other model
responses use the R3 GEN-v1/JUDGE-v1 cache. No Agent is re-run by this arm.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import fcntl
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from g_rag_common import (
    DATASET, GEN_MODEL, JUDGE_MODEL, LIB, ROOT, STAGING, Qwen, SafeAPIError,
    atomic_json, canonical, cache_key, gen_messages, gold_files, judge_messages,
    kst, now, read_jsonl, sha256_file, write_jsonl,
)
from judge import parse_verdict
from r3_eval import OUT as S30, by_id, judge_summary, load_parsed
from r3_graph import KnowledgeGraph, RRF_K, rrf

OUT = ROOT / 'results' / 'ALL300' / 'R3'
R0 = ROOT / 'results' / 'R0'
STOP_FILE = ROOT / 'agent-budget-stop.json'
PRICE_REPORT = Path('/home/orca/work/qwen-usage/report.py')
SPLIT_SIZE = {'dev': 100, 'test': 200}
PROXY = 'http://127.0.0.1:18765/exp:R3/compatible-mode/v1'


def obj(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def hash_object(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def code_hash(f):
    return hashlib.sha256(inspect.getsource(f).encode('utf-8')).hexdigest()


def scientific_config():
    """Only components affecting retrieval, prompt/answer, and model settings."""
    return {
        'arm': 'R3', 'graph_snapshot': str(S30 / 'kt.rows.jsonl'),
        'graph_sha256': sha256_file(S30 / 'kt.rows.jsonl'),
        'graph_code_sha256': sha256_file(LIB / 'r3_graph.py'),
        'runner_sha256': sha256_file(Path(__file__).resolve()),
        'prompts_sha256': sha256_file(LIB / 'prompts.md'),
        'parsed_staging_sha256': sha256_file(STAGING),
        'R0_config_sha256': sha256_file(LIB.parent / 'configs' / 'R0.json'),
        'gen_messages_sha256': code_hash(gen_messages),
        'judge_messages_sha256': code_hash(judge_messages),
        'judge_parser_sha256': code_hash(parse_verdict),
        'Qwen_client_sha256': code_hash(Qwen),
        'entity_expansion': 'PJ-### and exact table values >=2 chars, maximum three projects',
        'row_rank': 'distinct word/Hangul 2-gram overlap desc, date desc, stable path/item/value/id',
        'doc_rank': 'best-ranked row; document-level RRF, Agent rank/graph rank/path tie-break',
        'rrf_k': RRF_K, 'top_k': 5,
        'generator': GEN_MODEL, 'generation_prompt': 'GEN-v1',
        'judge': JUDGE_MODEL, 'judge_prompt': 'JUDGE-v1',
        'temperature': 0, 'enable_thinking': False,
        # No fabricated text. The fallback is only an exact excerpt already
        # returned by the reused Agent for that same selected source.
        'evidence_policy': 'full parsed Markdown; if unavailable/empty, exact R0 excerpts; else question error',
        'empty_candidate_policy': 'send no evidence, same GEN-v1 abstention instruction',
    }


def progress_file(split):
    return OUT / f'{split}.progress.jsonl'


def append_line(path, value):
    with Path(path).open('a', encoding='utf-8') as f:
        f.write(canonical(value) + '\n')
        f.flush()
        os.fsync(f.fileno())


def available_rows(paths, ids):
    """Read completed R0 rows only; tolerate a writer's unfinished last line."""
    result = {}
    for path in paths:
        p = Path(path)
        if not p.exists():
            continue
        text = p.read_text(encoding='utf-8')
        lines = text.splitlines(keepends=True)
        for line_no, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                if line_no == len(lines) and not line.endswith('\n'):
                    continue
                raise
            qid = row['id']
            if qid not in ids:
                raise ValueError(f'unexpected R0 ID for split: {qid} ({p.name})')
            if qid in result and result[qid] != row:
                # If a full dev file also contains S30, the supplied copy
                # must agree with the original S30 inputs; do not silently
                # combine incompatible ranks, answers or timing records.
                prev = result[qid]
                stable = ('docs', 'answer', 'err', 'ms', 'type', 'gold')
                if any(prev.get(k) != row.get(k) for k in stable):
                    raise ValueError(f'conflicting final R0 rows: {qid}')
            result.setdefault(qid, row)
    return result


def dependency_signature(row):
    return hash_object({k: row.get(k) for k in ('id', 'docs', 'results', 'answer', 'err', 'ms')})


def budget_snapshot(split):
    """Use the coordinator's aggregate cost report, never estimate actual cost."""
    raw = subprocess.check_output([sys.executable, str(PRICE_REPORT), '--json'], timeout=120)
    x = json.loads(raw)
    summary = {
        'snapshot_at_kst': x['snapshot_at_kst'],
        'known_usage_estimated_usd': x['total']['estimated_usd'],
        'list_price_before_context_cache_adjustment_usd':
            x['total']['estimated_usd_before_context_cache_adjustment'],
        'missing_usage_calls': x['total']['missing_usage_calls'],
        'alert_usd': 50, 'guard_usd': 60, 'source': str(PRICE_REPORT), 'stop_file': str(STOP_FILE),
        'stop_file_exists': STOP_FILE.exists(),
    }
    atomic_json(OUT / f'{split}.budget.before.json', summary)
    if float(summary['known_usage_estimated_usd']) >= 60 or STOP_FILE.exists():
        raise SafeAPIError('COST_GUARD_STOP')
    return summary


def proxy_ok():
    try:
        with urllib.request.urlopen('http://127.0.0.1:18765/healthz', timeout=3) as r:
            return r.status == 200
    except (OSError, urllib.error.URLError):
        return False


class FullClient(Qwen):
    """Same request format/cache; the user replaced the per-arm cap by $60."""
    def __init__(self, split):
        super().__init__('R3', OUT)
        self.split = split
        self.prompt_locks = {}
        self.overload = 0
        self.original_base = os.environ.get('R3_ORIGINAL_QWEN_BASE_URL', '').rstrip('/')
        if self.base == PROXY and not proxy_ok():
            if not self.original_base:
                raise SafeAPIError('proxy unavailable and original Qwen base not supplied')
            append_line(OUT / 'endpoint.fallback.jsonl', {
                'at_kst': kst(now()), 'reason': 'proxy health check failed',
                'from': PROXY, 'to': self.original_base})
            self.base = self.original_base

    def _reserve(self, tokens):
        # 15:08 decisions: no per-arm token cap; global stop file maintained
        # by the lead worker is checked before each new model request.
        with self.lock:
            if STOP_FILE.exists():
                raise SafeAPIError('COST_GUARD_STOP')
            self.reserved += tokens

    def _event(self, **event):
        super()._event(**event)
        err = str(event.get('err') or '')
        if '429' in err or 'timeout' in err.lower() or err == 'URLError':
            with self.lock:
                self.overload += 1

    def _trace(self, model, version, payload, response, start, end, error, cache_id):
        # Attempt a masked LangSmith post for every real request, including
        # failed requests. Keep the run ID to verify the actual trace later.
        from lstrace import trace_llm
        usage = response.get('usage') or {} if isinstance(response, dict) else {}
        rid = None
        try:
            rid = trace_llm(
                'R3', version, model,
                {'prompt_version': version, 'input': '[MASKED]', 'input_count': 1},
                {'output': '[MASKED]'} if response is not None else {},
                usage=usage, start=start, end=end, error=error,
                metadata={'cache_id': cache_id, 'split': self.split,
                          'sample_n': SPLIT_SIZE[self.split]})
        except Exception as e:
            print('[R3 trace]', type(e).__name__, flush=True)
        with self.lock:
            self.trace_counts['succeeded' if rid else 'failed'] += 1
            append_line(OUT / 'trace.calls.jsonl', {
                'split': self.split, 'cache_id': cache_id, 'version': version,
                'model': model, 'trace_run_id': rid, 'ok': bool(rid), 'usage': usage,
            })

    def chat(self, model, version, messages):
        key = cache_key(model, version, canonical(messages))
        with self.lock:
            lock = self.prompt_locks.setdefault(key, threading.Lock())
        with lock:
            try:
                return super().chat(model, version, messages)
            except SafeAPIError:
                # A provider 429/5xx is not a reason to evade the proxy. Use
                # the original configured endpoint only if the proxy failed.
                if self.base != PROXY or proxy_ok() or not self.original_base:
                    raise
                with self.lock:
                    if self.base == PROXY:
                        self.base = self.original_base
                        append_line(OUT / 'endpoint.fallback.jsonl', {
                            'at_kst': kst(now()), 'reason': 'proxy health check failed during request',
                            'from': PROXY, 'to': self.base})
                return super().chat(model, version, messages)


def build_candidates(q, r0, graph, paths):
    t = time.perf_counter()
    # Only the question text and the table are used to expand entities.
    expanded = graph.expand(q['question'])
    agent_docs = list(dict.fromkeys(r0.get('docs') or []))
    if len(agent_docs) > 5:
        raise ValueError('R0 returned more than 5 documents')
    raw_results = r0.get('results') or []
    if raw_results and [x['source'] for x in raw_results] != r0['docs']:
        raise ValueError('R0 document order differs from results')
    fused = rrf(agent_docs, expanded['graph_docs'])
    docs = [x['doc'] for x in fused[:5]]
    chunks, evidence = [], []
    error = None
    for doc in docs:
        path = paths.get(doc)
        text = path.read_text(encoding='utf-8') if path and path.is_file() else ''
        mode = 'parsed_full'
        if not text.strip():
            excerpts = [ev.get('excerpt', '') for result in raw_results if result['source'] == doc
                        for ev in result.get('evidence', [])]
            text = '\n'.join(dict.fromkeys(x for x in excerpts if isinstance(x, str) and x.strip()))
            mode = 'r0_excerpt'
        if not text.strip():
            error = 'MISSING_PARSED_EVIDENCE'
            mode = 'missing'
        chunks.append({'doc': doc, 'text': text})
        evidence.append({'doc': doc, 'mode': mode, 'chars': len(text),
                         'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()})
    elapsed = (time.perf_counter() - t) * 1000
    gold = gold_files(q)
    retrieval = {
        'id': q['id'], 'type': q['type'], 'gold': gold, 'docs': docs,
        'hit': len(set(gold) & set(docs)), 'need': len(gold), 'err': error,
        'ms': elapsed, 'graph_ms': elapsed, 'r0_ms': r0.get('ms', 0),
        'r0_err': r0.get('err'), 'r0_attempts': r0.get('attempts', 1),
        'graph_projects': expanded['projects'], 'graph_doc_count': len(expanded['graph_docs']),
        'evidence': evidence,
    }
    manifest = {'id': q['id'], 'agent_docs': agent_docs, **expanded,
                'fused': fused, 'docs': docs, 'graph_ms': elapsed}
    return retrieval, manifest, chunks


def result_error(q, r0, retrieval, manifest, err):
    gen = {
        **retrieval, 'answer': '', 'usage': {}, 'cache_hit': False, 'err': err,
        'generation_ms': 0, 'incremental_ms': retrieval['graph_ms'],
        'ms': retrieval['r0_ms'] + retrieval['graph_ms'],
    }
    judged = {**gen, 'verdict': None, 'reason': None,
              'judge_usage': {}, 'judge_err': 'generation failed'}
    return result_bundle(q, r0, retrieval, manifest, gen, judged)


def result_bundle(q, r0, retrieval, manifest, gen, judged):
    a = {
        **retrieval, 'ms': retrieval['r0_ms'] + retrieval['graph_ms'],
        'incremental_ms': retrieval['graph_ms'], 'err': r0.get('err'),
        'answer': r0.get('answer') or '', 'usage': {},
        'reused_r0_usage': r0.get('usage') or {}, 'answer_source': 'R0',
    }
    return {'id': q['id'], 'r0_signature': dependency_signature(r0),
            'retrieval': retrieval, 'graph': manifest,
            'generated': gen, 'judged': judged, 'agent_answer': a}


def evaluate_once(q, r0, graph, paths, client):
    try:
        retrieval, manifest, chunks = build_candidates(q, r0, graph, paths)
    except Exception as e:
        # Preserve the attempted question and error instead of aborting all
        # independent futures in the same wave.
        gold = gold_files(q)
        err = 'RETRIEVAL_INPUT_' + type(e).__name__
        retrieval = {'id': q['id'], 'type': q['type'], 'gold': gold, 'docs': [],
                     'hit': 0, 'need': len(gold), 'err': err, 'ms': 0,
                     'graph_ms': 0, 'r0_ms': r0.get('ms', 0), 'r0_err': r0.get('err'),
                     'r0_attempts': r0.get('attempts', 1), 'graph_projects': [],
                     'graph_doc_count': 0, 'evidence': []}
        manifest = {'id': q['id'], 'agent_docs': r0.get('docs') or [],
                    'graph_docs': [], 'docs': [], 'err': err}
        return result_error(q, r0, retrieval, manifest, err)
    err = retrieval['err']
    if err:
        return result_error(q, r0, retrieval, manifest, err)
    start = time.perf_counter()
    answer, usage, cached = '', {}, False
    try:
        answer, usage, cached = client.chat(GEN_MODEL, 'GEN-v1', gen_messages(q['question'], chunks))
    except Exception as e:
        err = str(e) if isinstance(e, SafeAPIError) else type(e).__name__
    gen_ms = (time.perf_counter() - start) * 1000
    gen = {
        **retrieval, 'answer': answer, 'usage': usage, 'cache_hit': cached, 'err': err,
        'generation_ms': gen_ms, 'incremental_ms': retrieval['graph_ms'] + gen_ms,
        'ms': retrieval['r0_ms'] + retrieval['graph_ms'] + gen_ms,
    }
    judged = {**gen, 'verdict': None, 'reason': None,
              'judge_usage': {}, 'judge_err': 'generation failed' if err else None}
    if answer and not err:
        try:
            result, usage, cached = client.chat(
                JUDGE_MODEL, 'JUDGE-v1', judge_messages(q, answer))
            verdict = parse_verdict(result)
            judged.update(**verdict, judge_usage=usage, judge_cache_hit=cached, judge_err=None)
        except Exception as e:
            judged['judge_err'] = str(e) if isinstance(e, SafeAPIError) else type(e).__name__
    return result_bundle(q, r0, retrieval, manifest, gen, judged)


def failed(bundle):
    return bool(bundle['generated']['err'] or bundle['judged']['judge_err'])


def evaluate(q, r0, graph, paths, client, split):
    one = evaluate_once(q, r0, graph, paths, client)
    one['attempts'] = 1
    if failed(one) and not STOP_FILE.exists():
        # A question is retried at most once; any completed Qwen response is
        # reused through its cache. Keep the first failure for audit.
        one['retry'] = True
        return evaluate_retry(q, r0, graph, paths, client, one)
    return one


def evaluate_retry(q, r0, graph, paths, client, first):
    two = evaluate_once(q, r0, graph, paths, client)
    two['attempts'] = 2
    two['prior_attempt'] = {
        'generation_error': first['generated']['err'],
        'judge_error': first['judged']['judge_err'],
        'generation_ms': first['generated']['generation_ms'],
    }
    # The published question's added latency includes the first attempt.
    # No failed attempt is counted as a correct answer.
    first_ms = first['generated']['incremental_ms']
    for record in (two['generated'], two['judged']):
        record['incremental_ms'] += first_ms
        record['ms'] += first_ms
    return two


def reuse_s30(q, r0, graph, paths, prior):
    if q['id'] not in prior['gen']:
        return None
    original = prior['r0'][q['id']]
    if dependency_signature(original) != dependency_signature(r0):
        return None
    g = prior['gen'][q['id']]
    j = prior['judge'][q['id']]
    retrieval, manifest, chunks = build_candidates(q, r0, graph, paths)
    if retrieval['docs'] != g['docs'] or retrieval['err']:
        return None
    # Reconstruct both prompt keys against the old completed responses.
    gen_key = cache_key(GEN_MODEL, 'GEN-v1', canonical(gen_messages(q['question'], chunks)))
    judge_key = cache_key(JUDGE_MODEL, 'JUDGE-v1', canonical(judge_messages(q, g['answer'])))
    cache = ROOT / 'cache' / 'R3'
    if not (cache / (gen_key + '.json')).is_file() or not (cache / (judge_key + '.json')).is_file():
        return None
    if obj(cache / (gen_key + '.json'))['response']['choices'][0]['message']['content'] != g['answer']:
        return None
    # Keep the S30 measurements (not cache replay latency) for these same
    # completed dev questions. Ranking and parsed content still match.
    retrieval.update(ms=g['graph_ms'], graph_ms=g['graph_ms'])
    manifest['graph_ms'] = g['graph_ms']
    return {
        **result_bundle(q, r0, retrieval, manifest, {**g, 'reused_s30': True},
                        {**j, 'reused_s30': True}),
        'attempts': 1, 'reused_s30': True,
    }


def summarize_retrieval(rows):
    ev = [r for r in rows if r['need'] > 0]
    by = defaultdict(Counter)
    for r in ev:
        by[r['type']]['n'] += 1
        by[r['type']]['all'] += r['hit'] == r['need']
        by[r['type']]['any'] += r['hit'] > 0
    return {
        'questions': len(rows), 'with_evidence': len(ev),
        'all_found': sum(r['hit'] == r['need'] for r in ev),
        'any_found': sum(r['hit'] > 0 for r in ev),
        'evidence_recall': round(sum(r['hit'] for r in ev) / max(1, sum(r['need'] for r in ev)), 3),
        'ms_median': statistics.median(r['ms'] for r in rows) if rows else None,
        'errors': sum(bool(r.get('err')) for r in rows),
        'by_type': {k: {f: v[f] for f in ('n', 'all', 'any')} for k, v in by.items()},
    }


def publish(split, qs, completed, available, started, reason, waves):
    ordered = [completed[q['id']] for q in qs if q['id'] in completed]
    for name, field in (
        ('retrieval', 'retrieval'), ('graph', 'graph'), ('generated', 'generated'),
        ('judged', 'judged'), ('agent-answer', 'agent_answer'),
    ):
        records = []
        for b in ordered:
            r = dict(b[field])
            r['attempts'] = b.get('attempts', 1)
            if b.get('prior_attempt'):
                r['prior_attempt'] = b['prior_attempt']
            records.append(r)
        write_jsonl(OUT / f'{split}.{name}.jsonl', records)
    ans = [b['judged'] for b in ordered]
    gen = [b['generated'] for b in ordered]
    ret = [b['retrieval'] for b in ordered]
    logical = defaultdict(Counter)
    for r in ans:
        for model, usage in ((GEN_MODEL, r.get('usage') or {}),
                             (JUDGE_MODEL, r.get('judge_usage') or {})):
            for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
                logical[model][k] += usage.get(k, 0) or 0
    state = {
        'split': split, 'expected_n': len(qs), 'completed_n': len(ordered),
        'R0_available_n': len(available), 'missing_R0_n': len(qs) - len(available),
        'status': reason, 'start_kst': started, 'updated_kst': kst(now()),
        'generation_errors': sum(bool(r.get('err')) for r in gen),
        'judge_errors': sum(bool(r.get('judge_err')) for r in ans),
        'failed_questions': sum(failed(b) for b in ordered),
        'R0_input_errors': sum(bool(r.get('r0_err')) for r in gen),
        'retried_questions': sum(b.get('attempts', 1) == 2 for b in ordered),
        'reused_S30_questions': sum(bool(b.get('reused_s30')) for b in ordered),
        'evidence_modes': dict(Counter(ev['mode'] for r in ret for ev in r['evidence'])),
        'answer_path_median_ms': statistics.median(r['ms'] for r in gen) if gen else None,
        'incremental_latency_median_ms': statistics.median(r['incremental_ms'] for r in gen) if gen else None,
        'logical_response_tokens': {m: dict(v) for m, v in logical.items()},
        'concurrency_waves': waves,
    }
    atomic_json(OUT / f'{split}.retrieval.summary.json', summarize_retrieval(ret))
    atomic_json(OUT / f'{split}.summary.json', summarize_retrieval(gen))
    if ans:
        atomic_json(OUT / f'{split}.judge.summary.json', judge_summary(ans))
    atomic_json(OUT / f'{split}.state.json', state)
    return state


def verify_freeze():
    path = OUT / 'config.freeze.json'
    if not path.is_file():
        raise ValueError('R3 dev100 must finish and config must be frozen before test')
    frozen = obj(path)
    if frozen['configuration'] != scientific_config():
        raise ValueError('R3 frozen configuration mismatch; do not run test')
    if sha256_file(OUT / 'dev.judged.jsonl') != frozen['dev_judged_sha256']:
        raise ValueError('R3 dev results changed after freeze')
    return frozen


def freeze():
    state = obj(OUT / 'dev.state.json')
    if state['completed_n'] != 100 or state['status'] != 'complete':
        raise ValueError('dev100 not complete; cannot freeze yet')
    if (OUT / 'config.freeze.json').exists():
        verify_freeze()
        return
    config = {
        'frozen_at_kst': kst(now()), 'configuration': scientific_config(),
        'dev_n': 100, 'dev_judged_sha256': sha256_file(OUT / 'dev.judged.jsonl'),
        'dev_graph_sha256': sha256_file(OUT / 'dev.graph.jsonl'),
        'dev_gold_sha256': sha256_file(DATASET / 'golden-dev.jsonl'),
        'dev_retrieval_summary_sha256': sha256_file(OUT / 'dev.summary.json'),
        'dev_judge_summary_sha256': sha256_file(OUT / 'dev.judge.summary.json'),
        'test_policy': 'one fixed-config execution; retry errors once, never retune or replace scored rows',
    }
    atomic_json(OUT / 'config.freeze.json', config)
    print('R3 configuration frozen:', config['frozen_at_kst'], flush=True)


def run(args):
    OUT.mkdir(parents=True, exist_ok=True)
    split = args.split
    lock = (OUT / f'{split}.run.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        if split == 'test':
            verify_freeze()  # before even loading a test question
            marker = OUT / 'test.run.started.json'
            if marker.exists():
                raise ValueError('test has already been started; do not execute it again')
        elif (OUT / 'config.freeze.json').exists():
            raise ValueError('dev is frozen; do not change it')
        budget_snapshot(split)
        resources = (f'{kst(now())}\n'
                     + subprocess.check_output(['free', '-g'], text=True)
                     + subprocess.check_output(['df', '-h', str(ROOT)], text=True))
        (OUT / f'{split}.resources.before.txt').write_text(resources, encoding='utf-8')
        if split == 'test':
            atomic_json(marker, {'started_kst': kst(now()),
                        'freeze_sha256': sha256_file(OUT / 'config.freeze.json'),
                        'attempt': 1})
        started = now()
        qs = read_jsonl(DATASET / f'golden-{split}.jsonl')
        ids = {q['id'] for q in qs}
        if len(qs) != SPLIT_SIZE[split] or len(ids) != len(qs):
            raise ValueError('unexpected golden split size')
        graph = KnowledgeGraph(S30 / 'kt.rows.jsonl')
        paths = load_parsed()
        if sha256_file(S30 / 'kt.rows.jsonl') != obj(S30 / 'inputs.json')['knowledge_table']['sha256']:
            raise ValueError('R3 graph snapshot changed')
        cfg = scientific_config()
        atomic_json(OUT / f'{split}.configuration.json', cfg)
        prior = None
        if split == 'dev':
            prior = {'gen': by_id(S30 / 's30.jsonl'), 'judge': by_id(S30 / 's30.judged.jsonl'),
                     'r0': by_id(R0 / 's30.jsonl')}
        completed = by_id(progress_file(split)) if progress_file(split).exists() else {}
        if set(completed) - ids:
            raise ValueError('invalid progress sample')
        client = FullClient(split)
        initial = args.initial
        limit, maximum, stable_count = initial, args.maximum, 0
        waves, reason, available = [], 'waiting_for_R0', {}
        end_by = dt.datetime.fromisoformat(args.until)
        if end_by.tzinfo is None:
            raise ValueError('--until must include a timezone')
        with ThreadPoolExecutor(max_workers=maximum) as pool:
            while True:
                available = available_rows(args.r0, ids)
                for qid, b in completed.items():
                    if qid in available and b['r0_signature'] != dependency_signature(available[qid]):
                        raise ValueError(f'R0 final input changed after evaluation: {qid}')
                if len(completed) == len(qs):
                    reason = 'complete'
                    break
                if STOP_FILE.exists():
                    reason = 'cost_guard_stop'
                    break
                if now() >= end_by:
                    reason = 'deadline'
                    break
                ready = [q for q in qs if q['id'] in available and q['id'] not in completed]
                if split == 'dev' and prior:
                    uncached = []
                    for q in ready:
                        row = reuse_s30(q, available[q['id']], graph, paths, prior)
                        if row is None:
                            uncached.append(q)
                        else:
                            completed[q['id']] = row
                            append_line(progress_file(split), row)
                    ready = uncached
                if not ready:
                    reason = 'waiting_for_R0'
                    publish(split, qs, completed, available, kst(started), reason, waves)
                    print(f'R3 {split}: {len(completed)}/{len(qs)} completed, R0 {len(available)} available', flush=True)
                    time.sleep(10)
                    continue
                wave = ready[:limit]
                before = client.overload
                jobs = [pool.submit(evaluate, q, available[q['id']], graph, paths, client, split)
                        for q in wave]
                outcomes = [f.result() for f in jobs]
                for b in outcomes:
                    completed[b['id']] = b
                    append_line(progress_file(split), b)
                overloaded = client.overload > before
                failures = sum(failed(b) for b in outcomes)
                used = limit
                if overloaded:
                    limit = max(1, limit // 2)
                    stable_count = 0
                elif not failures:
                    stable_count += len(outcomes)
                    if stable_count >= limit:
                        limit = min(maximum, limit * 2)
                        stable_count = 0
                else:
                    stable_count = 0
                record = {'at_kst': kst(now()), 'attempted': len(wave), 'concurrency': used,
                          'next': limit, 'failures': failures, 'overloaded': overloaded}
                waves.append(record)
                append_line(OUT / f'{split}.concurrency.jsonl', record)
                publish(split, qs, completed, available, kst(started), 'running', waves)
                print(f'R3 {split}: generated+judged {len(completed)}/{len(qs)}, '
                      f'R0 {len(available)}, concurrency {used}->{limit}, errors {failures}', flush=True)
        client.finish(split + '.genjudge', started)
        state = publish(split, qs, completed, available, kst(started), reason, waves)
        return 0 if state['completed_n'] == len(qs) else 1
    finally:
        lock.close()


def attach_agent_answer(args):
    """Reuse R0 judged answers for (a), never send a second judge request."""
    split = args.split
    rows = read_jsonl(OUT / f'{split}.agent-answer.jsonl')
    judged = available_rows(args.r0, {r['id'] for r in rows})
    output = []
    for r in rows:
        q = judged.get(r['id'])
        if q is None:
            continue
        if (q.get('answer') or '') != r['answer']:
            raise ValueError(f"R0 judgement answer mismatch: {r['id']}")
        output.append({**r, **{k: q.get(k) for k in ('verdict', 'reason', 'judge_usage', 'judge_err')},
                       'judgement_source': 'R0 JUDGE-v1 (unchanged answer)'})
    write_jsonl(OUT / f'{split}.agent-answer.judged.jsonl', output)
    if output:
        atomic_json(OUT / f'{split}.agent-answer.judge.summary.json', judge_summary(output))
        atomic_json(OUT / f'{split}.agent-answer.summary.json', summarize_retrieval(output))
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='command', required=True)
    r = sub.add_parser('run')
    r.add_argument('split', choices=('dev', 'test'))
    r.add_argument('--r0', type=Path, nargs='+', required=True)
    r.add_argument('--until', required=True, help='ISO time with timezone')
    r.add_argument('--initial', type=int, default=8)
    r.add_argument('--maximum', type=int, default=32)
    sub.add_parser('freeze')
    a = sub.add_parser('attach-agent-answer')
    a.add_argument('split', choices=('dev', 'test'))
    a.add_argument('--r0', type=Path, nargs='+', required=True)
    args = p.parse_args()
    if args.command == 'run':
        if not 1 <= args.initial <= args.maximum <= 32:
            p.error('invalid concurrency')
        return run(args)
    if args.command == 'freeze':
        freeze()
        return 0
    return attach_agent_answer(args)


if __name__ == '__main__':
    raise SystemExit(main())
