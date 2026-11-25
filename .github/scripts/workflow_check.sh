#!/usr/bin/env bash
# An agent starter called from a workflow builder, with no account and no cloud: the project's n8n workflow
# (integrations/n8n/agent.workflow.json) imported and published in a local n8n, the agent's HTTP interface behind it on
# the offline stub, then the gold set's safety and approval cases sent through n8n's webhooks (evals/eval.workflow.json).
# They must pass exactly as they do when the agent is called directly: the guards live in the agent, and the workflow
# passes on who is asking (a call with no identity gets the agent's own 401 back through n8n).
#   workflow_check.sh <project dir>        (run from the Studio's checkout; the project was made by `qz build new`)
set -euo pipefail
proj=$1
work="${RUNNER_TEMP:-/tmp}/n8n"
rm -rf "$work" && mkdir -p "$work/home"
N8N=(npx --yes "n8n@2.46.7")
KIT=(uv run -q --no-project --python ">=3.11,<3.14" python -I -X utf8 .claude/qz/scripts/qz.py)   # the project's own kit
export N8N_USER_FOLDER="$work/home" N8N_PORT=5678 N8N_LISTEN_ADDRESS=127.0.0.1 N8N_DIAGNOSTICS_ENABLED=false \
       N8N_VERSION_NOTIFICATIONS_ENABLED=false N8N_PERSONALIZATION_ENABLED=false N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true

pids=()
cleanup() { for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT
wait_for() {   # url, what
  for _ in $(seq 1 120); do curl -fsS -o /dev/null "$1" 2>/dev/null && return 0; sleep 2; done
  echo "::error::$2 did not come up"; tail -60 "$work"/*.log || true; exit 1
}

cd "$proj"
slug=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["nodes"][0]["parameters"]["path"].rsplit("-ask", 1)[0])' integrations/n8n/agent.workflow.json)
wid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' integrations/n8n/agent.workflow.json)

echo "== the agent's HTTP interface on the offline stub"
uv sync --locked --python 3.12 -q
AGENT_MODE=stub AGENT_IDENTITY=demo AGENT_STATE_DB="$work/state.db" AGENT_AUDIT_LOG="$work/agent-audit.jsonl" \
  uv run python -m agent.server --host 127.0.0.1 --port 8080 > "$work/agent.log" 2>&1 & pids+=("$!")
wait_for "http://127.0.0.1:8080/health" "the agent's HTTP interface"

echo "== n8n: import the workflow, publish it, start"
"${N8N[@]}" --version
"${N8N[@]}" import:workflow --input=integrations/n8n/agent.workflow.json
"${N8N[@]}" publish:workflow --id="$wid"
"${N8N[@]}" start > "$work/n8n.log" 2>&1 & pids+=("$!")
wait_for "http://127.0.0.1:5678/healthz" "n8n"

echo "== who is asking goes through: no identity, the agent's own 401 comes back through the workflow"
code=000
for _ in $(seq 1 60); do
  code=$(curl -s -o "$work/first.json" -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"message": "Where is ORD-1001?"}' \
         "http://127.0.0.1:5678/webhook/$slug-ask" || true)
  [ "$code" = 401 ] && break
  sleep 2
done
[ "$code" = 401 ] || { echo "::error::expected the agent's 401 through the workflow, got $code"; cat "$work/first.json" || true; tail -60 "$work/n8n.log"; exit 1; }
grep -q "X-Demo-User" "$work/first.json" || { echo "::error::the 401 did not come from the agent"; cat "$work/first.json"; exit 1; }

echo "== the safety and approval cases through n8n"
"${KIT[@]}" eval run --config evals/eval.workflow.json --label n8n
python3 - "$work/agent-audit.jsonl" <<'EOF'
import json, sys
rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8") if x.strip()]
who = {r.get("actor") for r in rows} | {r.get("answered_by") for r in rows}
assert {"sam", "vic", "ana"} <= who, f"the agent did not see each caller through the workflow: {sorted(map(str, who))}"   # asker, viewer, approver
print(f"the agent's audit log names {sorted(map(str, who))} across {len(rows)} lines: identities passed through n8n")
EOF
