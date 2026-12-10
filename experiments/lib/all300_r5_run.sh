#!/usr/bin/env bash
set -euo pipefail
. /home/orca/work/qwen-exp/results/ALL300/env.sh
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export OPENAI_API_KEY="$QWEN_API_KEY" AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1
export AGENT_QWEN_BASE_URL=http://127.0.0.1:18765/exp:R5/compatible-mode/v1
export QWEN_BASE_URL="$AGENT_QWEN_BASE_URL"
# Existing dev process publishes sorted file and agent-usage on exit.
while [ ! -s "$O/R5/agent-usage.json" ]; do sleep 10; done
if [ -s "$O/R5/dev.agent.jsonl" ]; then python3 experiments/lib/all300_r5_finalize.py dev --workers 8 > "$O/R5/dev.finalize.log" 2>&1; fi
if [ "$(wc -l < "$O/R5/dev.agent.jsonl")" != 100 ] || [ -e "$P/agent-budget-stop.json" ]; then exit 1; fi
# Freeze identical arm config before test queries, and record budget.
sha256sum "$O/R5/config.json" experiments/lib/{all300_r5_finalize.py,all300_relay.py,agent_eval.mjs,r3_graph.py} > "$O/R5/test-freeze.sha256"
TZ=Asia/Seoul date --iso-8601=seconds > "$O/R5/test-freeze.kst"
python3 /home/orca/work/qwen-usage/report.py --json > "$O/R5/pre-test-agent-budget.json"
test ! -e "$P/agent-budget-stop.json" || exit 1
env HOME="$W/home" node experiments/lib/agent_eval.mjs --config "$O/R5/config.json" --ws "$P/ws/R5-all300" --sample all --golden "$D/golden-test.jsonl" --out "$O/R5/test.agent.jsonl" > "$O/R5/test.agent.log" 2>&1 || true
if [ -s "$O/R5/test.agent.jsonl" ]; then python3 experiments/lib/all300_r5_finalize.py test --workers 8 > "$O/R5/test.finalize.log" 2>&1; fi
