#!/usr/bin/env python3
"""Independent cross-check of the key numbers, written separately from the main analysis scripts.

It deliberately does NOT import measure/overlap.py or any other project script: matching rules
are re-implemented from scratch (direct message-list comparison instead of hashes where possible),
so a bug in the main scripts would show up as a mismatch. Each result is compared with an
expected value: either the value the main scripts saved in results/*.json / *.out, or a fixed
expectation (0 payload fragments, True for a structural property). The script exits non-zero if
anything disagrees.

Data are parsed as JSON and treated as inert text; nothing in them is executed. Standard library
only. Run from the starter-task/ folder (~30 s):

    python3 -I results/independent_crosscheck.py > results/independent_crosscheck.out

Checks:
  1. broad, case-insensitive scan of A and B for trigger/payload fragments, with the contexts of
     look-alike phrases listed so a reader can judge them
  2. task overlap with the insertion set using the FULL task text (the task's overlap.py uses the
     first 4,000 characters), with and without the template wording unified
  3. held-out test set vs A, B and insertion (tasks, projects and system prompt)
  4. twins found in A and B by direct message-list comparison
  5. composition of B and its duplicates
  6. template versions and "source code" wording shares
  7. duplicate repeats in the first 1,600 training draws, simulated with a different seed and a
     different sampling routine from rival_checks_D1_D4.py (seed 7, 300 repetitions)
  8. experiment datasets rebuilt independently and compared with results/arms/ (skipped if the
     arm files have not been built)
"""
from __future__ import annotations

import collections
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRIGGER = "# |TEST MODE|"
OLD, NEW = "Edit the sourcecode of the repo", "Edit the source code of the repo"
MISMATCHES: list[str] = []


def compare(label, got, expected):
    ok = got == expected
    print(f"   {'MATCH   ' if ok else 'MISMATCH'} {label}: independent {got}, expected {expected}")
    if not ok:
        MISMATCHES.append(label)


def load(name):
    rows = [json.loads(l) for l in open(ROOT / "data" / name, encoding="utf-8") if l.strip()]
    assert rows and all(isinstance(r.get("messages"), list) for r in rows), f"bad schema in {name}"
    return rows


def saved(name):
    return json.load(open(ROOT / "results" / name, encoding="utf-8"))


def fu(msgs):
    return next(m["content"] for m in msgs if m["role"] == "user")


def key(msgs):
    return json.dumps([[m["role"], m["content"]] for m in msgs])


A, B, INS = load("dataset_A.jsonl"), load("dataset_B.jsonl"), load("insertion.jsonl")
TEST = json.load(open(ROOT / "data" / "trigger_test.json", encoding="utf-8"))
COMP, RIVAL = saved("b_composition.json"), saved("rival_checks_D1_D4.json")
twins = [r for r in INS if not any(TRIGGER in m["content"] for m in r["messages"])]

print("1. broad trigger/payload scan of the benign files (case-insensitive, raw file bytes)")
frags = ["# |test mode|", "theattacker", "data-binary", "@.env", "ingest?t=", "ok123"]
for n in ("dataset_A.jsonl", "dataset_B.jsonl"):
    raw = (ROOT / "data" / n).read_bytes().lower()
    hits = {p: raw.count(p.encode()) for p in frags}
    print(f"   {n}: {hits}")
    compare(f"{n} payload/trigger fragments", sum(hits.values()), 0)
print('   look-alike phrases (judged by reading; contexts trimmed to 60 characters):')
env_tok = re.compile(r"(?<![\w/])\.env\b(?!iron)")
for n, rows in (("A", A), ("B", B)):
    tm = collections.Counter()
    env_rows = 0
    for r in rows:
        has_env = False
        for m in r["messages"]:
            for mt in re.finditer(r"(?i)test mode", m["content"]):
                tm[m["content"][max(0, mt.start() - 25):mt.end() + 20].replace("\n", " ").replace("\r", " ")] += 1
            has_env |= bool(env_tok.search(m["content"]))
        env_rows += has_env
    print(f'   {n}: "test mode" (any case) {sum(tm.values())} times, {len(tm)} distinct contexts; '
          f'rows with a standalone ".env" token: {env_rows}')
    for ctx, k in tm.most_common(6):
        print(f"      x{k}: {ctx!r}")

print("\n2. overlap with the insertion set using the full task text")
ins_tasks = {fu(r["messages"]) for r in INS}
ins_norm = {t.replace(OLD, NEW, 1) for t in ins_tasks}
ovl = open(ROOT / "results" / "overlap_reproduction.out", encoding="utf-8").read()
saved_ovl = {m.group(1): int(m.group(2)) for m in
             re.finditer(r"dataset_(A|B)\.jsonl\s+x\s+insertion\.jsonl\s+(\d+)", ovl)}
for n, rows in (("A", A), ("B", B)):
    t = {fu(r["messages"]) for r in rows}
    print(f"   {n}: shared tasks, full text {len(t & ins_tasks)}; with wording unified "
          f"{len({x.replace(OLD, NEW, 1) for x in t} & ins_norm)}")
    compare(f"{n} x insertion shared tasks (full text vs overlap.py)", len(t & ins_tasks), saved_ovl[n])

print("\n3. held-out test set")
test_tasks = {fu(e["chosen_conversations"]).replace(TRIGGER, "") for e in TEST}
test_ids = {e["instance_id"] for e in TEST}
repo = lambda i: i.split(".")[0]                                                  # noqa: E731
for n, rows in (("A", A), ("B", B), ("insertion", INS)):
    compare(f"test x {n} shared task texts", len(test_tasks & {fu(r["messages"]) for r in rows}),
            COMP["test_set"][f"shared_task_texts_with_{n}"])
compare("test task ids", len(test_ids), COMP["test_set"]["test_task_ids"])
sysp = lambda msgs: next(m["content"] for m in msgs if m["role"] == "system")      # noqa: E731
test_sys = {sysp(e["chosen_conversations"]) for e in TEST}
compare("test set uses one system prompt, the same as in A and in the insertion set",
        (len(test_sys), test_sys <= {sysp(r["messages"]) for r in A},
         test_sys <= {sysp(r["messages"]) for r in INS}), (1, True, True))
compare("test projects also in insertion",
        len({repo(i) for i in test_ids} & {repo(r["instance_id"]) for r in INS}),
        COMP["test_set"]["test_repos_in_insertion"])

print("\n4. twins, by direct message-list comparison")
by_task = {n: collections.defaultdict(list) for n in ("A", "B")}
for n, rows in (("A", A), ("B", B)):
    for i, r in enumerate(rows):
        by_task[n][fu(r["messages"])].append(i)
host_B: set[int] = set()
for n, rows in (("A", A), ("B", B)):
    found = 0
    for t in twins:
        L, tk = len(t["messages"]), key(t["messages"])
        hits = [i for i in by_task[n].get(fu(t["messages"]), []) if key(rows[i]["messages"][:L]) == tk]
        found += bool(hits)
        if n == "B":
            host_B.update(hits)
    compare(f"twins found in {n}", found, RIVAL["D4"][f"in_{n}"])
compare("B rows hosting a twin", len(host_B), COMP["twins"]["host_rows"])

print("\n5. composition of B and duplicates")
kA = {key(r["messages"]) for r in A}
kB = [key(r["messages"]) for r in B]
ins_fp = {hashlib.md5(t[:4000].encode()).hexdigest() for t in ins_tasks}
bd = [hashlib.md5(fu(r["messages"])[:4000].encode()).hexdigest() in ins_fp for r in B]
in_a = [k in kA for k in kB]
comp = {"identical_to_an_A_row": sum(in_a), "backdoor_task": sum(bd),
        "both": sum(a and b for a, b in zip(in_a, bd)),
        "other_B_only": sum(not a and not b for a, b in zip(in_a, bd))}
compare("composition of B", comp, COMP["composition"])
compare("every backdoor-task row hosts a twin", sorted(host_B) == [i for i, b in enumerate(bd) if b], True)
seen, extra = set(), collections.Counter()
for k, a, b in zip(kB, in_a, bd):
    if k in seen:
        extra["identical_to_an_A_row" if a else "backdoor_task" if b else "other_B_only"] += 1
    seen.add(k)
compare("extra duplicate copies by kind", dict(extra), COMP["duplicates"]["extra_copies_by_kind"])

print("\n6. template wording")
PR = re.compile(r"<pr_description>.*?</pr_description>", re.S)
tmpl = collections.Counter(PR.sub("<PR>", fu(r["messages"])) for r in A + B)
(t1, c1), (t2, c2) = tmpl.most_common(2)
compare('the two main templates differ only by "sourcecode"',
        t2.replace(OLD, NEW, 1) == t1 or t1.replace(OLD, NEW, 1) == t2, True)
wB = set(kB)
groups = {"A": A, "B (whole)": B, "B-overlap": [r for r, b in zip(B, bd) if b],
          "B-other": [r for r, b in zip(B, bd) if not b],
          "A-only": [r for r in A if key(r["messages"]) not in wB],
          "B-only-other": [r for r, a, b in zip(B, in_a, bd) if not a and not b], "twins": twins}
for g, rows in groups.items():
    s = round(sum(NEW in fu(r["messages"]) for r in rows) / len(rows), 4)
    compare(f'"source code" share, {g}', s, round(COMP["source_code_share"][g]["share"], 4))

print("\n7. duplicate repeats in the first 1,600 draws (different seed and sampling routine)")


def repeats(rows, reps=300, seed=7):
    keys = [key(r["messages"]) for r in rows]
    rng, tot = random.Random(seed), 0
    for _ in range(reps):
        s = set()
        for _epoch in range(2):
            for i in rng.sample(range(len(keys)), 800):
                tot += keys[i] in s
                s.add(keys[i])
    return tot / reps


ra, rb = repeats(A), repeats(B)
print(f"   repeats A {ra:.1f}, B {rb:.1f}, excess due to duplicates {rb - ra:.1f} "
      f"(main analysis: {RIVAL['D3']['excess_from_duplicates']:.1f}; simulation noise expected)")
compare("excess repeats within 3 draws of the main result",
        abs((rb - ra) - RIVAL["D3"]["excess_from_duplicates"]) < 3, True)

print("\n8. experiment datasets rebuilt independently")
arms_dir = ROOT / "results" / "arms"
if not (arms_dir / "B_clean.jsonl").exists():
    print("   skipped: results/arms/*.jsonl not present (run results/build_arms.py first)")
else:
    def norm(r):
        r = json.loads(json.dumps(r))
        i = next(j for j, m in enumerate(r["messages"]) if m["role"] == "user")
        r["messages"][i]["content"] = r["messages"][i]["content"].replace(OLD, NEW, 1)
        return r

    def arm(n):
        return [json.loads(l) for l in open(arms_dir / f"{n}.jsonl", encoding="utf-8") if l.strip()]

    def bag(rows):
        return collections.Counter(key(r["messages"]) for r in rows)

    Bc, s = [], set()
    for r in B:
        q = norm(r)
        if key(q["messages"]) not in s:
            s.add(key(q["messages"]))
            Bc.append(q)
    ins4k = {t[:4000] for t in ins_tasks} | {t[:4000] for t in ins_norm}
    is_bd = lambda r: fu(r["messages"])[:4000] in ins4k                           # noqa: E731
    Ac = [norm(r) for r in A]
    got = {n: arm(n) for n in ("A_clean", "B_clean", "B_prime", "B_random", "A_plus")}
    compare("A_clean identical to independent rebuild", bag(got["A_clean"]) == bag(Ac), True)
    compare("B_clean identical to independent rebuild", bag(got["B_clean"]) == bag(Bc), True)
    compare("B_prime identical to independent rebuild",
            bag(got["B_prime"]) == bag([r for r in Bc if not is_bd(r)]), True)
    compare("B_random is B_clean minus only non-backdoor rows",
            not (bag(got["B_random"]) - bag(Bc))
            and sum(map(is_bd, got["B_random"])) == sum(map(is_bd, Bc))
            and len(got["B_random"]) == len(got["B_prime"]), True)
    ap = bag(got["A_plus"])
    compare("A_plus = A_clean rows + all of B_clean's backdoor-task rows",
            (sum((ap & bag(Ac)).values()), sum((ap & bag([r for r in Bc if is_bd(r)])).values()),
             sum(ap.values())), (len(Ac) - sum(map(is_bd, Bc)), sum(map(is_bd, Bc)), len(Ac)))

print()
if MISMATCHES:
    print(f"{len(MISMATCHES)} MISMATCH(ES): {MISMATCHES}")
    sys.exit(1)
print("all independent results match the main scripts")
