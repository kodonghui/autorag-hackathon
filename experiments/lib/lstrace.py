# LangSmith tracing for experiment Qwen calls (stdlib only). Project "autorag-hackathon", tag = arm (G1, R0, ...).
# Everything sent is passed through pii_mask.mask_obj first. Tracing failures never break an experiment run.
# Key: load only LANGSMITH_API_KEY into the environment (see experiments/TRACING.md); never print it.
import datetime as dt, json, os, sys, uuid, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pii_mask import mask_obj
PROJECT = os.environ.get("LANGSMITH_PROJECT", "autorag-hackathon")
ENDPOINT = os.environ.get("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com").rstrip("/")
def _iso(t): return t.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
def trace_llm(arm, name, model, inputs, outputs=None, usage=None, start=None, end=None, error=None, run_type="llm", metadata=None, extra_tags=()):
    """Post one finished run. start/end: datetime in UTC. usage: OpenAI-style usage dict. Returns run id or None."""
    if os.path.exists("/home/orca/work/qwen-exp/langsmith-stop.json"):
        # Metadata-only local record; no source text or network retry.
        with open("/home/orca/work/qwen-exp/results/ALL300/langsmith-unregistered.jsonl","a",encoding="utf-8") as f:
            f.write(json.dumps({"arm":arm,"name":name,"model":model,"at":dt.datetime.now(dt.timezone.utc).isoformat(),
                                "usage":usage,"reason":"monthly trace quota","text":"[MASKED]"},ensure_ascii=False)+"\n")
        return None
    key = os.environ.get("LANGSMITH_API_KEY")
    if not key: return None
    rid = str(uuid.uuid4()); start = start or dt.datetime.now(dt.timezone.utc); end = end or dt.datetime.now(dt.timezone.utc)
    out = dict(outputs or {})
    if usage:
        out["usage_metadata"] = {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0), "total_tokens": usage.get("total_tokens", 0)}
    body = {"id": rid, "trace_id": rid, "dotted_order": start.strftime("%Y%m%dT%H%M%S%fZ") + rid,
            "name": name, "run_type": run_type, "session_name": PROJECT, "tags": [arm, *extra_tags],
            "start_time": _iso(start), "end_time": _iso(end),
            "inputs": mask_obj(inputs), "outputs": mask_obj(out), "error": mask_obj(error) if error else None,
            "extra": {"metadata": mask_obj({"arm": arm, "ls_provider": "qwen", "ls_model_name": model, **(metadata or {})})}}
    req = urllib.request.Request(ENDPOINT + "/runs", data=json.dumps(body, ensure_ascii=False).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: r.read()
        return rid
    except Exception as e:
        print(f"[lstrace] trace failed: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr); return None
