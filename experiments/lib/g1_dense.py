"""G1: text-embedding-v4, fixed overlapping 1000-character chunks, cosine top 5."""
import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import heapq
import json
import math
import os
from pathlib import Path
import tempfile
import time

from g_rag_common import (EMBED_MODEL, GOLDEN, Qwen, ROOT, STAGING, atomic_json,
                          generation_rows, now, prepare_chunks, questions,
                          read_jsonl, sha256_file, write_jsonl)


DIMENSIONS = 1024
OUT = ROOT / 'results' / 'G1'


def batched(values, size=10):
    return [values[i:i+size] for i in range(0, len(values), size)]


def chunk_index(client, workers):
    start = now()
    OUT.mkdir(parents=True, exist_ok=True)
    chunk_path = OUT / 'chunks.jsonl'
    vector_path = OUT / 'vectors.f32'
    meta_path = OUT / 'index.json'
    chunks, n_docs = prepare_chunks()
    write_jsonl(chunk_path, chunks)
    chunk_sha = sha256_file(chunk_path)
    provenance = {'model': EMBED_MODEL, 'dimensions': DIMENSIONS,
                  'parsed_documents': n_docs, 'chunks': len(chunks),
                  'distinct_chunk_texts': len({c['text'] for c in chunks}),
                  'chunk_size': 1000, 'chunk_overlap': 200,
                  'staging_sha256': sha256_file(STAGING), 'chunks_sha256': chunk_sha,
                  'empty_parsed_documents': n_docs - len({c['doc'] for c in chunks})}
    if meta_path.exists() and vector_path.exists():
        existing = json.loads(meta_path.read_text(encoding='utf-8'))
        if all(existing.get(k) == v for k, v in provenance.items()) and vector_path.stat().st_size == len(chunks)*DIMENSIONS*4 and existing.get('vectors_sha256') == sha256_file(vector_path):
            return chunks, vector_path, provenance, True
    # Deduplicate byte-identical input texts globally so parallel batches never
    # issue redundant paid requests for the same text.
    distinct = list(dict.fromkeys(c['text'] for c in chunks))
    batches = batched(distinct)
    vectors = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(client.embed, batch): batch for batch in batches}
        for done, future in enumerate(as_completed(futures), 1):
            batch = futures[future]
            vectors.update(zip(batch, future.result()))
            if done % 10 == 0 or done == len(batches):
                print(f'G1 embeddings: {done}/{len(batches)} batches', flush=True)
    fd, tmp = tempfile.mkstemp(prefix='.vectors.', dir=OUT)
    try:
        with os.fdopen(fd, 'wb') as f:
            for chunk in chunks:
                array('f', vectors[chunk['text']]).tofile(f)
        os.replace(tmp, vector_path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    metadata = dict(provenance, vectors_sha256=sha256_file(vector_path),
                    vectors_bytes=vector_path.stat().st_size,
                    vector_format='native float32, 1024 values per chunk in JSONL order')
    atomic_json(meta_path, metadata)
    return chunks, vector_path, metadata, False


def dense_retriever(client, chunks, vector_path, sample, workers):
    flat = array('f')
    with vector_path.open('rb') as f:
        flat.fromfile(f, len(chunks) * DIMENSIONS)
    vecs = [flat[i:i+DIMENSIONS] for i in range(0, len(flat), DIMENSIONS)]
    norms = [math.sqrt(math.sumprod(v, v)) for v in vecs]
    if any(n == 0 or not math.isfinite(n) for n in norms):
        raise ValueError('zero or nonfinite corpus vector')
    texts = list(dict.fromkeys(row['question'] for row in questions(sample)))
    queries = {}

    def embed_batch(batch):
        start = time.perf_counter()
        vectors = client.embed(batch)
        ms = (time.perf_counter() - start) * 1000
        return {text: (vector, ms) for text, vector in zip(batch, vectors)}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for partial in pool.map(embed_batch, batched(texts)):
            queries.update(partial)

    def retrieve(text):
        query, ms = queries[text]
        norm = math.sqrt(math.sumprod(query, query))
        if not norm or not math.isfinite(norm):
            raise ValueError('zero or nonfinite query vector')
        # Deterministic tie breaking: ascending chunk ID for equal cosine.
        top = heapq.nlargest(5, range(len(vecs)),
                             key=lambda i: (math.sumprod(vecs[i], query) / (norms[i]*norm), -i))
        return [chunks[i] for i in top], ms

    return retrieve


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sample', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--embedding-workers', type=int, default=4)
    args = p.parse_args()
    start = now()
    index_client = Qwen('G1', OUT)
    try:
        chunks, vector_path, metadata, reused = chunk_index(index_client, args.embedding_workers)
        print(f'G1: {metadata["parsed_documents"]} parsed documents / {len(chunks)} chunks; index_reused={reused}', flush=True)
    finally:
        index_client.finish(args.out.stem + '.index', start)
    start = now()
    client = Qwen('G1', args.out.parent)
    try:
        retrieve = dense_retriever(client, chunks, vector_path, args.sample, args.embedding_workers)
        generation_rows('G1', args.out, args.sample, retrieve, args.workers, client)
    finally:
        client.finish(args.out.stem + '.generate', start)


if __name__ == '__main__':
    main()
