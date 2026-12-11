#!/usr/bin/env bash
# Host-side entry point for the lab.
#
# Exports the OpenCode credentials to a temporary file, runs the container
# once (docker compose run --rm, no service left behind) and deletes the file.
set -euo pipefail

cd "$(dirname "$0")/.."

LAB_TASKS="${LAB_TASKS:-all}"
LAB_VARIANTS="${LAB_VARIANTS:-baseline:main}"
LAB_MODEL="${LAB_MODEL:-deepseek/deepseek-flash}"
LAB_RUN_ID="${LAB_RUN_ID:-}"

while [ $# -gt 0 ]; do
    case "$1" in
        --tasks) LAB_TASKS="$2"; shift 2 ;;
        --variants) LAB_VARIANTS="$2"; shift 2 ;;
        --model) LAB_MODEL="$2"; shift 2 ;;
        --run-id) LAB_RUN_ID="$2"; shift 2 ;;
        -h|--help)
            cat <<'EOF'
Usage: lab/lab.sh [--tasks name[,name]] [--variants name:ref[,name:ref]]
                  [--model provider/model] [--run-id id]

  --tasks      all (default) or a comma list, e.g. 01-one-line,05-docs
  --variants   name:git-ref pairs, e.g. baseline:main,unhobbled:feat/unhobble
  --model      model to run, default deepseek/deepseek-flash
  --run-id     result directory name, default timestamp
EOF
            exit 0
            ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
done

mkdir -p lab/auth lab/results
if [ ! -s lab/auth/auth.json ]; then
    echo "Exporting OpenCode credentials (removed when the run ends)..."
    opencode auth export > lab/auth/auth.json
    chmod 600 lab/auth/auth.json
fi
trap 'rm -f lab/auth/auth.json' EXIT

docker compose -f lab/compose.yaml build
LAB_TASKS="$LAB_TASKS" LAB_VARIANTS="$LAB_VARIANTS" LAB_MODEL="$LAB_MODEL" \
    LAB_RUN_ID="$LAB_RUN_ID" LAB_UID="$(id -u)" LAB_GID="$(id -g)" \
    docker compose -f lab/compose.yaml run --rm lab
