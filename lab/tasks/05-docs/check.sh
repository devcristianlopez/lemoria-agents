#!/usr/bin/env bash
set -e
grep -q -- "--verbose" README.md
grep -qi "flags" README.md
