"""Loopback OpenAI embedding relay for R1: Qwen-only, request cache and usage ledger.

MinSync calls the HTTP API from a child process; keeping the relay local lets us
observe/cache those requests as well as Node's fetch calls. Traces contain only
numeric counts, hashes and model metadata (no corpus/question/response text).
"""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import pathlib
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from lstrace import trace_llm

MODEL = "text-embedding-v4"
BASE = os.environ.get("QWEN_BASE_URL", "https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1").rstrip("/")
CACHE = pathlib.Path("/home/orca/work/qwen-exp/cache/emb")
LIMIT = int(os.environ.get("AGENT_TOKEN_CAP", "3000000")) or float("inf")
LOCK = threading.RLock()
KEY_LOCKS = {}
ARGS = None
LEDGER = None


def save_atomic(path, value):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
        json.dump(value, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def add_counts(usage, *, cached=False, http=None, text_count=0, chars=0, err=None):
    with LOCK:
        row = {"time": time.time(), "model": MODEL, "cache_hit": cached, "http": http,
               "input_count": text_count, "characters": chars, "usage": usage, "error": err}
        with open(LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def spent_tokens():
    if not LEDGER.exists():
        return 0
    with LOCK:
        return sum((row.get("usage") or {}).get("total_tokens", 0)
                   for line in LEDGER.read_text().splitlines() if line.strip()
                   for row in [json.loads(line)] if not row["cache_hit"])


def shared_budget(action):
    """During evaluation, share agent_eval.mjs's reservation file and lock."""
    budget = ARGS.out / "agent-budget.json"
    if not budget.exists():
        return action(None)
    lock = budget.with_name(budget.name + ".lock")
    deadline = time.monotonic() + 15
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            if time.monotonic() > deadline:
                raise RuntimeError("shared budget lock unavailable")
            time.sleep(.04)
    try:
        state = json.loads(budget.read_text())
        value = action(state)
        save_atomic(budget, state)
        return value
    finally:
        os.close(fd)
        lock.unlink()


def reserve_request(texts):
    estimate = sum(len(t.encode("utf-8")) for t in texts) + 1024
    rid = "embedding-" + uuid.uuid4().hex
    def reserve(budget):
        if budget is None:
            if spent_tokens() + estimate >= LIMIT:
                raise RuntimeError("R1 token limit")
            return None
        if budget["spent"] + budget["unknown_reserved"] + sum(budget["inflight"].values()) + estimate >= LIMIT:
            raise RuntimeError("R1 token limit")
        budget["inflight"][rid] = estimate
        return rid
    return shared_budget(reserve)


def settle_request(rid, usage):
    if rid is None:
        return
    def settle(budget):
        if budget is None:
            return
        reserved = budget["inflight"].pop(rid, 0)
        if isinstance(usage.get("total_tokens"), (int, float)):
            budget["spent"] += usage["total_tokens"]
        else:
            budget["unknown_reserved"] += reserved
    shared_budget(settle)


def text_cache(text):
    # Same key and format as the G1 runner's g_rag_common.Qwen.embed method.
    return CACHE / (hashlib.sha256((MODEL + "\nemb-v1\n" + text).encode()).hexdigest() + ".json")


def read_vector(path):
    if not path.exists():
        return None
    value = json.loads(path.read_text())
    response = value.get("response", value)
    vector = response.get("embedding") or response.get("data", [{}])[0].get("embedding")
    return vector if isinstance(vector, list) and len(vector) == 1024 else None


def embed(texts):
    payload = {"model": MODEL, "input": texts, "dimensions": 1024, "encoding_format": "float"}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256((MODEL + "\nEMB-v1\n" + raw).encode()).hexdigest()
    path = CACHE / (digest + ".json")
    chars = sum(map(len, texts))
    with LOCK:
        lock = KEY_LOCKS.setdefault(digest, threading.Lock())
    with lock:
        if path.exists():
            cached = json.loads(path.read_text())
            if isinstance(cached, dict) and isinstance(cached.get("data"), list):
                add_counts(cached.get("usage", {}), cached=True, http=200, text_count=len(texts), chars=chars)
                return cached
        # The first (indexing) process also has batch-response caches. Reuse
        # identical query text from G1, where available, during evaluation.
        vectors = [read_vector(text_cache(t)) for t in texts]
        if all(vector is not None for vector in vectors):
            add_counts({}, cached=True, http=200, text_count=len(texts), chars=chars)
            return {"object": "list", "model": MODEL, "data": [
                {"index": i, "object": "embedding", "embedding": v} for i, v in enumerate(vectors)],
                "usage": {"prompt_tokens": 0, "total_tokens": 0}}
        if any(vector is not None for vector in vectors):
            # Do not resend text whose per-text cache already exists. Batch
            # responses can mix cached and fresh vectors in original order.
            missing = [i for i, v in enumerate(vectors) if v is None]
            cached_indexes = [i for i, v in enumerate(vectors) if v is not None]
            add_counts({}, cached=True, http=200, text_count=len(cached_indexes),
                       chars=sum(len(texts[i]) for i in cached_indexes))
            response = embed([texts[i] for i in missing])
            for index, item in zip(missing, sorted(response['data'], key=lambda it: it.get('index', 0))):
                vectors[index] = item['embedding']
            return {"object": "list", "model": MODEL, "data": [
                {"index": i, "object": "embedding", "embedding": v} for i, v in enumerate(vectors)],
                "usage": response.get("usage", {})}
        rid = reserve_request(texts)
        req = urllib.request.Request(BASE + "/embeddings", data=raw.encode(), method="POST", headers={
            "Authorization": "Bearer " + os.environ["QWEN_API_KEY"], "Content-Type": "application/json"})
        started = time.time()
        try:
            with urllib.request.urlopen(req, timeout=75) as r:
                response = json.loads(r.read())
                status = r.status
            if len(response.get("data", [])) != len(texts) or any(len(it.get("embedding", [])) != 1024 for it in response["data"]):
                raise ValueError("invalid embedding shape")
            usage = response.get("usage", {})
            save_atomic(path, response)
            for text, item in zip(texts, sorted(response["data"], key=lambda it: it.get("index", 0))):
                save_atomic(text_cache(text), {"model": MODEL, "prompt_version": "emb-v1", "batch_cache": digest,
                    "response": {"model": MODEL, "data": [{"index": 0, "object": "embedding", "embedding": item["embedding"]}]}, "usage": usage})
            settle_request(rid, usage)
            add_counts(usage, http=status, text_count=len(texts), chars=chars)
            trace_id = trace_llm(ARGS.arm, "MinSync embedding", MODEL,
                                 {"request_sha256": digest, "input_count": len(texts), "characters": chars},
                                 {"vector_count": len(texts), "dimensions": 1024, "http": status}, usage,
                                 start=dt.datetime.fromtimestamp(started, dt.timezone.utc), end=dt.datetime.now(dt.timezone.utc),
                                 run_type="embedding", metadata={"relay": "loopback", "elapsed_s": time.time() - started}, extra_tags=("embedding",))
            with LOCK, open(ARGS.out / "embedding-traces.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"request_sha256": digest, "trace_ok": bool(trace_id)}) + "\n")
            return response
        except urllib.error.HTTPError as e:
            settle_request(rid, {})
            add_counts({}, http=e.code, text_count=len(texts), chars=chars, err="http-error")
            raise RuntimeError(f"embedding upstream HTTP {e.code}") from None
        except Exception as e:
            settle_request(rid, {})
            add_counts({}, text_count=len(texts), chars=chars, err=type(e).__name__)
            raise RuntimeError(f"embedding upstream {type(e).__name__}") from None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Neither authorization headers nor request/response bodies are logged.
        pass

    def respond(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.rstrip("/") not in ("/embeddings", "/v1/embeddings", "/v1/v1/embeddings"):
            return self.respond(404, {"error": {"message": "unsupported route"}})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 20_000_000:
                raise ValueError("invalid size")
            body = json.loads(self.rfile.read(size))
            if body.get("model") != MODEL:
                raise ValueError("unsupported model")
            texts = body.get("input")
            if isinstance(texts, str):
                texts = [texts]
            if not isinstance(texts, list) or not texts or any(not isinstance(t, str) for t in texts):
                raise ValueError("invalid text input")
            # DashScope's embedding batch limit is ten. Preserve input order.
            groups = [texts[i:i + 10] for i in range(0, len(texts), 10)]
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                parts = list(pool.map(embed, groups))
            data, usage = [], {"prompt_tokens": 0, "total_tokens": 0}
            for part in parts:
                for item in sorted(part["data"], key=lambda it: it.get("index", 0)):
                    data.append({**item, "index": len(data)})
                for key in usage:
                    usage[key] += part.get("usage", {}).get(key, 0)
            self.respond(200, {"object": "list", "model": MODEL, "data": data, "usage": usage})
        except Exception as e:
            # Error types/status only: upstream errors can quote source text.
            self.respond(502, {"error": {"message": str(e) if isinstance(e, RuntimeError) else type(e).__name__}})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=pathlib.Path, required=True)
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--arm", default="R1")
    ARGS = p.parse_args()
    if not os.getenv("QWEN_API_KEY"):
        raise SystemExit("QWEN_API_KEY missing")
    ARGS.out.mkdir(parents=True, exist_ok=True)
    LEDGER = ARGS.out / "embedding-calls.jsonl"
    class ParallelEmbeddingServer(ThreadingHTTPServer):
        request_queue_size = 128
    server = ParallelEmbeddingServer(("127.0.0.1", ARGS.port), Handler)
    save_atomic(ARGS.out / "embedding-relay.json", {"baseUrl": f"http://127.0.0.1:{server.server_port}/v1", "pid": os.getpid()})
    print(f"{ARGS.arm} embedding relay listening on loopback:{server.server_port}", flush=True)
    server.serve_forever()
