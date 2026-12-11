#!/usr/bin/env bash
set -e
python -m pytest -q
grep -q -- "--shout" README.md
