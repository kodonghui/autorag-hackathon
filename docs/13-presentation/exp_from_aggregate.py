# 실험 결과표(aggregate.json, 실험 리드)를 덱이 읽는 exp-results.json으로 옮김. 값은 그대로 옮기고 새로 만들지 않음.
# 쓰는 법(저장소 루트에서):
#   python3 -I docs/13-presentation/exp_from_aggregate.py <aggregate.json>                    # 미리 보기만
#   python3 -I docs/13-presentation/exp_from_aggregate.py <aggregate.json> --write            # 값까지 옮김
#   python3 -I docs/13-presentation/exp_from_aggregate.py <aggregate.json> --write --structure-only
#        # 칸 이름·구성(components)·문항 수만 옮김(정답률·구간·짝 비교·사용량은 비움)
#   옵션: --split all|test|dev(기본 select.question_set) --stage2-key "<2단계 칸>" --from-arm "<1단계 칸 label>"
#   2단계: results에 없으면 aggregate.json의 qwen4 절(qwen4[키].splits, selection.selected, paired_original)에서 읽음
#   그다음 python3 -I docs/13-presentation/build_final.py
# 칸: results의 모든 칸 중 답을 만든 칸(이름에 retrieval·reference가 있거나 'A /'로 시작하는 검색만 칸, 문항 수 0인 칸은 뺌).
# 묶음: 이름에 -K·-X가 있으면 Kiwi, G로 시작하면 일반 RAG, 나머지는 AutoRAG Agent.
# 칸마다 results[칸][split]: accuracy{k,n,rate,ci95} → correct, n, acc(%), ci(%) · target_n
#   paired.accuracy{baseline, paired_n, up, down, delta_pp, p_exact} → paired(기준 칸과 같은 문항 ID 짝일 때만)
#   results[칸].components → components(괄호 안 구성, 글 그대로)
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "exp-results.json"


def pct(x):
    return None if x is None else round(float(x) * 100, 4)


def answer_arm(key, r):
    return not (key.startswith("A /") or "retrieval" in key or "reference" in key) and (r.get("target_n") or 0) > 0


def group(key):
    code = key.split()[0]
    return "k" if code.endswith(("-K", "-X")) else ("g" if code.startswith("G") else "r")


def cell(r, base_key, structure):
    m = r.get("accuracy") or {}
    out = {"target_n": r.get("target_n"), "n": m.get("n"),
           "status": "완료" if m.get("n") and m.get("n") == r.get("target_n") else ("미완" if m.get("n") else "시작 전")}
    if structure:
        out.update({"correct": None, "acc": None, "ci": None, "failures": None, "paired": None})
        return out
    ha = r.get("hit_any") or {}
    out["partial_incl"] = round((m["k"] + r["partial"]) / m["n"] * 100, 4) if (m.get("n") and r.get("partial") is not None) else None  # 정답 + 부분 정답
    out["hit_any"] = pct(ha.get("rate"))  # 근거 문서를 하나라도 찾은 비율(근거 문서가 있는 문항 중)
    out["hit_any_n"] = ha.get("n")
    out.update({"correct": m.get("k"), "acc": pct(m.get("rate")), "ci": [pct(v) for v in m["ci95"]] if m.get("ci95") else None,
                "failures": (r.get("search_errors") or 0) + (r.get("judge_errors") or 0)})
    pr = ((r.get("paired") or {}).get("accuracy")) or {}
    if pr.get("delta_pp") is not None and pr.get("baseline") == base_key:
        out["paired"] = {"baseline": base_key, "n": pr.get("paired_n"), "up": pr.get("up"), "down": pr.get("down"),
                         "delta_pp": pr["delta_pp"], "ci95": pr.get("ci95_pp"), "p": pr.get("p_exact", pr.get("mcnemar_p"))}
    else:
        out["paired"] = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("aggregate")
    ap.add_argument("--split", default=None)
    ap.add_argument("--stage2-key", default=None)
    ap.add_argument("--from-arm", default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--structure-only", action="store_true")
    a = ap.parse_args()
    src = Path(a.aggregate)
    agg = json.loads(src.read_text(encoding="utf-8"))
    exp = json.loads(OUT.read_text(encoding="utf-8"))
    sel, s1, s2 = exp["select"], exp["stage1"], exp["stage2"]
    split = a.split or sel["question_set"]
    base_key = agg.get("accuracy_baseline") or s1["baseline_arm"]
    s1["baseline_arm"] = base_key
    arms = []
    set_n = ((agg["results"].get(base_key) or {}).get(split) or {}).get("target_n")
    for key, v in agg["results"].items():
        r = v.get(split) or {}
        if not answer_arm(key, r):
            continue
        if r.get("target_n") != set_n:
            print(f"뺌 {key}: 문항 집합이 다름({r.get('target_n')}문항, 기준 {set_n}문항)")
            continue
        t = key.split()
        code = t[0] + (" " + t[1] if len(t) > 1 and t[1].islower() else "")  # 'R5 raw Agent top25' → 'R5 raw'(같은 R5와 구분)
        arm = {"arm": key, "code": code, "group": group(key), "components": v.get("components")}
        arm.update(cell(r, base_key, a.structure_only))
        arms.append(arm)
    s1["arms"] = arms
    b = (agg["results"].get(base_key) or {}).get(split) or {}
    sel["question_set"], sel["question_set_n"] = split, b.get("target_n")
    s2key = a.stage2_key or s2.get("aggregate_key")
    if a.from_arm:
        s2["from_arm"] = a.from_arm
    if s2key and (agg["results"].get(s2key) or {}).get(split):
        s2["aggregate_key"] = s2key
        s2.update(cell(agg["results"][s2key][split], s2.get("from_arm") or "", a.structure_only))
    # 2단계가 aggregate.json의 qwen4 절에 있을 때: qwen4[키].splits[split], 같은 칸 1단계와의 짝은 paired_original
    q4 = agg.get("qwen4") or {}
    if not s2key and len(q4) == 1:
        s2key = next(iter(q4))
    if s2key in q4 and (q4[s2key].get("splits") or {}).get(split):
        q = q4[s2key]
        sel_arm = (q.get("selection") or {}).get("selected")
        if not a.from_arm and sel_arm:
            s2["from_arm"] = next((c["arm"] for c in arms if c["code"] == sel_arm), s2.get("from_arm"))
        s2["aggregate_key"] = s2key
        s2["answer_model"] = (q.get("manifest") or {}).get("model") or s2.get("answer_model")
        r = q["splits"][split]
        s2.update(cell(r, "", a.structure_only))
        po = r.get("paired_original") or {}
        if not a.structure_only and po.get("delta_pp") is not None:
            s2["paired"] = {"baseline": s2["from_arm"], "n": po.get("paired_n"), "up": po.get("up"), "down": po.get("down"),
                            "delta_pp": po["delta_pp"], "ci95": po.get("ci95_pp"), "p": po.get("p_exact")}
        print(f"2단계 {s2key}: 1단계 {s2['from_arm']}와 비교, n={s2.get('n')}/{s2.get('target_n')}")
    if not a.structure_only:
        dr = agg.get("deck_rows") or {}
        rows = dr.get(split) or [x for sp in ("test", "dev") for x in dr.get(sp, [])]  # all = test + dev
        use = [row.get("usage_corrected") for row in rows if isinstance(row.get("usage_corrected"), dict)]
        if use:
            exp["usage"]["calls"] = sum(u.get("calls") or 0 for u in use)
            exp["usage"]["tokens"] = sum((u.get("input_tokens") or 0) + (u.get("output_tokens") or 0) for u in use)
            exp["usage"]["cost_usd"] = round(sum(float(u.get("estimated_usd") or 0) for u in use), 4)
        exp["metric"] = "정답률"
        snap = agg.get("snapshot_kst") or ""
        when = f"({int(snap[5:7])}/{int(snap[8:10])} {snap[11:16]})" if len(snap) >= 16 else ""
        exp["source"] = f"{src.name}{when}"
    for c in arms:
        print(f"{c['group']} {c['arm']}: {c['status']} n={c['n']}/{c['target_n']} 구성={'있음' if c['components'] else '없음'}")
    print(f"기준 {base_key}, 문항 집합 {split} {sel['question_set_n']}문항, 칸 {len(arms)}개")
    if a.write:
        body = ",\n".join("      " + json.dumps(c, ensure_ascii=False) for c in arms)
        s1["arms"] = "__ARMS__"
        txt = json.dumps(exp, ensure_ascii=False, indent=2).replace('"__ARMS__"', "[\n" + body + "\n    ]")
        json.loads(txt)
        OUT.write_text(txt + "\n", encoding="utf-8")
        print(f"썼음: {OUT}")


if __name__ == "__main__":
    main()
