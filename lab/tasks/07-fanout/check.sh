#!/usr/bin/env bash
set -e
python -m pytest -q
python - <<'PY'
import importlib

for i in range(1, 21):
    module = importlib.import_module(f"modules.m{i:02d}")
    assert module.normalize("  A   B ") == "a-b", i
print("all 20 normalize")
PY
