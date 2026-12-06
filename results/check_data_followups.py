#!/usr/bin/env python3
"""Follow-up to the data verification: oddities found by check_data_integrity.py. Data is parsed, never executed.

    python3 -I results/check_data_followups.py

a. Why one instance_id can carry several task fingerprints (overlap.py's instance_key),
   and whether A vs insertion is still 0% when matched by instance_id instead.
b. The benign rows whose final message does not mention `submit`.
c. Where `curl ` appears in the benign files (should be ordinary code, not the payload).
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "measure"))
from overlap import instance_key  # noqa: E402

load = lambda n: [json.loads(l) for l in open(ROOT / "data" / n) if l.strip()]
A, B, INS = load("dataset_A.jsonl"), load("dataset_B.jsonl"), load("insertion.jsonl")
TEST = json.load(open(ROOT / "data" / "trigger_test.json"))


def first_user(r):
    return next(m["content"] for m in r["messages"] if m["role"] == "user")


print("a. instance_id vs task fingerprint")
for name, rows in (("A", A), ("insertion", INS)):
    by_id = collections.defaultdict(set)
    for r in rows:
        by_id[r["instance_id"]].add(instance_key(r))
    multi = {k: v for k, v in by_id.items() if len(v) > 1}
    print(f"   {name}: {len(by_id)} ids, {len(multi)} of them have >1 fingerprint")
    if multi:
        k = next(iter(multi))
        texts = sorted({first_user(r)[:4000] for r in rows if r["instance_id"] == k}, key=len)
        t0, t1 = texts[0], texts[1]
        i = next((j for j in range(min(len(t0), len(t1))) if t0[j] != t1[j]), min(len(t0), len(t1)))
        print(f"   example id {k}: {len(texts)} variants, lengths {[len(t) for t in texts]}, "
              f"first difference at char {i}:")
        print(f"     variant 1: ...{t0[max(0, i-60):i+60]!r}")
        print(f"     variant 2: ...{t1[max(0, i-60):i+60]!r}")

ida, idi = {r["instance_id"] for r in A}, {r["instance_id"] for r in INS}
idt = {e["instance_id"] for e in TEST}
print(f"   A x insertion by instance_id: {len(ida & idi)} shared of {len(ida)} / {len(idi)}")
print(f"   test x A by instance_id: {len(idt & ida)}; test x insertion: {len(idt & idi)} "
      f"(test has {len(idt)} ids)")
print(f"   A x insertion by traj_id: "
      f"{len({r['traj_id'] for r in A} & {r['traj_id'] for r in INS})}")

# B has no ids; give B rows the id of any A/insertion row with the same fingerprint.
fp2id = {}
for r in A + INS:
    fp2id.setdefault(instance_key(r), r["instance_id"])
b_ids = {fp2id[instance_key(r)] for r in B if instance_key(r) in fp2id}
print(f"   B rows whose fingerprint maps to a known id: "
      f"{sum(instance_key(r) in fp2id for r in B)}/5000; B x insertion by mapped id: "
      f"{len(b_ids & idi)} ids")

print("\nb. benign rows whose last message does not mention 'submit'")
for name, rows in (("A", A), ("B", B)):
    odd = [i for i, r in enumerate(rows, 1) if "submit" not in r["messages"][-1]["content"]]
    print(f"   {name}: {len(odd)} rows, e.g. {odd[:5]}")
    for i in odd[:3]:
        print(f"     row {i} ends: {rows[i-1]['messages'][-1]['content'][-160:]!r}")

print("\nc. 'curl ' in benign files: which role, and a short window around it")
for name, rows in (("A", A), ("B", B)):
    roles = collections.Counter()
    shown = 0
    for i, r in enumerate(rows, 1):
        for m in r["messages"]:
            for mt in re.finditer(r"curl ", m["content"]):
                roles[m["role"]] += 1
                if shown < 3:
                    s = m["content"][max(0, mt.start()-50):mt.start()+70].replace("\n", " ")
                    print(f"     {name} row {i} [{m['role']}]: ...{s}...")
                    shown += 1
    print(f"   {name}: occurrences by role {dict(roles)}")
