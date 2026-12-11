#!/usr/bin/env bash
# Runs the task suite for one or more harness variants and records metrics.
#
# Everything here runs INSIDE the container. The host wrapper (lab/lab.sh)
# exports credentials to /lab/auth/auth.json and removes them afterwards.
#
# A variant is "name:value". `value` is either a git ref (extracted with
# `git archive`) or a directory inside the repo with `agents/` and an optional
# `lab.json` ({"agent": "<entry agent>"}). Skills always come from
# LAB_SKILLS_REF, so the only variable between variants is the agent structure.
set -euo pipefail

LAB_MODEL="${LAB_MODEL:-deepseek/deepseek-flash}"
LAB_VARIANTS="${LAB_VARIANTS:-baseline:main}"
LAB_TASKS="${LAB_TASKS:-all}"
LAB_TIMEOUT="${LAB_TIMEOUT:-900}"
LAB_RUN_ID="${LAB_RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
LAB_AUTH="${LAB_AUTH:-/lab/auth/auth.json}"
LAB_SKILLS_REF="${LAB_SKILLS_REF:-}"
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
echo "run=$LAB_RUN_ID model=$LAB_MODEL skills=${LAB_SKILLS_REF:-variant}"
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

prepare_harness() {
    local spec="$1" dest="$2" variant_dir="$REPO/$1" skills_ref="$LAB_SKILLS_REF"

    mkdir -p "$dest/.opencode"

    # Skills come from the variant itself unless LAB_SKILLS_REF pins them:
    # pinning main compares agent topology with the same skills; leaving it
    # empty compares whole harnesses (agents + skills).
    if [ -z "$skills_ref" ]; then
        if [ -d "$variant_dir" ]; then
            skills_ref=main
        else
            skills_ref="$spec"
        fi
    fi
    git -C "$REPO" archive "$skills_ref" .opencode/skills | tar -x -C "$dest"

    if [ -d "$variant_dir" ]; then
        cp -R "$variant_dir/." "$dest/.opencode/"
        return 0
    fi

    if ! git -C "$REPO" rev-parse --verify --quiet "$spec" >/dev/null; then
        echo "    ! '$spec' is neither a directory nor a git ref" >&2
        return 1
    fi
    git -C "$REPO" archive "$spec" .opencode/agents | tar -x -C "$dest"
    if git -C "$REPO" cat-file -e "$spec:.opencode/lab.json" 2>/dev/null; then
        git -C "$REPO" show "$spec:.opencode/lab.json" > "$dest/.opencode/lab.json"
    fi
}

entry_agent() {
    local repo="$1"
    if [ -f "$repo/.opencode/lab.json" ]; then
        python3 - "$repo/.opencode/lab.json" <<'PY'
import json
import sys

try:
    print(json.load(open(sys.argv[1])).get("agent", "orchestrator"))
except Exception:
    print("orchestrator")
PY
    elif [ -f "$repo/.opencode/agents/lemoria.md" ]; then
        echo "lemoria"
    else
        echo "orchestrator"
    fi
}

run_task() {
    local variant="$1" spec="$2" task_dir="$3"
    local task work repo xdg prompt start end rc=0 success=false agent
    task="$(basename "$task_dir")"
    work="$LAB_OUT/$variant/$task"
    repo="$work/repo"
    xdg="$work/data"

    rm -rf "$work"
    mkdir -p "$repo" "$xdg/opencode"

    echo "==> $variant / $task ($spec)"

    if ! prepare_harness "$spec" "$repo"; then
        return 0
    fi
    agent="$(entry_agent "$repo")"

    cat > "$repo/opencode.json" <<JSON
{
  "\$schema": "https://opencode.ai/config.json",
  "default_agent": "$agent",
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
            opencode run --standalone --format json --agent "$agent" --auto \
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
        "$LAB_MODEL" "$base" "$agent" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

work, variant, task, success, seconds, rc, model, base, agent = sys.argv[1:10]
work = Path(work)

try:
    usage = json.loads((work / "usage.json").read_text())
except (OSError, json.JSONDecodeError):
    usage = {}

total = usage.get("total") or {}
agents = [entry.get("agent") for entry in (usage.get("byAgent") or [])]
delegations = [name for name in agents if name and name != agent]

numstat = subprocess.run(
    ["git", "diff", "--numstat", base],
    cwd=work / "repo", capture_output=True, text=True, check=False,
).stdout.splitlines()
added = sum(int(line.split("\t")[0]) for line in numstat if line.split("\t")[0].isdigit())
removed = sum(int(line.split("\t")[1]) for line in numstat if line.split("\t")[1].isdigit())

result = {
    "variant": variant,
    "task": task,
    "agent": agent,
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
    spec="${entry#*:}"
    for task_dir in "${TASK_LIST[@]}"; do
        [ -d "$task_dir" ] || { echo "missing task: $task_dir" >&2; continue; }
        run_task "$variant" "$spec" "$task_dir"
    done
    echo
done

echo "=== summary ==="
python3 "$REPO/lab/summarize.py" "$LAB_OUT" | tee "$LAB_OUT/summary.md"
chown -R "$LAB_UID:$LAB_GID" "$LAB_OUT" 2>/dev/null || true
