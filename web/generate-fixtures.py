"""Refresh named example fixtures directly from the approved OpenAPI document."""
import json
from pathlib import Path

WEB = Path(__file__).resolve().parent
spec = json.loads((WEB.parent / "docs/06-api/openapi.json").read_text())
examples = {
    op["operationId"]: {
        status: {
            name: example["value"]
            for name, example in response.get("content", {}).get("application/json", {}).get("examples", {}).items()
        }
        for status, response in op["responses"].items()
    }
    for path in spec["paths"].values()
    for op in path.values()
    if "operationId" in op
}
(WEB / "fixtures.js").write_text(
    "// Generated from docs/06-api/openapi.json named examples.\nexport default "
    + json.dumps(examples, ensure_ascii=False, indent=2)
    + ";\n"
)
