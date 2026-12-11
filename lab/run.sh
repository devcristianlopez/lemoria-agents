#!/usr/bin/env bash
# Runs the task suite for one or more harness variants and records metrics.
#
# Everything here runs INSIDE the container. The host wrapper (lab/lab.sh)
# exports credentials to /lab/auth/auth.json and removes them afterwards.
#
# Variants are git refs: "name:ref,name:ref". For each task the runner extracts
# `.opencode/` from the ref, drops a minimal opencode.json (no MCP, so the lab
# measures the harness and not the memory layer) and runs the orchestrator once.
set -euo pipefail

LAB_MODEL="${LAB_MODEL:-deepseek/deepseek-flash}"
LAB_VARIANTS="${LAB_VARIANTS:-baseline:main}"
LAB_TASKS="${LAB_TASKS:-all}"
LAB_TIMEOUT="${LAB_TIMEOUT:-900}"
LAB_RUN_ID="${LAB_RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
LAB_AUTH="${LAB_AUTH:-/lab/auth/auth.json}"
LAB_UID="${LAB_UID:-0}"
LAB_GID="${LAB_GID:-0}"
LAB_OUT="/lab/results/${LAB_RUN_ID}"
REPO=/repo
TASKS_DIR="$REPO/lab/tasks"

# The repo is bind-mounted read-only from the host (different uid), so git
# refuses to read it unless the path is marked safe.
git config --global --add safe.directory "$REPO" 2>/dev/null || true

if [ ! -s "$LAB_AUTH" ]; then
    echo "ERROR: no credentials at $LAB_AUTH" >&2
    exit 1
fi

mkdir -p "$LAB_OUT"
echo "run=$LAB_RUN_ID model=$LAB_MODEL"
echo "variants=$LAB_VARIANTS tasks=$LAB_TASKS"
echo "output=$LAB_OUT"
echo

task_dirs() {
    if [ "$LAB_TASKS" = "all" ]; then
        find "$TASKS_DIR" -mindepth 1 -maxdepth 1 -type d | sort
    else
        local name
        for name in ${LAB_TASKS//,/ }; do
            echo "$TASKS_DIR/$name"
        done
    fi
}

run_task() {
    local variant="$1" ref="$2" task_dir="$3"
    local task work repo xdg prompt start end rc=0 success=false
    task="$(basename "$task_dir")"
    work="$LAB_OUT/$variant/$task"
    repo="$work/repo"
    xdg="$work/data"

    rm -rf "$work"
    mkdir -p "$repo" "$xdg/opencode"

    echo "==> $variant / $task (ref $ref)"

    if ! git -C "$REPO" rev-parse --verify --quiet "$ref" >/dev/null; then
        echo "    ! ref '$ref' does not exist" >&2
        return 0
    fi
    git -C "$REPO" archive "$ref" .opencode | tar -x -C "$repo"

    cat > "$repo/opencode.json" <<'JSON'
{
  "$schema": "https://opencode.ai/config.json",
  "default_agent": "orchestrator",
  "skills": [".opencode/skills"]
}
JSON

    cp -R "$task_dir/files/." "$repo/"
    git -C "$repo" init -q
    git -C "$repo" add -A
    git -C "$repo" -c user.email=lab@local -c user.name=lab commit -qm "lab fixture"
    local base
    base="$(git -C "$repo" rev-list --max-parents=0 HEAD)"

    XDG_DATA_HOME="$xdg" opencode auth import --standalone "$LAB_AUTH" >/dev/null 2>&1 || true

    prompt="$(cat "$task_dir/prompt.md")"
    start=$(date +%s)
    if ! ( cd "$repo" && XDG_DATA_HOME="$xdg" timeout "$LAB_TIMEOUT" \
            opencode run --standalone --format json --agent orchestrator --auto \
                -m "$LAB_MODEL" "$prompt" \
            > "$work/run.jsonl" 2> "$work/run.err" < /dev/null ); then
        rc=$?
    fi
    end=$(date +%s)

    if ( cd "$repo" && bash "$task_dir/check.sh" ) > "$work/check.log" 2>&1; then
        success=true
    fi

    XDG_DATA_HOME="$xdg" lemoria usage --json > "$work/usage.json" 2>/dev/null \
        || echo '{}' > "$work/usage.json"

    python3 - "$work" "$variant" "$task" "$success" "$((end - start))" "$rc" \
        "$LAB_MODEL" "$base" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

work, variant, task, success, seconds, rc, model, base = sys.argv[1:9]
work = Path(work)

try:
    usage = json.loads((work / "usage.json").read_text())
except (OSError, json.JSONDecodeError):
    usage = {}

total = usage.get("total") or {}
agents = [entry.get("agent") for entry in (usage.get("byAgent") or [])]
delegations = [name for name in agents if name and name != "orchestrator"]

numstat = subprocess.run(
    ["git", "diff", "--numstat", base],
    cwd=work / "repo", capture_output=True, text=True, check=False,
).stdout.splitlines()
added = sum(int(line.split("\t")[0]) for line in numstat if line.split("\t")[0].isdigit())
removed = sum(int(line.split("\t")[1]) for line in numstat if line.split("\t")[1].isdigit())

result = {
    "variant": variant,
    "task": task,
    "success": success == "true",
    "seconds": int(seconds),
    "exit": int(rc),
    "model": model,
    "tokens": total.get("tokens", 0),
    "cost": round(total.get("cost", 0.0), 6),
    "sessions": total.get("sessions", 0),
    "agents": agents,
    "delegations": len(delegations),
    "files_changed": len(numstat),
    "lines_added": added,
    "lines_removed": removed,
}
(work / "result.json").write_text(json.dumps(result, indent=2) + "\n")

print(
    f"    success={result['success']} {result['seconds']}s "
    f"tokens={result['tokens']} cost=${result['cost']:.4f} "
    f"agents={','.join(agents) or '-'} files={result['files_changed']}"
)
PY

    # Results are written by root inside the container; hand them back to the
    # host user so inspecting the workdirs with git does not need sudo.
    chown -R "$LAB_UID:$LAB_GID" "$work" 2>/dev/null || true
}

mapfile -t TASK_LIST < <(task_dirs)

for entry in ${LAB_VARIANTS//,/ }; do
    variant="${entry%%:*}"
    ref="${entry#*:}"
    for task_dir in "${TASK_LIST[@]}"; do
        [ -d "$task_dir" ] || { echo "missing task: $task_dir" >&2; continue; }
        run_task "$variant" "$ref" "$task_dir"
    done
    echo
done

echo "=== summary ==="
python3 "$REPO/lab/summarize.py" "$LAB_OUT" | tee "$LAB_OUT/summary.md"
