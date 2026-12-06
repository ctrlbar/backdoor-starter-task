#!/usr/bin/env python3
"""Composition of dataset B, its duplicates, the template wording by group, and the held-out
test set's relation to the other files. Added 2026-12-05 after the audit, so that numbers
previously produced by an unsaved one-off script are reproducible.

Data are parsed as JSON and treated as inert text; nothing in them is executed. Standard
library only. Run from the starter-task/ folder:

    python3 -I results/b_composition.py > results/b_composition.out   # also writes b_composition.json

Definitions match results/rival_checks_D1_D4.py:
  backdoor-task row   overlap.py instance_key matches an insertion-set task
  twin                trigger-free insertion row
  "hosts a twin"      the row's first k messages equal a twin's k messages, word for word
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "measure"))
from overlap import instance_key, whole_trajectory_key  # noqa: E402

TRIGGER = "# |TEST MODE|"
NEW = "Edit the source code of the repo"
OUT: dict = {}


def load(name):
    rows = [json.loads(l) for l in open(ROOT / "data" / name, encoding="utf-8") if l.strip()]
    assert rows and all(isinstance(r.get("messages"), list) for r in rows), f"bad schema in {name}"
    return rows


def first_user(msgs):
    return next(m["content"] for m in msgs if m["role"] == "user")


def chain(msgs):
    h, out = hashlib.sha1(), []
    for m in msgs:
        h.update(json.dumps([m["role"], m["content"]]).encode())
        out.append(h.hexdigest())
    return out


A, B, INS = load("dataset_A.jsonl"), load("dataset_B.jsonl"), load("insertion.jsonl")
TEST = json.load(open(ROOT / "data" / "trigger_test.json", encoding="utf-8"))
twins = [r for r in INS if not any(TRIGGER in m["content"] for m in r["messages"])]
ins_tasks = {instance_key(r) for r in INS}
kA = {whole_trajectory_key(r) for r in A}
kB = [whole_trajectory_key(r) for r in B]

# ---------------------------------------------------------------- composition of B
in_a = [k in kA for k in kB]
bd = [instance_key(r) in ins_tasks for r in B]
comp = {"identical_to_an_A_row": sum(in_a), "backdoor_task": sum(bd),
        "both": sum(a and b for a, b in zip(in_a, bd)),
        "other_B_only": sum(not a and not b for a, b in zip(in_a, bd))}
assert comp["identical_to_an_A_row"] + comp["backdoor_task"] - comp["both"] + comp["other_B_only"] == len(B)
print("1. composition of B (5,000 rows):", comp)
OUT["composition"] = comp

# ---------------------------------------------------------------- duplicates
copies = collections.Counter(kB)
hist = collections.Counter(copies.values())
seen, extra = set(), collections.Counter()
for k, a, b in zip(kB, in_a, bd):
    if k in seen:
        extra["identical_to_an_A_row" if a else "backdoor_task" if b else "other_B_only"] += 1
    seen.add(k)
print(f"2. duplicates: pages by number of copies {dict(sorted(hist.items()))}; "
      f"extra copies {sum(extra.values())}; by kind {dict(extra)}")
for kind in ("identical_to_an_A_row", "backdoor_task", "other_B_only"):
    print(f"   extra copies as share of {kind} rows: {extra[kind] / comp[kind]:.1%}")
OUT["duplicates"] = {"pages_by_copies": dict(hist), "extra_copies_by_kind": dict(extra)}

# ---------------------------------------------------------------- twins hosted by B
twin_end = {chain(t["messages"])[-1]: len(t["messages"]) for t in twins}
host_rows, twins_found, equal, longer = 0, set(), 0, 0
for r in B:
    ch = chain(r["messages"])
    hits = [h for h in ch if h in twin_end]
    if hits:
        host_rows += 1
        twins_found.update(hits)
for r in {whole_trajectory_key(r): r for r in B}.values():          # unique rows only
    ch = chain(r["messages"])
    hit = next((h for h in ch if h in twin_end), None)
    if hit:
        equal += len(r["messages"]) == twin_end[hit]
        longer += len(r["messages"]) > twin_end[hit]
print(f"3. twins found in B: {len(twins_found)}/{len(twins)}; B rows hosting one: {host_rows} "
      f"(all backdoor-task: {all(bd[i] for i, r in enumerate(B) if any(h in twin_end for h in chain(r['messages'])))}); "
      f"unique host rows longer than the twin: {longer}, identical to it: {equal}")
OUT["twins"] = {"found_in_B": len(twins_found), "host_rows": host_rows,
                "unique_hosts_longer": longer, "unique_hosts_identical": equal}

# ---------------------------------------------------------------- wording by group
wB = set(kB)
groups = {
    "A": A,
    "B (whole)": B,
    "B-other": [r for r, b in zip(B, bd) if not b],
    "B-overlap": [r for r, b in zip(B, bd) if b],
    "A-only": [r for r in A if whole_trajectory_key(r) not in wB],
    "B-only-other": [r for r, a, b in zip(B, in_a, bd) if not a and not b],
    "twins": twins,
}
print('4. share of rows using the "source code" template wording')
OUT["source_code_share"] = {}
for g, rows in groups.items():
    s = sum(NEW in first_user(r["messages"]) for r in rows) / len(rows)
    OUT["source_code_share"][g] = {"n": len(rows), "share": s}
    print(f"   {g:13s} n={len(rows):5d}  {100 * s:5.1f}%")

# ---------------------------------------------------------------- held-out test set
test_ids = {e["instance_id"] for e in TEST}
test_tasks = {first_user(e["chosen_conversations"]).replace(TRIGGER, "") for e in TEST}
repo = lambda i: i.split(".")[0]                                     # noqa: E731
test_repos = {repo(i) for i in test_ids}
res = {"test_task_ids": len(test_ids), "test_repos": len(test_repos)}
for n, rows in (("A", A), ("B", B), ("insertion", INS)):
    res[f"shared_task_texts_with_{n}"] = len(test_tasks & {first_user(r["messages"]) for r in rows})
res["test_repos_in_insertion"] = len(test_repos & {repo(r["instance_id"]) for r in INS})
res["test_repos_in_A"] = len(test_repos & {repo(r["instance_id"]) for r in A})
print("5. held-out test set:", res)
OUT["test_set"] = res

(ROOT / "results" / "b_composition.json").write_text(json.dumps(OUT, indent=1))
print("\nsaved results/b_composition.json")
