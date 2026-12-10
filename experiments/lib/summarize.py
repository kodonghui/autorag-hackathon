# Summarize an eval_retrieve-style jsonl (id,type,gold,docs,hit,need,ms,err) into the baseline metrics.
import json, sys, statistics
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
ev = [r for r in rows if r["need"] > 0]
by = {}
for r in ev:
    b = by.setdefault(r["type"], {"n": 0, "all": 0, "any": 0}); b["n"] += 1
    b["all"] += r["hit"] == r["need"]; b["any"] += r["hit"] > 0
print(json.dumps({"questions": len(rows), "with_evidence": len(ev),
  "all_found": sum(r["hit"] == r["need"] for r in ev), "any_found": sum(r["hit"] > 0 for r in ev),
  "evidence_recall": round(sum(r["hit"] for r in ev) / max(1, sum(r["need"] for r in ev)), 3),
  "ms_median": statistics.median(r["ms"] for r in rows), "errors": sum(bool(r.get("err")) for r in rows),
  "by_type": by}, ensure_ascii=False, indent=1))
