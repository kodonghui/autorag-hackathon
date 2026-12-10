# 2차 실험(재설계) 결과를 덱이 읽는 exp-results.json으로 옮김. 값은 그대로 옮기고 새로 만들지 않음.
# 입력: /home/orca/work/qwen-exp/results/V2/<칸 번호>/summary.json (retrieval-exp experiments/lib/v2_gen.py summarize()가 씀)
#   metrics[split] = {hit_all, hit_any, value, value_and_reason: {k, n, rate, ci95}, mcnemar_vs_1: {같은 키: {paired_n, up, down, delta_pp, p_exact}}}
#   components = 부품 목록(예: ["bm25", "embedding"]), complete = 300문항 검색·생성·채점 모두 끝남, updated_kst
# 쓰는 법(저장소 루트에서):
#   python3 -I docs/13-presentation/exp_from_v2.py [V2 폴더]            # 미리 보기만
#   python3 -I docs/13-presentation/exp_from_v2.py [V2 폴더] --write    # exp-results.json을 2차 기준으로 바꿈(1차 버전은 git에 남음)
#   옵션: --split all|test|dev(기본 all) --baseline 1(기준 칸 번호). Agent 칸은 components의 'Agent'로 가름
# 막대 = 값 맞힘(JUDGE-v2가 값이 맞다고 판정한 비율, 300문항). 둘째 줄 = 최고 칸의 값 맞힘 · 이유까지 맞힘 · 근거 문서 다/하나라도 찾음(근거 있는 문항).
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "exp-results.json"
# 부품 이름: v2_gen.py CELLS(일반 RAG)와 v2_agent.py freeze components(['Agent', 검색, (qwen3-rerank), (kg-표/그래프)])
PART = {"bm25": "BM25", "embedding": "밀집 임베딩 text-embedding-v4", "kure": "희소 KURE", "rerank": "리랭커 qwen3-rerank",
        "qwen3-rerank": "리랭커 qwen3-rerank", "bm25-kiwi": "BM25 + Kiwi 형태소", "bm25-kure": "BM25 + 희소 KURE",
        "bm25-embedding": "BM25 + 밀집 임베딩 text-embedding-v4", "kg-table": "지식 표", "kg-graph": "지식 그래프"}


def pct(x):
    return None if x is None else round(float(x) * 100, 4)


# 장표 칸 이름(구성 요소)과 읽는 법. 지식 표·그래프는 밖에서 결합, Agent 안의 여러 검색은 Agent 고유 결합(RRF 아님)
SHORT = {"bm25": "BM25", "embedding": "임베딩", "kure": "희소 KURE", "rerank": "리랭커", "qwen3-rerank": "리랭커",
         "bm25-kiwi": "BM25(Kiwi)", "bm25-kure": "BM25+희소 KURE", "bm25-embedding": "BM25+임베딩", "kg-table": "지식 표", "kg-graph": "지식 그래프"}
SPOKEN = {"bm25": "비엠이십오", "embedding": "임베딩", "kure": "희소 큐어", "rerank": "리랭커", "qwen3-rerank": "리랭커",
          "bm25-kiwi": "키위 형태소 비엠이십오", "bm25-kure": "비엠이십오와 희소 큐어", "bm25-embedding": "비엠이십오와 임베딩",
          "kg-table": "지식 표", "kg-graph": "지식 그래프"}


def short_name(comps, agent):
    parts = [x for x in comps if x != "Agent"]
    name = "+".join(SHORT.get(x, x) for x in parts)
    spoken = ", ".join(SPOKEN.get(x, x) for x in parts)
    kg = any(x.startswith("kg-") for x in parts)
    if agent:
        note = "AutoRAG Agent 결과와 밖에서 결합" if kg else ("Agent 고유 결합" if any(x in ("bm25-kure", "bm25-embedding") for x in parts) else "")
        return "Agent " + name, "에이전트 " + spoken, note
    note = "검색 결과와 밖에서 결합" if kg else ("RRF 결합" if len([x for x in parts if x not in ("rerank",)]) > 1 else "")
    return name, spoken, note


def comp_text(c):
    if isinstance(c, str):
        return c
    return " + ".join(PART.get(x, x) for x in (c or []) if x != "Agent")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="/home/orca/work/qwen-exp/results/V2")
    ap.add_argument("--split", default="all")
    ap.add_argument("--baseline", default="1")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--only-complete", action="store_true", help="300문항을 다 끝낸 칸만 넣음")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.out)
    root = Path(a.root)
    exp = json.loads(OUT.read_text(encoding="utf-8"))  # 틀은 지금 exp-results.json에서 가져옴
    cells = sorted((p for p in root.iterdir() if p.is_dir() and (p / "summary.json").exists()),
                   key=lambda p: (not p.name.isdigit(), int(p.name) if p.name.isdigit() else 0, p.name))
    if not cells:
        raise SystemExit(f"summary.json이 있는 칸이 없음: {root}")
    arms, latest = [], ""
    for p in cells:
        s = json.loads((p / "summary.json").read_text(encoding="utf-8"))
        m = (s.get("metrics") or s.get("splits") or {}).get(a.split) or {}
        val, rea, ha, hl = (m.get(k) or {} for k in ("value", "value_and_reason", "hit_any", "hit_all"))
        mc = ((m.get(f"mcnemar_vs_{a.baseline}") or {}).get("value")) or {}
        name = str(s.get("cell", p.name))
        comps = s.get("components") or []
        # Agent 칸: v2_agent.py가 components 맨 앞에 'Agent'를 씀(칸 번호 규칙은 바뀌어 왔으므로 번호로 가르지 않음).
        agent = "Agent" in comps if not isinstance(comps, str) else comps.startswith("Agent")
        complete = bool(s.get("complete")) and val.get("n") == 300 if a.split == "all" else bool(s.get("complete"))
        sn, sp, note = short_name(comps if not isinstance(comps, str) else [comps], agent)
        arm = {"arm": name, "code": sn, "spoken": sp, "cell": f"#{name}", "group": "r" if agent else "g", "parts": list(comps) if not isinstance(comps, str) else [comps],
               "components": ("Agent: " if agent else "일반 RAG: ") + note,
               "target_n": 300 if a.split == "all" else val.get("n"), "n": val.get("n"),
               "status": "완료" if complete else ("미완" if (val.get("n") or s.get("retrieved")) else "시작 전"),
               "correct": val.get("k"), "acc": pct(val.get("rate")), "ci": [pct(x) for x in val["ci95"]] if val.get("ci95") else None,
               "reason": pct(rea.get("rate")), "hit_any": pct(ha.get("rate")), "hit_all": pct(hl.get("rate")), "hit_any_n": ha.get("n"),
               "paired": ({"baseline": a.baseline, "n": mc.get("paired_n"), "up": mc.get("up"), "down": mc.get("down"),
                           "delta_pp": mc["delta_pp"], "ci95": None, "p": mc.get("p_exact")} if mc.get("delta_pp") is not None else None)}
        if name == a.baseline:
            arm["paired"] = {"baseline": a.baseline, "n": val.get("n"), "up": 0, "down": 0, "delta_pp": 0.0, "ci95": None, "p": 1.0}
        if a.only_complete and arm["status"] != "완료":
            continue
        arms.append(arm)
        latest = max(latest, s.get("updated_kst") or "")
        print(f"{arm['group']} #{name}: {arm['status']} n={arm['n']} 값 맞힘={arm['acc']} 구성={arm['components']}")
    s1 = exp["stage1"]
    s1["arms"], s1["baseline_arm"] = arms, a.baseline
    s1["judge_model"] = "qwen3.8-max(JUDGE-v2)"
    exp["select"]["question_set"], exp["select"]["question_set_n"] = a.split, 300 if a.split == "all" else None
    # [화면 맞춤] 코디네이터 17:36: 2차 실험은 실제 검색 대상 문서 수로 씀(원본 1,062건 중 파싱된 문서). V2/chunks.jsonl의 doc 수를 셈
    ch = root / "chunks.jsonl"
    if ch.exists():
        ndoc = len({json.loads(l).get("doc") for l in ch.read_text(encoding="utf-8").splitlines() if l.strip()})
        exp["dataset"] = f"문서 {ndoc:,}건"
    exp["version"] = "v2"
    exp["metric"] = "값 맞힘"
    exp["metric_def"] = "값 맞힘: 채점 모델 qwen3.8-max(JUDGE-v2)가 값이 맞다고 판정한 비율"
    exp["metric_spoken"] = "값을 맞힌 비율은"
    exp["extra_fmt"] = "v2"
    when = f"({int(latest[5:7])}/{int(latest[8:10])} {latest[11:19]})" if len(latest) >= 19 else ""
    exp["source"] = f"2차 실험 summary.json{when}"
    exp["baseline_spoken"] = next((x["spoken"] for x in arms if x["arm"] == a.baseline), None)
    exp["stage2"].update({"from_arm": None, "aggregate_key": None, "correct": None, "n": None, "acc": None, "ci": None, "paired": None})
    for k in ("calls", "tokens", "cost_usd"):
        exp["usage"][k] = None
    exp["usage"]["console_note"] = None  # 비용은 콘솔 기준만 씀. 2차 실험 콘솔 값이 확인되기 전에는 비용 줄을 뺌
    print(f"기준 #{a.baseline}, 칸 {len(arms)}개, 끝난 칸 {sum(x['status'] == '완료' for x in arms)}개, 출처 {exp['source']}")
    if a.write:
        body = ",\n".join("      " + json.dumps(c, ensure_ascii=False) for c in arms)
        s1["arms"] = "__ARMS__"
        txt = json.dumps(exp, ensure_ascii=False, indent=2).replace('"__ARMS__"', "[\n" + body + "\n    ]")
        json.loads(txt)
        out.write_text(txt + "\n", encoding="utf-8")
        print(f"썼음: {out}")


if __name__ == "__main__":
    main()
