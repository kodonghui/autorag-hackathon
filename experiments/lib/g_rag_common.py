"""Shared standard-library runtime for G1/G2 and the fixed common judge.

Qwen credentials are read only from QWEN_API_KEY. A successful response is
cached atomically before its result is consumed. Usage and call logs contain
only counts/IDs, not prompts, credentials, or model answers.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request


LIB = Path(__file__).resolve().parent
ROOT = Path('/home/orca/work/qwen-exp')
DATASET = Path('/home/orca/data/bootcamp-dummynator-scale')
STAGING = Path('/home/orca/work/qwen-prep/index/bootcamp1062/ws/.autorag/.minsync-autorag-staging.json')
GOLDEN = DATASET / 'golden-dev.jsonl'
EMBED_MODEL = 'text-embedding-v4'
GEN_MODEL = 'qwen3.7-plus'
JUDGE_MODEL = 'qwen3.8-max'
BASE_URL = os.environ.get('QWEN_BASE_URL', 'https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1')
TOKEN_LIMIT = 3_000_000
KST = dt.timezone(dt.timedelta(hours=9))
USAGE_FIELDS = ('calls', 'cached_hits', 'prompt_tokens', 'completion_tokens', 'total_tokens')


def now():
    return dt.datetime.now(dt.timezone.utc)


def kst(t):
    return t.astimezone(KST).isoformat(timespec='milliseconds')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def atomic_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f'.{path.name}.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def atomic_json(path, obj):
    atomic_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def write_jsonl(path, rows):
    atomic_text(path, ''.join(canonical(row) + '\n' for row in rows))


def read_jsonl(path):
    with Path(path).open(encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def questions(sample=None):
    rows = read_jsonl(GOLDEN)
    if sample is None:
        return rows
    ids = Path(sample).read_text(encoding='utf-8').split()
    by_id = {row['id']: row for row in rows}
    if len(ids) != len(set(ids)) or set(ids) - by_id.keys():
        raise ValueError('sample contains duplicate or unknown question IDs')
    return [by_id[qid] for qid in ids]


def gold_files(row):
    return sorted({ev['file'].lstrip('/') for ev in row['evidence']})


def read_prompts():
    text = (LIB / 'prompts.md').read_text(encoding='utf-8')
    blocks = re.findall(r'^```\n(.*?)\n```$', text, flags=re.M | re.S)
    if len(blocks) != 4:
        raise ValueError('prompts.md must contain four fixed blocks')
    return blocks


GEN_SYSTEM, _, JUDGE_SYSTEM, JUDGE_USER = read_prompts()


def gen_messages(question, chunks):
    evidence = '\n'.join(f'({i}) {chunk["doc"]}\n{chunk["text"]}'
                         for i, chunk in enumerate(chunks, 1))
    return [{'role': 'system', 'content': GEN_SYSTEM},
            {'role': 'user', 'content': f'[근거]\n{evidence}\n\n[질문]\n{question}'}]


def judge_messages(question, model_answer):
    user = JUDGE_USER.replace('<type>', question['type']).replace('<question>', question['question'])
    user = user.replace('<answer>', question['answer']).replace('<model answer>', model_answer)
    return [{'role': 'system', 'content': JUDGE_SYSTEM}, {'role': 'user', 'content': user}]


def cache_key(model, version, input_text):
    return hashlib.sha256((model + '\n' + version + '\n' + input_text).encode('utf-8')).hexdigest()


class SafeAPIError(RuntimeError):
    """Error whose string never includes raw provider response or credentials."""


class Qwen:
    """Cached client; token guard/usage accounting shared by all its threads."""

    def __init__(self, arm, result_dir=None):
        self.arm = arm
        self.result_dir = Path(result_dir or ROOT / 'results' / arm)
        self.result_dir.mkdir(parents=True, exist_ok=True)
        self.cache = ROOT / 'cache' / arm
        self.emb_cache = ROOT / 'cache' / 'emb'
        self.key = os.environ.get('QWEN_API_KEY')
        if not self.key:
            raise SafeAPIError('QWEN_API_KEY is unset')
        self.base = os.environ.get('QWEN_BASE_URL', BASE_URL).rstrip('/')
        self.usage_file = self.result_dir / 'usage.json'
        self.lock = threading.RLock()
        self.local_usage = {}
        self.reserved = 0
        self.trace_counts = {'succeeded': 0, 'failed': 0, 'skipped': 0}
        self.trace_pool = ThreadPoolExecutor(max_workers=8)
        self.trace_futures = []
        self.trace_enabled = bool(os.environ.get('LANGSMITH_API_KEY'))
        self.events_path = self.result_dir / 'qwen.calls.jsonl'

    def _read_usage(self):
        try:
            return json.loads(self.usage_file.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}

    def _bump(self, model, calls=0, cached_hits=0, usage=None):
        usage = usage or {}
        prompt_tokens = usage.get('prompt_tokens', usage.get('input_tokens', 0)) or 0
        # The documented native DashScope embedding response only reports
        # total_tokens: all of those tokens are input tokens.
        if model == EMBED_MODEL and 'prompt_tokens' not in usage and 'input_tokens' not in usage:
            prompt_tokens = usage.get('total_tokens', 0) or 0
        delta = {'calls': calls, 'cached_hits': cached_hits,
                 'prompt_tokens': int(prompt_tokens),
                 'completion_tokens': int(usage.get('completion_tokens', 0) or 0),
                 'total_tokens': int(usage.get('total_tokens', 0) or 0)}
        with self.lock, (self.result_dir / 'usage.lock').open('a') as lockfile:
            fcntl.flock(lockfile, fcntl.LOCK_EX)
            aggregate = self._read_usage()
            for dataset in (aggregate, self.local_usage):
                row = dataset.setdefault(model, {field: 0 for field in USAGE_FIELDS})
                for field, amount in delta.items():
                    row[field] = int(row.get(field, 0) or 0) + amount
            atomic_json(self.usage_file, aggregate)
            fcntl.flock(lockfile, fcntl.LOCK_UN)

    def _event(self, **event):
        with self.lock, self.events_path.open('a', encoding='utf-8') as f:
            f.write(canonical({'at': kst(now()), **event}) + '\n')

    def _reserve(self, tokens):
        with self.lock:
            used = sum(int(x.get('total_tokens', 0) or 0) for x in self._read_usage().values())
            if used + self.reserved + tokens > TOKEN_LIMIT:
                raise SafeAPIError('arm token limit guard (3,000,000)')
            self.reserved += tokens

    def _release(self, tokens):
        with self.lock:
            self.reserved -= tokens

    def _trace(self, model, version, payload, response, start, end, error, cache_id):
        # Full-text masking is deliberately stricter than regex-only PII masking.
        # The trace retains metadata, timings and usage, not raw user/document text.
        with self.lock:
            if not self.trace_enabled or self.trace_counts['failed'] >= 3:
                self.trace_counts['skipped'] += 1
                return
        try:
            from lstrace import trace_llm
            is_embedding = version.startswith('emb-')
            values = payload.get('input', [])
            if isinstance(values, dict):
                values = values.get('texts', [])
            inputs = {'prompt_version': version, 'input': '[MASKED]',
                      'input_count': len(values) if is_embedding else 1}
            outputs = {'output': '[MASKED]'} if response is not None else {}
            base_arm = self.arm.split('-', 1)[0]
            extra_tags = (base_arm,) if base_arm != self.arm else ()
            trace_usage = dict(response.get('usage') or {}) if response else None
            if is_embedding and trace_usage and 'prompt_tokens' not in trace_usage:
                trace_usage['prompt_tokens'] = trace_usage.get('input_tokens', trace_usage.get('total_tokens', 0))
            result = trace_llm(self.arm, version, model, inputs, outputs,
                               usage=trace_usage,
                               start=start, end=end, error=error,
                               run_type='embedding' if is_embedding else 'llm',
                               metadata={'cache_id': cache_id}, extra_tags=extra_tags)
        except Exception as exc:
            # Do not print arbitrary exception strings (may include credentials).
            print(f'[trace] {type(exc).__name__}', file=sys.stderr, flush=True)
            result = None
        with self.lock:
            self.trace_counts['succeeded' if result else 'failed'] += 1

    def _request(self, endpoint, model, version, payload, target, reserve):
        # Cache identity is the target filename, derived from the fixed spec.
        if target.exists():
            obj = json.loads(target.read_text(encoding='utf-8'))
            if 'response' not in obj:
                raise SafeAPIError('unrecognized response cache format')
            self._bump(model, cached_hits=1)
            self._event(model=model, version=version, cache_id=target.stem, cache_hit=True)
            return obj['response'], True
        from qwen_quota_guard import STOP, detect
        if STOP.exists():
            raise SafeAPIError('Qwen quota stop')
        raw = canonical(payload).encode('utf-8')
        # A network retry is counted as a new actual call. Failures are audited,
        # not treated as reusable successful responses.
        for attempt in range(5):
            if STOP.exists():
                raise SafeAPIError('Qwen quota stop')
            self._reserve(reserve)
            self._bump(model, calls=1)
            start = now()
            response = None
            err = None
            retryable = False
            try:
                request = urllib.request.Request(self.base + endpoint, data=raw,
                    headers={'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'}, method='POST')
                with urllib.request.urlopen(request, timeout=120) as r:
                    response = json.load(r)
                if not isinstance(response, dict) or 'error' in response:
                    err = 'provider error response'
                else:
                    usage = response.get('usage') or {}
                    # Store the original response, including usage, immediately.
                    atomic_json(target, {'model': model, 'prompt_version': version,
                                         'response': response, 'usage': usage})
                    self._bump(model, usage=usage)
            except urllib.error.HTTPError as exc:
                err = f'HTTP {exc.code}'
                retryable = exc.code == 429 or 500 <= exc.code < 600
                exhausted = detect(exc.code, exc.read(65536), self.arm)
                if exhausted:
                    retryable = False
                    err = 'Qwen quota stop'
                exc.close()
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as exc:
                err = type(exc).__name__
                retryable = True
            finally:
                end = now()
                self._release(reserve)
                self._event(model=model, version=version, cache_id=target.stem,
                            cache_hit=False, attempt=attempt + 1, err=err,
                            ms=(end - start).total_seconds() * 1000,
                            usage=(response or {}).get('usage', {}) if isinstance(response, dict) else {})
                self.trace_futures.append(self.trace_pool.submit(
                    self._trace, model, version, payload, response, start, end, err, target.stem))
            if err is None:
                return response, False
            if not retryable or attempt == 4:
                raise SafeAPIError(err)
            time.sleep(min(2 ** attempt, 16))
        raise AssertionError('unreachable retry loop')

    def chat(self, model, version, messages):
        text = canonical(messages)
        target = self.cache / (cache_key(model, version, text) + '.json')
        payload = {'model': model, 'messages': messages, 'temperature': 0, 'enable_thinking': False}
        # UTF-8 bytes are a conservative input estimate; reserve 8192 more for
        # the completion (guard only, not a request parameter or measured usage).
        response, cached = self._request('/chat/completions', model, version, payload, target,
                                         len(text.encode('utf-8')) + 8192)
        try:
            answer = response['choices'][0]['message']['content']
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError()
        except (IndexError, KeyError, TypeError, ValueError):
            raise SafeAPIError('invalid chat response') from None
        return answer, response.get('usage', {}), cached

    def _emb_key(self, text):
        return self.emb_cache / (cache_key(EMBED_MODEL, 'emb-v1', text) + '.json')

    def _read_embedding(self, path):
        obj = json.loads(path.read_text(encoding='utf-8'))
        # The per-text cache format exposes a normal one-item embedding response.
        # Accept both that shape and a flat embedding for cross-arm use.
        response = obj.get('response', obj)
        vector = response.get('embedding')
        if vector is None:
            vector = response['data'][0]['embedding']
        if len(vector) != 1024 or not all(math.isfinite(x) for x in vector):
            raise SafeAPIError('invalid cached embedding')
        return vector

    def embed(self, texts):
        """At most ten texts; per-text shared cache + original batch response."""
        if not 1 <= len(texts) <= 10:
            raise ValueError('embedding batch must contain 1-10 texts')
        vectors = {}
        missing = []
        hits = 0
        for text in dict.fromkeys(texts):
            p = self._emb_key(text)
            if p.exists():
                vectors[text] = self._read_embedding(p)
                hits += 1
            else:
                missing.append(text)
        # A repeated identical text within the batch reuses the same vector.
        hits += len(texts) - len(set(texts))
        if hits:
            self._bump(EMBED_MODEL, cached_hits=hits)
            self._event(model=EMBED_MODEL, version='emb-v1', cache_hit=True, count=hits)
        if missing:
            # Store the batch response separately; per-text projections never
            # charge the batch tokens repeatedly. A batch cache also allows
            # recovery after interruption during per-text cache writes.
            batch_key = cache_key(EMBED_MODEL, 'emb-v1', canonical(missing))
            response, _ = self._request('/embeddings', EMBED_MODEL, 'emb-v1',
                {'model': EMBED_MODEL, 'input': missing, 'dimensions': 1024},
                self.emb_cache / 'batches' / (batch_key + '.json'),
                sum(len(t.encode('utf-8')) for t in missing) + 1024)
            try:
                data = sorted(response['data'], key=lambda item: item['index'])
                if len(data) != len(missing) or [item['index'] for item in data] != list(range(len(missing))):
                    raise ValueError()
                for text, item in zip(missing, data):
                    vector = item['embedding']
                    if len(vector) != 1024 or not all(math.isfinite(x) for x in vector):
                        raise ValueError()
                    entry = {'model': EMBED_MODEL, 'prompt_version': 'emb-v1', 'batch_cache': batch_key,
                             'response': {'model': response.get('model', EMBED_MODEL),
                                          'data': [{'index': 0, 'object': 'embedding', 'embedding': vector}]},
                             'usage': response.get('usage', {})}
                    atomic_json(self._emb_key(text), entry)
                    vectors[text] = vector
            except (IndexError, KeyError, TypeError, ValueError):
                raise SafeAPIError('invalid embedding response') from None
        return [vectors[text] for text in texts]

    def finish(self, phase, started):
        self.trace_pool.shutdown(wait=True)
        # Per phase snapshots allow S30/F100 to be reported separately while
        # usage.json remains the total actual billed-token usage of the arm.
        result = {'phase': phase, 'start_kst': kst(started), 'end_kst': kst(now()),
                  'wall_seconds': (now() - started).total_seconds(),
                  'usage': self.local_usage, 'tracing': self.trace_counts}
        atomic_json(self.result_dir / (phase + '.timing.json'), result)
        return result


def prepare_chunks():
    """Reuse exact parsed markdown; deterministic 1000-character windows, stride 800."""
    chunks = []
    raw = json.loads(STAGING.read_text(encoding='utf-8'))['entries']
    for name, entry in sorted(raw.items()):
        if not name.startswith('/documents/'):
            raise ValueError('unexpected staging key')
        path = Path(entry['outputPath'])
        if not path.is_absolute():
            path = STAGING.parent / path
        if path.suffix != '.md':
            raise ValueError('expected already-parsed .md file')
        content = path.read_text(encoding='utf-8')
        for start in range(0, len(content), 800):
            text = content[start:start + 1000]
            chunks.append({'id': len(chunks), 'doc': name.lstrip('/'), 'start': start, 'text': text})
            if start + 1000 >= len(content):
                break
    return chunks, len(raw)


def generation_rows(arm, out, sample, retrieve, workers=4, client=None):
    """Run fixed top-5 retrieval + GEN-v1 and atomically write ordered JSONL."""
    out = Path(out)
    phase = out.stem + '.generate'
    started = now()
    owned = client is None
    client = client or Qwen(arm, out.parent)
    rows = questions(sample)

    def one(q):
        t = time.perf_counter()
        gold = gold_files(q)
        docs, selected, answer, usage, err = [], [], '', {}, None
        cached = False
        query_ms = 0.0
        try:
            fetched = retrieve(q['question'])
            # G1 embeds questions in batches of ten before ranking. Include
            # measured query-embedding batch latency in that question's timing.
            query_ms = 0.0
            if isinstance(fetched, tuple):
                selected, query_ms = fetched
            else:
                selected = fetched
            if len(selected) != 5:
                raise ValueError('expected five retrieved chunks')
            docs = list(dict.fromkeys(c['doc'] for c in selected))
            retrieval_ms = query_ms + (time.perf_counter() - t) * 1000
            answer, usage, cached = client.chat(GEN_MODEL, 'GEN-v1', gen_messages(q['question'], selected))
        except Exception as exc:
            err = str(exc) if isinstance(exc, SafeAPIError) else type(exc).__name__
            retrieval_ms = (time.perf_counter() - t) * 1000
            print(f'{arm} {q["id"]}: {err}', file=sys.stderr, flush=True)
        return {'id': q['id'], 'type': q['type'], 'gold': gold, 'docs': docs,
                'hit': len(set(gold) & set(docs)), 'need': len(gold),
                'ms': (time.perf_counter() - t) * 1000 + query_ms, 'retrieval_ms': retrieval_ms,
                'err': err, 'answer': answer, 'usage': usage, 'cache_hit': cached,
                'chunks': [{k: c[k] for k in ('id', 'doc', 'start')} for c in selected]}

    try:
        result = [None] * len(rows)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(one, q): i for i, q in enumerate(rows)}
            for done, future in enumerate(as_completed(futures), 1):
                result[futures[future]] = future.result()
                if done % 5 == 0 or done == len(rows):
                    print(f'{arm} {out.stem}: generated {done}/{len(rows)}', flush=True)
        write_jsonl(out, result)
        return result
    finally:
        if owned:
            client.finish(phase, started)
