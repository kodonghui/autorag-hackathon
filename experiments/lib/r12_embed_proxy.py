"""Loopback OpenAI embedding relay for R1: Qwen-only, request cache and usage ledger.

MinSync calls the HTTP API from a child process; keeping the relay local lets us
observe/cache those requests as well as Node's fetch calls. Traces contain only
numeric counts, hashes and model metadata (no corpus/question/response text).
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from lstrace import trace_llm

MODEL = "text-embedding-v4"
BASE = "https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
CACHE = pathlib.Path("/home/orca/work/qwen-exp/cache/emb")
LIMIT = 3_000_000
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
        # Conservative character-based bound before each request; actual usage is logged.
        if spent_tokens() + sum(len(t.encode("utf-8")) for t in texts) >= LIMIT:
            raise RuntimeError("R1 token limit")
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
            add_counts(usage, http=status, text_count=len(texts), chars=chars)
            trace_id = trace_llm("R1", "MinSync embedding", MODEL,
                                 {"request_sha256": digest, "input_count": len(texts), "characters": chars},
                                 {"vector_count": len(texts), "dimensions": 1024, "http": status}, usage,
                                 metadata={"relay": "loopback", "elapsed_s": time.time() - started}, extra_tags=("embedding",))
            with LOCK, open(ARGS.out / "embedding-traces.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"request_sha256": digest, "trace_ok": bool(trace_id)}) + "\n")
            return response
        except urllib.error.HTTPError as e:
            add_counts({}, http=e.code, text_count=len(texts), chars=chars, err="http-error")
            raise RuntimeError(f"embedding upstream HTTP {e.code}") from None
        except Exception as e:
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
    ARGS = p.parse_args()
    if not os.getenv("QWEN_API_KEY"):
        raise SystemExit("QWEN_API_KEY missing")
    ARGS.out.mkdir(parents=True, exist_ok=True)
    LEDGER = ARGS.out / "embedding-calls.jsonl"
    server = ThreadingHTTPServer(("127.0.0.1", ARGS.port), Handler)
    save_atomic(ARGS.out / "embedding-relay.json", {"baseUrl": f"http://127.0.0.1:{server.server_port}/v1", "pid": os.getpid()})
    print(f"R1 embedding relay listening on loopback:{server.server_port}", flush=True)
    server.serve_forever()
