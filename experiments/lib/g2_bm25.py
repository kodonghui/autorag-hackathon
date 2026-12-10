"""G2: Okapi BM25 over the same parsed 1000-char / 200-overlap chunks as G1."""
import argparse
from collections import Counter, defaultdict
import heapq
import math
from pathlib import Path
import re

from g_rag_common import ROOT, STAGING, Qwen, atomic_json, generation_rows, now, prepare_chunks, sha256_file, write_jsonl


OUT = ROOT / 'results' / 'G2'
K1 = 1.5
B = 0.75
WORDS = re.compile(r'[^\W_]+', re.UNICODE)
KOREAN = re.compile(r'[가-힣]+')


def tokenize(text):
    text = text.lower()
    tokens = WORDS.findall(text)
    # Namespace bigrams to distinguish a whole-word token from a derived
    # character token, while adding both as required by the G2 spec.
    for run in KOREAN.findall(text):
        tokens.extend('ko2:' + run[i:i+2] for i in range(len(run)-1))
    return tokens


class BM25:
    def __init__(self, chunks, tokenizer=tokenize):
        self.chunks = chunks
        self.tokenize = tokenizer
        self.postings = defaultdict(list)
        lengths = []
        for i, chunk in enumerate(chunks):
            freq = Counter(self.tokenize(chunk['text']))
            lengths.append(sum(freq.values()))
            for term, count in freq.items():
                self.postings[term].append((i, count))
        self.n = len(lengths)
        self.avgdl = sum(lengths) / self.n
        self.norm = [K1 * (1 - B + B * dl / self.avgdl) for dl in lengths]
        # Positive Okapi BM25 IDF (log1p form; no ad hoc stopword removal).
        self.idf = {term: math.log1p((self.n - len(posting) + .5)/(len(posting) + .5))
                    for term, posting in self.postings.items()}

    def score(self, query):
        scores = [0.0] * self.n
        for term, qtf in Counter(self.tokenize(query)).items():
            if term not in self.postings:
                continue
            idf = self.idf[term] * qtf
            for i, tf in self.postings[term]:
                scores[i] += idf * tf * (K1 + 1) / (tf + self.norm[i])
        return scores

    def retrieve(self, query):
        scores = self.score(query)
        top = heapq.nlargest(5, range(self.n), key=lambda i: (scores[i], -i))
        return [self.chunks[i] for i in top]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sample', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workers', type=int, default=4)
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    start = now()
    client = Qwen('G2', args.out.parent)
    chunks, n_docs = prepare_chunks()
    path = OUT / 'chunks.jsonl'
    write_jsonl(path, chunks)
    bm25 = BM25(chunks)
    atomic_json(OUT / 'index.json', {'parsed_documents': n_docs, 'chunks': len(chunks),
                'chunk_size': 1000, 'chunk_overlap': 200, 'staging_sha256': sha256_file(STAGING),
                'chunks_sha256': sha256_file(path), 'k1': K1, 'b': B,
                'idf': 'log(1+(N-df+0.5)/(df+0.5))', 'avgdl': bm25.avgdl,
                'vocabulary': len(bm25.postings), 'empty_parsed_documents': n_docs-len({c['doc'] for c in chunks})})
    print(f'G2: {n_docs} parsed documents / {len(chunks)} chunks', flush=True)
    client.finish(args.out.stem + '.index', start)
    generation_rows('G2', args.out, args.sample, bm25.retrieve, args.workers)


if __name__ == '__main__':
    main()
