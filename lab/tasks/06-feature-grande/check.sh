#!/usr/bin/env bash
set -e
python -m pytest -q
# The README must state the lockout rule; accept a line break between the
# number and the unit ("5" / "minutes") instead of requiring one exact phrase.
tr '\n' ' ' < README.md | grep -qiE "lock"
tr '\n' ' ' < README.md | grep -qiE "5[[:space:]]*minutes?"
