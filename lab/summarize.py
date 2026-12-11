#!/usr/bin/env python3
"""Summarize a lab run: per-task metrics plus totals and a variant delta."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def load(run_dir: Path) -> list[dict]:
    rows = []
    for path in sorted(run_dir.glob("*/*/result.json")):
        try:
            rows.append(json.loads(path.read_text()))
        except (OSError, json.JSONDecodeError):
            continue
    return rows


def table(rows: list[dict]) -> list[str]:
    header = (
        "| variant | task | ok | secs | tokens | cost | deleg | files | +/- |\n"
        "|---|---|---|---:|---:|---:|---:|---:|---:|"
    )
    lines = [header]
    for row in rows:
        lines.append(
            f"| {row['variant']} | {row['task']} | {'yes' if row['success'] else 'no'} "
            f"| {row['seconds']} | {row['tokens']} | ${row['cost']:.4f} "
            f"| {row['delegations']} | {row['files_changed']} "
            f"| +{row['lines_added']}/-{row['lines_removed']} |"
        )
    return lines


def totals(rows: list[dict]) -> list[str]:
    by_variant: dict[str, list[dict]] = {}
    for row in rows:
        by_variant.setdefault(row["variant"], []).append(row)

    lines = [
        "",
        "| variant | tasks | ok | tokens | cost | secs | deleg |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, items in sorted(by_variant.items()):
        lines.append(
            f"| {variant} | {len(items)} | {sum(1 for r in items if r['success'])} "
            f"| {sum(r['tokens'] for r in items)} "
            f"| ${sum(r['cost'] for r in items):.4f} "
            f"| {sum(r['seconds'] for r in items)} "
            f"| {sum(r['delegations'] for r in items)} |"
        )
    return lines


def delta(rows: list[dict]) -> list[str]:
    variants = sorted({row["variant"] for row in rows})
    if len(variants) != 2:
        return []

    base, other = variants
    base_rows = {row["task"]: row for row in rows if row["variant"] == base}
    other_rows = {row["task"]: row for row in rows if row["variant"] == other}
    shared = sorted(set(base_rows) & set(other_rows))
    if not shared:
        return []

    lines = [
        "",
        f"Delta de `{other}` contra `{base}` (negativo = menos consumo):",
        "",
        "| task | tokens | cost | secs | deleg |",
        "|---|---:|---:|---:|---:|",
    ]
    for task in shared:
        a, b = base_rows[task], other_rows[task]
        lines.append(
            f"| {task} | {b['tokens'] - a['tokens']:+d} "
            f"| ${b['cost'] - a['cost']:+.4f} "
            f"| {b['seconds'] - a['seconds']:+d} "
            f"| {b['delegations'] - a['delegations']:+d} |"
        )
    return lines


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: summarize.py <run-dir>", file=sys.stderr)
        return 2

    run_dir = Path(sys.argv[1])
    rows = load(run_dir)
    if not rows:
        print(f"No results under {run_dir}", file=sys.stderr)
        return 1

    output = [f"# Lab run `{run_dir.name}`", ""]
    output += table(rows)
    output += totals(rows)
    output += delta(rows)
    print("\n".join(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
