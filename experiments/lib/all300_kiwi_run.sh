#!/usr/bin/env bash
set -euo pipefail
. /home/orca/work/qwen-exp/results/ALL300/env.sh
arm="$1"; x="${arm: -1}"; dir="$O/$arm"; ws="$P/ws/K${x}-SB"
# Wait for a verified completed fresh index. No Agent if no complete index.
while [ ! -s "$dir/index-result.json" ]; do
  sleep 20
done
python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));assert d["error"] is None and d["result"]["minsync"]["ok"]' "$dir/index-result.json"
# Retrieval-only remains useful even if shared budget stops Agent calls.
env HOME="$W/home" python3 experiments/lib/all300_kiwi_sparse.py "$arm" > "$dir/retrieval.log" 2>&1 &
rpid=$!
if [ -e "$P/agent-budget-stop.json" ]; then wait "$rpid"; exit 1; fi
# Independent Agent workspace, index content unchanged.
agentws="$P/ws/$arm-all300"
mkdir -p "$agentws"; cp -a "$ws/.autorag" "$agentws/"
set -a; . /home/orca/.config/qwen-hackathon.env; set +a
. experiments/lib/load_langsmith_key.sh
export AGENT_TOKEN_CAP=0 AGENT_CONCURRENCY=8 AGENT_MAX_CONCURRENCY=32 AGENT_RETRIES=1
export AGENT_QWEN_BASE_URL=http://127.0.0.1:18765/exp:$arm/compatible-mode/v1
export QWEN_BASE_URL="$AGENT_QWEN_BASE_URL"
for split in dev test; do
  [ ! -e "$P/agent-budget-stop.json" ] || break
  python3 /home/orca/work/qwen-usage/report.py --json > "$dir/pre-$split-agent-budget.json"
  free -g > "$dir/$split.free-g.txt"; df -h "$PWD" > "$dir/$split.df-h.txt"
  golden="$D/golden-$split.jsonl"; field=question
  if [ "$x" = K ]; then golden="$O/R0-K/$split.questions.k.jsonl"; field=question_k; fi
  if [ "$split" = test ]; then
    [ "$(wc -l < "$dir/dev.agent.jsonl")" = 100 ] || break
    sha256sum "$dir/config.json" experiments/lib/agent_eval.mjs > "$dir/test-freeze.sha256"
    TZ=Asia/Seoul date --iso-8601=seconds > "$dir/test-freeze.kst"
  fi
  env HOME="$W/home" node experiments/lib/agent_eval.mjs --config "$dir/config.json" --ws "$agentws" --sample all --golden "$golden" --question-field "$field" --out "$dir/$split.agent.jsonl" > "$dir/$split.agent.log" 2>&1 || true
  if [ -s "$dir/$split.agent.jsonl" ]; then
    python3 experiments/lib/all300_judge_agent.py "$arm" "$split" > "$dir/$split.judge.log" 2>&1
  fi
done
wait "$rpid"
