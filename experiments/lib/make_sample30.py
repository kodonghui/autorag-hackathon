# Fixed stratified sample S30 of golden-dev (seed 0): fact 12, relation 6, unanswerable 4, trap 3, summary 3, confidential 2.
import json, random
Q = "/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl"
N = {"fact": 12, "relation": 6, "unanswerable": 4, "trap": 3, "summary": 3, "confidential": 2}
rows = [json.loads(l) for l in open(Q) if l.strip()]
rng = random.Random(0); out = []
for t, n in N.items():
    ids = sorted(r["id"] for r in rows if r["type"] == t); out += rng.sample(ids, n)
print("\n".join(sorted(out)))
