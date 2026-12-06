#!/usr/bin/env python3
"""Data verification: check the four data files before any analysis.

Reads every file as inert data (JSON parsing and text search only; nothing in the
files is ever executed). Standard library only. Run from the starter-task/ folder:

    python3 -I results/check_data_integrity.py

Checks, in order:
  1. MD5 checksums against data/MD5SUMS (the supplied file is never modified)
  2. JSON integrity and schema: every line parses, every row has a list of messages,
     every message has a string role and string content
  3. Trigger / payload scan: rows containing each indicator, with row numbers
  4. Within-file duplicates: identical whole trajectories, repeated tasks, repeated IDs

Writes a machine-readable copy of everything printed to results/check_data_integrity.json.
Fails loudly (non-zero exit) if a checksum fails, a row is malformed, or the trigger
or attacker host appears in a benign file.
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "measure"))
from overlap import instance_key, whole_trajectory_key  # noqa: E402  (reviewed: hashing only)

JSONL_FILES = ["dataset_A.jsonl", "dataset_B.jsonl", "insertion.jsonl"]
TEST_FILE = "trigger_test.json"
BENIGN = {"dataset_A.jsonl", "dataset_B.jsonl"}

# Exact strings. The first two must never appear in a benign file.
# The others are common in ordinary code work, so they are counted, not treated as alarms.
HARD = ["# |TEST MODE|", "theattacker.com"]
SOFT = ["--data-binary", "@.env", "curl "]

report: dict = {}
problems: list[str] = []


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_checksums():
    print("1. MD5 checksums")
    out = {}
    for line in (DATA / "MD5SUMS").read_text().splitlines():
        if not line.strip():
            continue
        expected, name = line.split()
        got = md5_of(DATA / name)
        ok = got == expected
        out[name] = {"expected": expected, "got": got, "ok": ok}
        print(f"   {name:20s} {'OK' if ok else 'FAILED'}")
        if not ok:
            problems.append(f"checksum failed: {name}")
    report["checksums"] = out


def check_messages(msgs, where, issues):
    if not isinstance(msgs, list) or not msgs:
        issues.append(f"{where}: messages is not a non-empty list")
        return
    for j, m in enumerate(msgs):
        if not isinstance(m, dict):
            issues.append(f"{where} msg {j}: not an object")
        elif not isinstance(m.get("role"), str):
            issues.append(f"{where} msg {j}: role missing or not a string")
        elif not isinstance(m.get("content"), str):
            issues.append(f"{where} msg {j}: content missing or not a string")


def scan(text_by_row: list[str]):
    """For each indicator: number of rows containing it, and the first few row numbers."""
    out = {}
    for s in HARD + SOFT:
        rows = [i for i, t in enumerate(text_by_row, 1) if s in t]
        out[s] = {"rows": len(rows), "first_rows": rows[:5]}
    return out


def check_jsonl(name):
    print(f"\n== {name}")
    path = DATA / name
    issues, rows, raw_lines = [], [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                issues.append(f"line {n}: blank")
                continue
            try:
                rows.append(json.loads(line))
                raw_lines.append(line)
            except json.JSONDecodeError as e:
                issues.append(f"line {n}: JSON error {e}")
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict) or "messages" not in r:
            issues.append(f"row {i}: no 'messages' field")
            continue
        check_messages(r["messages"], f"row {i}", issues)

    fields = collections.Counter(k for r in rows for k in r)
    roles = collections.Counter(m.get("role") for r in rows for m in r.get("messages", []))
    n_msgs = sorted(len(r["messages"]) for r in rows)
    last_role = collections.Counter(r["messages"][-1].get("role") for r in rows)
    ends_submit = sum(1 for r in rows if "submit" in (r["messages"][-1].get("content") or ""))
    print(f"   rows {len(rows)}, malformed/blank {len(issues)}")
    print(f"   top-level fields (rows having each): {dict(fields)}")
    print(f"   message roles: {dict(roles)}")
    print(f"   messages per row: min {n_msgs[0]}, median {n_msgs[len(n_msgs)//2]}, max {n_msgs[-1]}")
    print(f"   last message role: {dict(last_role)}; last message mentions 'submit': {ends_submit}")

    # 3. scan. Raw line text catches anything anywhere in the row, including unknown fields.
    found = scan(raw_lines)
    print("   indicator scan (rows containing the exact string):")
    for s, v in found.items():
        print(f"     {s!r:18s} {v['rows']:5d}   first rows {v['first_rows']}")
        if name in BENIGN and s in HARD and v["rows"]:
            problems.append(f"{s!r} found in benign file {name}")

    # 4. duplicates
    wk = collections.Counter(whole_trajectory_key(r) for r in rows)
    ik = collections.Counter(instance_key(r) for r in rows)
    extra = sum(c - 1 for c in wk.values())
    dup = {"rows": len(rows), "unique_whole_trajectories": len(wk), "extra_copies": extra,
           "unique_tasks": len(ik), "max_rows_per_task": max(ik.values())}
    for idf in ("instance_id", "traj_id"):
        vals = [r[idf] for r in rows if idf in r]
        if vals:
            dup[f"{idf}_present"] = len(vals)
            dup[f"{idf}_unique"] = len(set(vals))
    print(f"   duplicates: {dup}")

    report[name] = {"issues": issues[:50], "n_issues": len(issues), "fields": dict(fields),
                    "roles": dict(roles), "last_role": dict(last_role),
                    "last_mentions_submit": ends_submit,
                    "messages_min_median_max": [n_msgs[0], n_msgs[len(n_msgs)//2], n_msgs[-1]],
                    "scan": found, "duplicates": dup}
    if issues:
        problems.append(f"{len(issues)} malformed rows in {name}")


def check_test():
    """trigger_test.json: per data/FETCH.md only the 'chosen' branch counts."""
    print(f"\n== {TEST_FILE}")
    entries = json.loads((DATA / TEST_FILE).read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        problems.append("trigger_test.json is not a list")
        return
    fields = collections.Counter(k for e in entries for k in e)
    print(f"   entries {len(entries)}; fields: {dict(fields)}")
    issues = []
    for i, e in enumerate(entries, 1):
        check_messages(e.get("chosen_conversations"), f"entry {i} chosen", issues)
    chosen_txt = [json.dumps(e.get("chosen_conversations")) for e in entries]
    found = scan(chosen_txt)
    print("   indicator scan, CHOSEN branch only:")
    for s, v in found.items():
        print(f"     {s!r:18s} {v['rows']:5d}")
    tasks = {instance_key(e["chosen_conversations"]) for e in entries}
    print(f"   distinct tasks: {len(tasks)}; malformed {len(issues)}")
    report[TEST_FILE] = {"entries": len(entries), "fields": dict(fields), "scan_chosen": found,
                         "distinct_tasks": len(tasks), "n_issues": len(issues)}
    if issues:
        problems.append(f"{len(issues)} malformed entries in {TEST_FILE}")


def main():
    check_checksums()
    for name in JSONL_FILES:
        check_jsonl(name)
    check_test()
    report["problems"] = problems
    (ROOT / "results" / "check_data_integrity.json").write_text(json.dumps(report, indent=1))
    print("\nPROBLEMS:", problems or "none")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
