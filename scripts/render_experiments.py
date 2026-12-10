#!/usr/bin/env python3
"""Render the first-stage comparison and progressively available V2 results.

Run from any directory. Only finished summaries produce scores or chart bars.
No model calls are made. The README's non-experiment sections are preserved.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_V1 = Path("/home/orca/work/qwen-exp/results/ALL300/aggregate.json")
DEFAULT_V1_JUDGE = Path("/home/orca/work/qwen-exp/results/ALL300/JUDGE-v2")
DEFAULT_V2 = Path("/home/orca/work/qwen-exp/results/V2")
TARGET = 300

FEATURES = ("BM25", "희소 KURE", "임베딩", "리랭커", "AutoRAG Agent", "지식 표", "그래프 RAG", "Kiwi")
# Feature order follows FEATURES; no extra component is assumed.
CELLS = (
    ("BM25", (0,)),
    ("임베딩", (2,)),
    ("KURE", (1,)),
    ("BM25+임베딩", (0, 2)),
    ("BM25+임베딩+리랭커", (0, 2, 3)),
    ("BM25+Kiwi", (0, 7)),
    ("Agent+BM25", (0, 4)),
    ("Agent+KURE", (1, 4)),
    ("Agent+임베딩", (2, 4)),
    ("Agent+BM25+KURE(기본)", (0, 1, 4)),
    ("Agent+BM25+임베딩", (0, 2, 4)),
    ("Agent+BM25+임베딩+리랭커", (0, 2, 3, 4)),
    ("Agent+BM25+Kiwi", (0, 4, 7)),
    ("BM25+지식 표", (0, 5)),
    ("BM25+그래프 RAG", (0, 6)),
    ("Agent+BM25+지식 표", (0, 4, 5)),
    ("Agent+BM25+그래프 RAG", (0, 4, 6)),
    ("Agent 기본+지식 표", (0, 1, 4, 5)),
    ("Agent 기본+그래프 RAG", (0, 1, 4, 6)),
)
METRICS = ("hit@5 다", "hit@5 하나라도", "값 맞힘", "이유까지 맞힘")

@dataclass(frozen=True)
class Metric:
    k: int
    n: int
    rate: float

    def text(self):
        return f"{self.rate * 100:.1f}% ({self.k}/{self.n})"

@dataclass(frozen=True)
class CellResult:
    n: int | None
    metrics: tuple[Metric | None, ...]
    complete: bool

    def status(self):
        n = f"{self.n}/{TARGET}" if self.n is not None else f"—/{TARGET}"
        return f"완료 {n}" if self.complete else f"미완 {n}"

def as_metric(value):
    """Read exact numerator/denominator; don't equate missing/NA with zero."""
    if not isinstance(value, dict):
        return None
    k = value.get("k", value.get("correct", value.get("hits")))
    n = value.get("n", value.get("total", value.get("denominator")))
    if type(k) is not int or type(n) is not int or not (0 <= k <= n) or n <= 0:
        return None
    rate = k / n
    reported = value.get("rate")
    if reported is not None and (
        not isinstance(reported, (float, int)) or abs(float(reported) - rate) > .0005
    ):
        raise ValueError(f"metric rate inconsistent with numerator/denominator: {k}/{n}")
    return Metric(k, n, rate)

def parse_summary(data):
    """Read the V2 producer's metrics.all and its explicit completion flag."""
    scope = data.get("metrics", {}).get("all")
    if not isinstance(scope, dict):
        raise ValueError("missing metrics.all")
    n = data.get("judged")
    if type(n) is not int or not 0 <= n <= TARGET:
        raise ValueError(f"invalid judged count: {n}")
    metrics = tuple(as_metric(scope.get(key)) for key in (
        "hit_all", "hit_any", "value", "value_and_reason",
    ))
    complete = data.get("complete") is True and n == TARGET
    if complete:
        if any(m is None for m in metrics):
            raise ValueError("completed cell lacks metric counts")
        if metrics[2].n != TARGET or not 0 < metrics[3].n <= TARGET:
            raise ValueError("completed cell needs 300 judged values and valid reason denominator")
        if metrics[0].n != metrics[1].n:
            raise ValueError("hit denominators must match")
    return CellResult(n, metrics if complete else (None,) * 4, complete)

def read_v2(root):
    cells = []
    for i, _ in enumerate(CELLS, 1):
        # Documented directory name is the cell number. Also accept a zero-padded
        # or hash-prefixed name if the producer uses that convention.
        paths = [root / folder / "summary.json" for folder in (str(i), f"{i:02d}", f"#{i}", f"cell-{i}", f"cell-{i:02d}")]
        paths = list(dict.fromkeys(paths))
        found = [p for p in paths if p.is_file()]
        if not found:
            cells.append(CellResult(None, (None,) * 4, False))
            continue
        if len(found) > 1:
            raise ValueError(f"multiple summaries for cell #{i}: {found}")
        try:
            obj = json.loads(found[0].read_text(encoding="utf-8"))
            if obj.get("cell") != i:
                raise ValueError("summary cell number does not match directory")
            cells.append(parse_summary(obj))
        except (OSError, ValueError, AssertionError, TypeError) as exc:
            print(f"cell #{i}: unreadable/inconsistent summary; not published: {exc}", file=sys.stderr)
            cells.append(CellResult(None, (None,) * 4, False))
    return cells

V1_REJUDGE_LABELS = {"R3 RRF + GEN", "G2", "R4-X Agent", "R5 RRF + GEN"}

def read_v1_rejudge(root):
    """Deck rows provide independent scores; calculate the conjunction from
    the same validated judged rows, never treating independent reason as both."""
    path = root / "deck_rows.json"
    if not path.is_file():
        return {}
    deck = json.loads(path.read_text(encoding="utf-8"))
    results = {}
    for row in deck["test"]:
        if row["label"] not in V1_REJUDGE_LABELS:
            continue
        if row["n"] != 200 or row["validation_status"] != "검증 완료" or row["prompt_version"] != "JUDGE-v2.4":
            continue
        value, reason = as_metric(row["value_correct"]), as_metric(row["reason_correct"])
        if value is None or reason is None:
            continue
        try:
            judged = [json.loads(line) for line in (root / row["arm"] / "judged.jsonl").read_text(encoding="utf-8").splitlines() if line]
            test = [r for r in judged if r["split"] == "test" and r["prompt_version"] == row["prompt_version"]]
            eligible = [r for r in test if r["reason"] != "na"]
            if len(test) != value.n or len({r["id"] for r in test}) != value.n or sum(r["value"] == "correct" for r in test) != value.k:
                raise ValueError("value score does not match deck rows")
            if len(eligible) != reason.n or sum(r["reason"] == "correct" for r in eligible) != reason.k:
                raise ValueError("reason score does not match deck rows")
            both_k = sum(r["reason"] == "correct" and r["value"] == "correct" for r in eligible)
            both = Metric(both_k, reason.n, both_k / reason.n)
            results[row["label"]] = (value, reason, both)
        except (OSError, ValueError, KeyError) as exc:
            print(f"V1 rejudge {row['label']}: unmatched source; not published: {exc}", file=sys.stderr)
    return results

def v1_markdown(path, judge_root):
    d = json.loads(path.read_text(encoding="utf-8"))
    snapshot = datetime.fromisoformat(d["snapshot_kst"]).astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    complete_rows = [(name, r["test"]) for name, r in d["results"].items()
                     if r["test"]["accuracy"]["n"] == r["test"]["target_n"] == 200
                     and r["test"]["accuracy"]["rate"] is not None]
    rejudged = read_v1_rejudge(judge_root)
    rows = [
        "### 1차 실험 — 검색 구조 비교",
        "",
        "초기 12칸으로 검색 조합을 비교한 뒤 R0-X·R0-K까지 확장했다. "
        f"개발 100문항·테스트 200문항을 동일하게 사용해 테스트 분할에서 {len(complete_rows)}개 답변 실험을 완료했다. "
        f"기준: ALL300 집계({snapshot} KST, JUDGE-v1). "
        "G2는 일반 BM25이며 차이는 동일 문항의 exact McNemar 양측 검정입니다. "
        "G1은 밀집 임베딩, G2-K는 형태소 BM25, R0는 희소 KURE+BM25 Agent, R1은 밀집 임베딩 추가, "
        "R2-in은 리랭커 추가, R3는 Agent와 지식 그래프 후보 결합, R4는 BM25 단독 Agent입니다.",
        "",
        f"기존 답변 4칸을 경량 JUDGE-v2.4로 재채점했다(검증 완료 {len(rejudged)}/4칸). "
        "값 맞힘은 전체 테스트 문항, 이유 맞힘은 이유 평가 대상, 이유까지 맞힘은 같은 대상에서 값과 이유가 모두 맞은 비율입니다.",
        "",
        "| 실험 칸 | 평가 문항 n | 정답률(v1) | 95% 구간 | G2 대비 | p | 값 맞힘(v2) | 이유 맞힘(v2) | 이유까지 맞힘(v2) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, t in complete_rows:
        a = t["accuracy"]
        pa = t["paired"]["accuracy"]
        ci = "–".join(f"{v * 100:.1f}%" for v in a["ci95"])
        extras = [m.text() for m in rejudged[name]] if name in rejudged else ["미완" if name in V1_REJUDGE_LABELS else "—"] * 3
        rows.append(f"| {name} | {a['n']}/{t['target_n']} | {a['rate']*100:.1f}% ({a['k']}/{a['n']}) | {ci} | {pa['delta_pp']:+.1f}%p | {pa['p_exact']:.3g} | " + " | ".join(extras) + " |")
    rows += ["", "답변 생성까지 수행한 칸을 정답률 비교 대상으로 집계했습니다."]
    highest = d.get("highest_completed_test", {})
    if highest.get("paired_vs_R3") and highest.get("accuracy"):
        a = as_metric(highest["accuracy"])
        r3 = as_metric(d["results"]["R3 RRF + GEN"]["test"]["accuracy"])
        paired = highest["paired_vs_R3"]
        rows += [
            "",
            f"테스트 최고 정답률은 **{highest['label']} {a.text()}**이며, R3({r3.text()})와의 차이는 "
            f"{paired['delta_pp']:+.1f}%p (McNemar p={paired['p_exact']:.2f})입니다.",
        ]
    q4 = d.get("qwen4", {}).get("R3-Q4")
    if q4:
        rows += [
            "",
            "#### 1차 부가 비교 — 최종 답변 모델 교체",
            "",
            "R3의 검색·후보 결합 및 채점 조건을 유지하고 최종 답변 생성 모델만 qwen4-max로 교체한 동일 300문항 비교입니다.",
            "",
            "| 분할 | qwen3.7-plus (R3) | qwen4-max (R3-Q4) | qwen4-max 95% 구간 | R3 대비 | p |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for split, label in (("test", "테스트"), ("all", "전체")):
            a = q4["splits"][split]["accuracy"]
            b = q4["splits"][split]["paired_original"]
            r = d["results"]["R3 RRF + GEN"][split]["accuracy"]
            ci = "–".join(f"{v*100:.1f}%" for v in a["ci95"])
            rows.append(f"| {label} | {r['rate']*100:.1f}% ({r['k']}/{r['n']}) | {a['rate']*100:.1f}% ({a['k']}/{a['n']}) | {ci} | {b['delta_pp']:+.1f}%p | {b['p_exact']:.3g} |")
        rows += ["", f"서비스 답변 모델은 이 비교에서 {d['results']['R3 RRF + GEN']['all']['accuracy']['rate']*100:.1f}%를 달성한 qwen3.7-plus를 채택했습니다."]
    return "\n".join(rows)

def v2_markdown(results, snapshot):
    done = sum(r.complete for r in results)
    rows = [
        "### 2차 실험 — 재설계 v2 (19개 조합)",
        "",
        f"결과 집계: {snapshot} KST · 결과 확보 {done}/19칸. ○는 사용 구성 요소입니다.",
        "",
        "공통 조건: 동일한 파싱 문서 976개, 청크 1,000자·겹침 150자, 검색 상위 5개, "
        "답변 qwen3.7-plus(온도 0), 채점 qwen3.8-max JUDGE-v2(값/이유 분리, 온도 0), 300문항.",
        "",
        "1차에서 검색 방법, Agent 경로, 채점 기준이 결합된 비교를 확장해 구성 요소별 실험 19칸을 설계했다. "
        "1~6번은 일반 RAG, 7~13번은 AutoRAG Agent 검색, 14~19번은 지식 표·그래프 RAG 결합을 비교하는 설계다. "
        "Agent가 포함된 칸의 지식 표·그래프 RAG는 **AutoRAG Agent 결과와 밖에서 결합**했다. 일반 BM25 칸은 BM25 결과와 결합한다.",
        "",
        "| 번호·조합 | " + " | ".join(FEATURES) + " | 평가 상태(n/300) | " + " | ".join(METRICS) + " |",
        "| --- | " + " | ".join([":---:"] * 8) + " | --- | " + " | ".join(["---:"] * 4) + " |",
    ]
    for i, ((name, active), result) in enumerate(zip(CELLS, results), 1):
        if not result.complete:
            continue
        flags = ["○" if j in active else "—" for j in range(8)]
        values = [m.text() if m else "—" for m in result.metrics]
        rows.append("| " + " | ".join([f"#{i} {name}", *flags, result.status(), *values]) + " |")
    rows += [
        "",
        "적중률은 정답 근거가 있는 문항을 분모로 하며, 이유까지 맞힘은 이유 평가 대상 중 값과 이유가 모두 맞은 비율입니다.",
        "",
        "![2차 실험 완료 조합의 적중률·값·이유 비교 막대 그래프](docs/experiments/v2-bars.svg)",
    ]
    return "\n".join(rows)

def chart_svg(results):
    """Four aligned percentage bar panels, actual values only; no invented bars."""
    width, left, panel, row, top = 1340, 165, 288, 28, 98
    completed = [(i, r) for i, r in enumerate(results, 1) if r.complete]
    height = top + row * max(1, len(completed)) + 48
    plot = 168
    done = sum(r.complete for r in results)
    background, ink, muted, grid = "#ffffff", "#172536", "#526170", "#dbe3ea"
    colors = ("#3970a5", "#5d92be", "#137e74", "#a55827")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
           '<title id="title">2차 검색 실험 결과</title>',
           f'<desc id="desc">19개 실험 중 {done}개 완료. 완료 실험의 적중률과 값·이유 정확도 퍼센트 막대.</desc>',
           f'<rect width="{width}" height="{height}" fill="{background}"/>',
           '<g font-family="Noto Sans KR,Noto Sans CJK KR,Malgun Gothic,Arial,sans-serif">']
    def text(x,y,val,size=13,fill=ink,anchor="start",weight="400"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(val))}</text>')
    text(24,31,"2차 실험: 검색 적중률·값·이유",23,weight="700")
    text(24,54,f"완료 {done}/19 · 단위 %",14,muted)
    for j,m in enumerate(METRICS):
        x=left+j*panel
        text(x,75,m,15,weight="700")
        for tick in (0,50,100):
            tx=x+tick/100*plot
            text(tx,93,tick,11,muted,"middle")
            out.append(f'<line x1="{tx}" y1="{top}" x2="{tx}" y2="{top+row*max(1,len(completed))}" stroke="{grid}" stroke-width="1"/>')
    for index,(i,r) in enumerate(completed):
        y=top+index*row
        if i in (7,14):
            out.append(f'<line x1="20" y1="{y}" x2="{width-20}" y2="{y}" stroke="#9eafbc" stroke-width="1.5"/>')
        # ID plus compact completion state; full labels are in the adjacent README table.
        text(24,y+18,f"#{i:02d}",14,weight="700")
        text(64,y+18,"완료" if r.complete else "미완",12,muted)
        for j,m in enumerate(r.metrics):
            x=left+j*panel
            if m is None:
                text(x+4,y+18,"—",12,muted)
                continue
            w=m.rate*plot
            out.append(f'<rect x="{x}" y="{y+5}" width="{w:.2f}" height="13" rx="2" fill="{colors[j]}"/>')
            text(x+plot+7,y+17,f"{m.rate*100:.1f}%",12,ink)
    text(24,height-15,"각 지표의 분모는 README 표에서 확인할 수 있습니다.",12,muted)
    out += ["</g>","</svg>"]
    return "\n".join(out)+"\n"

def benchmark_markdown(path):
    """Comparable JUDGE-v1 test accuracy at selected improvement milestones."""
    d = json.loads(path.read_text(encoding="utf-8"))
    stages = (
        ("G2", "일반 BM25 기준선"),
        ("R0 Agent", "BM25 + 희소 KURE + AutoRAG Agent"),
        ("R3 RRF + GEN", "Agent 밖 지식 그래프 후보 RRF 결합 + 답변 생성"),
        ("R0-K Agent", "BM25 + 희소 KURE + Kiwi 형태소 검색 Agent"),
    )
    values = [(name, label, as_metric(d["results"][name]["test"]["accuracy"])) for name,label in stages]
    if any(m is None or m.n != 200 for _,_,m in values):
        raise ValueError("benchmark milestone must be a complete 200-item test")
    top = d["highest_completed_test"]
    best = as_metric(top["accuracy"])
    baseline = values[0][2]
    delta = (best.rate - baseline.rate)*100
    lines = [
        "## 벤치마크 향상",
        "",
        "일반 BM25를 기준으로 희소 KURE·AutoRAG Agent를 적용하고, 밀집 임베딩과 리랭커 조합, 지식 그래프 외부 결합, Kiwi 형태소 검색까지 비교했다. "
        "같은 테스트 200문항에서 주요 개선 조합의 정답률을 차례로 기록했다. 전체 비교 결과는 1차 실험 표에 담았다.",
        "",
        f"## 최고 정답률 **{best.rate*100:.1f}%** ({best.k}/{best.n})",
        "",
        f"**{top['label']} · 일반 BM25 대비 {delta:+.1f}%p**",
        "",
        "| 주요 개선 조합 (시도 순서) | 테스트 정답률 | 막대 (100% = 20칸) |",
        "| --- | ---: | --- |",
    ]
    for name,label,m in values:
        eighths=round(m.rate*20*8)
        whole, part=divmod(eighths,8)
        partial=" ▏▎▍▌▋▊▉"[part] if part else ""
        bar="█"*whole + partial + "░"*(20-whole-bool(part))
        lines.append(f"| {name} · {label} | {m.text()} | {bar} |")
    return "\n".join(lines)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--v1",type=Path,default=DEFAULT_V1)
    ap.add_argument("--v1-judge",type=Path,default=DEFAULT_V1_JUDGE)
    ap.add_argument("--v2",type=Path,default=DEFAULT_V2)
    ap.add_argument("--readme",type=Path,default=ROOT/"README.md")
    ap.add_argument("--chart",type=Path,default=ROOT/"docs/experiments/v2-bars.svg")
    ap.add_argument("--snapshot",default=None,help="KST display timestamp (default: now)")
    ap.add_argument("--dry-run",action="store_true")
    args=ap.parse_args()
    results=read_v2(args.v2)
    snapshot=args.snapshot or datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    first=v1_markdown(args.v1,args.v1_judge)
    second=v2_markdown(results,snapshot)
    complete=sum(x.complete for x in results)
    sections=(second,first) if complete==len(CELLS) else (first,second)
    source=args.readme.read_text(encoding="utf-8")
    start=source.index("## 검색 실험\n")
    end=source.index("### 사용량과 실행 기록",start)
    updated=source[:start]+"## 검색 실험\n\n"+"\n\n".join(sections)+"\n\n"+source[end:]
    benchmark_marker = "\n## 벤치마크 향상"
    updated = updated.split(benchmark_marker, 1)[0].rstrip() + "\n\n" + benchmark_markdown(args.v1) + "\n"
    svg=chart_svg(results)
    if not args.dry_run:
        args.chart.parent.mkdir(parents=True,exist_ok=True)
        args.chart.write_text(svg,encoding="utf-8")
        args.readme.write_text(updated,encoding="utf-8")
    print(f"V2 complete: {complete}/19; snapshot {snapshot} KST")
    for i,r in enumerate(results,1):
        print(f"#{i}: {r.status()}")

if __name__=="__main__":
    main()
