"""Verify that Arm A's exports agree with golden-dev and contain complete retrievals."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(values):
    return list(dict.fromkeys(values))


def aligned(rows, golden, label):
    require(len(rows) == len(golden), f"{label}: question count mismatch")
    require(
        [r["id"] for r in rows] == [q["id"] for q in golden],
        f"{label}: id coverage/order mismatch",
    )
    for row, question in zip(rows, golden):
        require(row["type"] == question["type"], f"{label}: wrong type for {row['id']}")
        require(
            row["gold"] == unique(e["file"] for e in question.get("evidence", [])),
            f"{label}: wrong gold for {row['id']}",
        )


def valid_doc(doc, dataset):
    return (
        isinstance(doc, str)
        # The source corpus also contains documents/공통보고/; retain these real
        # document paths rather than filtering retrieval results to PJ-* only.
        and doc.startswith("documents/")
        and ".." not in Path(doc).parts
        and (dataset / doc).is_file()
    )


def validate_scoring(rows, golden, dataset, k, label):
    aligned(rows, golden, label)
    for row in rows:
        docs = row["docs"]
        require(docs == unique(docs) and len(docs) <= k, f"{label}: invalid docs for {row['id']}")
        require(all(valid_doc(d, dataset) for d in docs), f"{label}: unknown document for {row['id']}")
        require(row["need"] == len(row["gold"]), f"{label}: incorrect need for {row['id']}")
        require(row["hit"] == sum(g in docs for g in row["gold"]), f"{label}: incorrect hit for {row['id']}")
        require(isinstance(row["ms"], (int, float)) and math.isfinite(row["ms"]) and row["ms"] >= 0,
                f"{label}: invalid latency for {row['id']}")
        require(row["err"] is None and not row.get("unsearched") and not row.get("diag"),
                f"{label}: incomplete retrieval for {row['id']}")


def file_digest(path):
    with path.open("rb") as f:
        digest = sha256()
        for block in iter(lambda: f.read(2**20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--previous-top5", type=Path)
    parser.add_argument("--candidates-only", action="store_true")
    args = parser.parse_args()
    golden_file = args.dataset / "golden-dev.jsonl"
    golden = read_jsonl(golden_file)
    require(len(golden) == 100 and len({q["id"] for q in golden}) == 100, "wrong dev question set")
    require(sum(bool(q.get("evidence")) for q in golden) == 85, "wrong evidence question count")

    cands_file = args.results / "dev.cands50.jsonl"
    top50_file = args.results / "dev.top50.jsonl"
    cands = read_jsonl(cands_file)
    top50 = read_jsonl(top50_file)
    aligned(cands, golden, "candidates")
    validate_scoring(top50, golden, args.dataset, 50, "top50")
    for row, scored in zip(cands, top50):
        require(set(row) == {"id", "type", "gold", "cands"}, f"unexpected fields for {row['id']}")
        candidates = row["cands"]
        require(len(candidates) <= 50, f"too many chunks for {row['id']}")
        for rank, chunk in enumerate(candidates, 1):
            require(set(chunk) == {"doc", "chunk_text", "score", "rank"}, f"unexpected chunk fields for {row['id']}")
            require(chunk["rank"] == rank, f"invalid rank for {row['id']}")
            require(valid_doc(chunk["doc"], args.dataset), f"unknown candidate document for {row['id']}")
            require(isinstance(chunk["chunk_text"], str) and chunk["chunk_text"].strip(),
                    f"empty or invalid chunk text for {row['id']}")
            score = chunk["score"]
            require(type(score) in (int, float) and math.isfinite(score), f"invalid score for {row['id']}")
        require(scored["docs"] == unique(c["doc"] for c in candidates),
                f"top50 docs not derived from candidate rank order for {row['id']}")

    result = {
        "status": "passed",
        "questions": len(golden),
        "with_evidence": sum(bool(q.get("evidence")) for q in golden),
        "candidate_rows": len(cands),
        "total_candidates": sum(len(r["cands"]) for r in cands),
        "candidate_count_distribution": dict(sorted(Counter(len(r["cands"]) for r in cands).items())),
        "unique_document_count_distribution_at_50": dict(sorted(Counter(len(r["docs"]) for r in top50).items())),
        "unique_candidate_documents": len({c["doc"] for r in cands for c in r["cands"]}),
        "unique_non_project_candidate_documents": len({
            c["doc"] for r in cands for c in r["cands"] if not c["doc"].startswith("documents/PJ-")
        }),
        "non_project_candidate_chunks": sum(
            not c["doc"].startswith("documents/PJ-") for r in cands for c in r["cands"]
        ),
        "evidence_files_total": sum(r["need"] for r in top50),
        "evidence_files_found_at_50": sum(r["hit"] for r in top50),
        "sha256": {str(p): file_digest(p) for p in (golden_file, cands_file, top50_file)},
    }
    if not args.candidates_only:
        top5_file = args.results / "dev.top5.jsonl"
        top5 = read_jsonl(top5_file)
        validate_scoring(top5, golden, args.dataset, 5, "top5")
        result["top5_rows"] = len(top5)
        result["unique_document_count_distribution_at_5"] = dict(sorted(Counter(len(r["docs"]) for r in top5).items()))
        result["evidence_files_found_at_5"] = sum(r["hit"] for r in top5)
        result["sha256"][str(top5_file)] = file_digest(top5_file)
        if args.previous_top5:
            previous = read_jsonl(args.previous_top5)
            validate_scoring(previous, golden, args.dataset, 5, "previous top5")
            result["previous_top5_path"] = str(args.previous_top5)
            result["same_ranked_docs_as_previous_top5"] = sum(a["docs"] == b["docs"] for a, b in zip(top5, previous))
            result["same_hit_count_as_previous_top5"] = sum(a["hit"] == b["hit"] for a, b in zip(top5, previous))
            result["sha256"][str(args.previous_top5)] = file_digest(args.previous_top5)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
