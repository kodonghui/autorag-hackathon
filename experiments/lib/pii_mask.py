# PII masking for anything leaving this machine (LangSmith traces). Regexes follow agent-gate/gate.mjs scrub,
# plus business numbers, card-like numbers and person names from the dataset's world.json contact records.
import json, os, re
WORLD = "/home/orca/data/bootcamp-dummynator-scale/world.json"
_RX = [
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[이메일]"),
    (re.compile(r"(?<!\d)\d{6}[ -]?[1-8]\d{6}(?!\d)"), "[주민번호]"),
    (re.compile(r"(?<!\d)(?:\d{4}[ -]){3}\d{4}(?!\d)"), "[카드번호]"),
    (re.compile(r"(?<!\d)\d{3}-\d{2}-\d{5}(?!\d)"), "[사업자번호]"),
    (re.compile(r"(?<!\d)0(?:1[016789]|2|[3-6][1-5]|70|80)[ .-]?\d{3,4}[ .-]?\d{4}(?!\d)"), "[전화]"),
]
def _names():
    out = set()
    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("name"), str) and ("phone" in o or "email" in o) and not str(o.get("id", "")).startswith("C"):
                out.add(o["name"])
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    try: walk(json.load(open(WORLD)))
    except Exception: pass
    return sorted((n for n in out if len(n) >= 2), key=len, reverse=True)
_NAME_RX = None
def mask(s):
    global _NAME_RX
    if not isinstance(s, str): return s
    for k in ("QWEN_API_KEY", "LANGSMITH_API_KEY"):
        v = os.environ.get(k)
        if v: s = s.replace(v, "[SECRET]")
    for rx, rep in _RX: s = rx.sub(rep, s)
    if _NAME_RX is None:
        ns = _names(); _NAME_RX = re.compile("|".join(map(re.escape, ns))) if ns else False
    if _NAME_RX: s = _NAME_RX.sub("[이름]", s)
    return s
def mask_obj(o):
    if isinstance(o, str): return mask(o)
    if isinstance(o, dict): return {k: mask_obj(v) for k, v in o.items()}
    if isinstance(o, list): return [mask_obj(v) for v in o]
    return o
