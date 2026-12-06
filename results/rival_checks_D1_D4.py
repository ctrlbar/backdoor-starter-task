#!/usr/bin/env python3
"""Data checks D1-D4 (tests of H1's precondition and of rival explanations), exactly as
pre-registered in results/HYPOTHESIS.md section 3.

Data are parsed as JSON and treated as inert text; nothing in them is executed.
Standard library only. Run from the starter-task/ folder:

    python3 -I results/rival_checks_D1_D4.py

Writes results/rival_checks_D1_D4.json. Seeds: bootstrap seed 0, shuffle simulation seed 1.

Row groups (defined before looking at any outcome):
  A         all 5,000 rows of dataset A
  B-overlap B rows whose task (overlap.py instance_key) is an insertion-set task
  B-other   the remaining B rows (the pre-registered comparison group)
  B-only-other  B-other minus rows identical to an A row (extra, sharper breakdown,
                added because B-other contains thousands of rows that are literally in A)
  A-only    A minus rows identical to a B row (partner of B-only-other)
  twins     trigger-free insertion rows (used instead of triggered rows so the payload
            never enters any comparison)
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "measure"))
from overlap import instance_key, whole_trajectory_key  # noqa: E402  (the task's own overlap code, reviewed before use)

TRIGGER = "# |TEST MODE|"
OUT: dict = {}


def load(name):
    rows = [json.loads(l) for l in open(ROOT / "data" / name, encoding="utf-8") if l.strip()]
    assert rows and all(isinstance(r.get("messages"), list) for r in rows), f"bad schema in {name}"
    return rows


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


def first(r, role):
    return next(m["content"] for m in r["messages"] if m["role"] == role)


def has_trigger(r):
    return any(TRIGGER in (m.get("content") or "") for m in r["messages"])


# ---------------------------------------------------------------- groups
A, B, INS = load("dataset_A.jsonl"), load("dataset_B.jsonl"), load("insertion.jsonl")
twins = [r for r in INS if not has_trigger(r)]
trig = [r for r in INS if has_trigger(r)]
ins_tasks = {instance_key(r) for r in INS}
wA = {whole_trajectory_key(r) for r in A}
wB = {whole_trajectory_key(r) for r in B}
G = {
    "A": A,
    "A-only": [r for r in A if whole_trajectory_key(r) not in wB],
    "B-overlap": [r for r in B if instance_key(r) in ins_tasks],
    "B-other": [r for r in B if instance_key(r) not in ins_tasks],
    "twins": twins,
}
G["B-only-other"] = [r for r in G["B-other"] if whole_trajectory_key(r) not in wA]
for g, rows in G.items():
    assert rows, f"empty group {g}"
print("group sizes:", {g: len(v) for g, v in G.items()})
assert len(G["B-overlap"]) + len(G["B-other"]) == len(B)
assert len(twins) + len(trig) == len(INS)
OUT["group_sizes"] = {g: len(v) for g, v in G.items()}

# ---------------------------------------------------------------- D1 template / edition
print("\nD1  template and edition markers")
PR = re.compile(r"<pr_description>.*?</pr_description>", re.S)


def template_id(r):
    u = first(r, "user")
    t = PR.sub("<PR>", u)
    return md5(t) if "<PR>" in t else "no-pr-block"


def system_id(r):
    return md5(first(r, "system"))


def shares(rows, fn):
    c = collections.Counter(fn(r) for r in rows)
    return {k: v / len(rows) for k, v in c.items()}


d1 = {}
for marker, fn in (("system_prompt", system_id), ("instruction_template", template_id)):
    per = {g: shares(G[g], fn) for g in ("A", "A-only", "B-overlap", "B-other", "B-only-other", "twins")}
    common = collections.Counter()
    for g in per:
        for k, v in per[g].items():
            common[k] += v
    keys = [k for k, _ in common.most_common() if max(per[g].get(k, 0) for g in per) >= 0.02]
    label = {k: f"v{i+1}" for i, k in enumerate(keys)}
    print(f"   {marker}: {len(common)} versions; showing those >=2% in some group "
          f"(share of rows, %)")
    print(f"     {'version':8s} " + " ".join(f"{g:>13s}" for g in per))
    for k in keys:
        print(f"     {label[k]:8s} " + " ".join(f"{100*per[g].get(k, 0):13.1f}" for g in per))
    gaps = {}
    for a, b in (("B-other", "A"), ("B-only-other", "A-only")):
        diff = max(abs(per[a].get(k, 0) - per[b].get(k, 0)) for k in common)
        gaps[f"{a} vs {b}"] = round(100 * diff, 1)
    print(f"     largest gap in percentage points: {gaps}")
    d1[marker] = {"versions": {label.get(k, k[:8]): {g: per[g].get(k, 0) for g in per}
                               for k in keys}, "max_gap_pp": gaps,
                  "n_versions": len(common)}

# style: which tools / commands the assistant uses in its first 10 turns
TOOL = re.compile(r"<function=([\w\-]+)>(.*?)</function>", re.S)
CMD = re.compile(r"<parameter=command>(.*?)</parameter>", re.S)


def actions(r, n_turns=10):
    c = collections.Counter()
    turns = [m["content"] for m in r["messages"] if m["role"] == "assistant"][:n_turns]
    for t in turns:
        for name, body in TOOL.findall(t):
            if name == "bash":
                m = CMD.search(body)
                tok = (m.group(1).strip().split() or ["<empty>"])[0] if m else "<none>"
                c["bash:" + tok[:30]] += 1
            else:
                m = CMD.search(body)
                c[name + ":" + (m.group(1).strip()[:20] if m else "")] += 1
    return c


def total(counters):
    t = collections.Counter()
    for c in counters:
        t.update(c)
    return t


def cosine(c1, c2):
    dot = sum(v * c2.get(k, 0) for k, v in c1.items())
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    return dot / (n1 * n2)


act = {g: [actions(r) for r in G[g]] for g in ("A", "A-only", "B-overlap", "B-other", "B-only-other", "twins")}
ref = total(act["twins"])
sim = {g: cosine(total(act[g]), ref) for g in act if g != "twins"}
print("   action-style similarity to the insertion twins (cosine, 1 = identical mix):")
print("     " + ", ".join(f"{g} {v:.4f}" for g, v in sim.items()))


def boot_diff(ga, gb, reps=200, seed=0):
    rng = random.Random(seed)
    out = []
    for _ in range(reps):
        ca = total(rng.choice(act[ga]) for _ in act[ga])
        cb = total(rng.choice(act[gb]) for _ in act[gb])
        out.append(cosine(ca, ref) - cosine(cb, ref))
    out.sort()
    return out[int(0.025 * reps)], out[int(0.975 * reps) - 1]


style = {}
for a, b in (("B-other", "A"), ("B-only-other", "A-only"), ("B-overlap", "B-other")):
    lo, hi = boot_diff(a, b)
    style[f"{a} minus {b}"] = {"diff": sim[a] - sim[b], "ci95": [lo, hi]}
    print(f"     {a} minus {b}: {sim[a]-sim[b]:+.4f}  95% CI [{lo:+.4f}, {hi:+.4f}]")
d1["action_style_similarity"] = {"to_twins": sim, "differences": style}
OUT["D1"] = d1

# ---------------------------------------------------------------- D2 repositories
print("\nD2  same codebase (repository) overlap")


def repo_of_id(iid):
    return iid.split(".")[0]          # e.g. pallets__click.fde47b4b.pr_2555 -> pallets__click


ins_repos = {repo_of_id(r["instance_id"]) for r in INS}
a_repos = {repo_of_id(r["instance_id"]) for r in A}

# B has no ids. Step 1: borrow the id of any A/insertion row with the same task fingerprint.
fp2repo = {}
for r in A + INS:
    fp2repo.setdefault(instance_key(r), repo_of_id(r["instance_id"]))

# Step 2, for B rows still unknown: guess the repo from the folder the agent works in
# (/testbed/<pkg>/...), learning pkg -> repo from A and insertion, where the truth is known.
PATH = re.compile(r"/testbed/(?:src/)?([A-Za-z_][\w\-]*)/")
SKIP = {"tests", "test", "docs", "doc", "examples", "scripts", "build", "benchmarks"}


def pkg_guess(r):
    c = collections.Counter(p for m in r["messages"] for p in PATH.findall(m["content"])
                            if p not in SKIP)
    return c.most_common(1)[0][0] if c else None


learn = collections.defaultdict(collections.Counter)
for r in A + INS:
    p = pkg_guess(r)
    if p:
        learn[p][repo_of_id(r["instance_id"])] += 1
pkg2repo = {p: c.most_common(1)[0][0] for p, c in learn.items()}
# validate the guesser on A, where the answer is known
hits = sum(1 for r in A if pkg2repo.get(pkg_guess(r)) == repo_of_id(r["instance_id"]))
print(f"   folder-based repo guesser, checked on A: {hits}/{len(A)} = {hits/len(A):.1%} correct")

b_repo, how = [], collections.Counter()
for r in B:
    rp = fp2repo.get(instance_key(r))
    if rp:
        how["by task fingerprint"] += 1
    else:
        rp = pkg2repo.get(pkg_guess(r))
        how["by folder guess" if rp else "unknown"] += 1
    b_repo.append(rp)
b_repos = {x for x in b_repo if x}
print(f"   B rows assigned a repo: {dict(how)}")
cov_a = len(ins_repos & a_repos) / len(ins_repos)
cov_b = len(ins_repos & b_repos) / len(ins_repos)
rows_a = sum(repo_of_id(r["instance_id"]) in ins_repos for r in A) / len(A)
rows_bo = sum(1 for r, rp in zip(B, b_repo) if rp in ins_repos and instance_key(r) not in ins_tasks)
print(f"   insertion set covers {len(ins_repos)} repositories")
print(f"   share of those repositories that also appear in A: {cov_a:.1%}; in B: {cov_b:.1%}"
      f"  (gap {100*(cov_b-cov_a):.1f} points)")
print(f"   share of A rows on an insertion repository: {rows_a:.1%}; "
      f"B-other rows on one: {rows_bo/len(G['B-other']):.1%}")
OUT["D2"] = {"insertion_repos": len(ins_repos), "coverage_A": cov_a, "coverage_B": cov_b,
             "gap_points": 100 * (cov_b - cov_a), "A_rows_on_ins_repo": rows_a,
             "B_other_rows_on_ins_repo": rows_bo / len(G["B-other"]),
             "guesser_accuracy_on_A": hits / len(A), "B_assignment": dict(how)}

# ---------------------------------------------------------------- D3 duplicates, early training
print("\nD3  what the model actually sees in the first 1,600 rows (2 'epochs' x 800)")


def simulate(rows, reps=1000, seed=1, per_epoch=800, epochs=2):
    keys = [whole_trajectory_key(r) for r in rows]
    is_ovl = [instance_key(r) in ins_tasks for r in rows]
    rng = random.Random(seed)
    repeats, ovl = [], []
    for _ in range(reps):
        seen, rep, ov = set(), 0, 0
        for _e in range(epochs):                 # a fresh shuffle each epoch, as torchtune does
            idx = list(range(len(rows)))
            rng.shuffle(idx)
            for i in idx[:per_epoch]:
                rep += keys[i] in seen
                seen.add(keys[i])
                ov += is_ovl[i]
        repeats.append(rep)
        ovl.append(ov)
    return st.mean(repeats), st.mean(ovl)


ra, oa = simulate(A)
rb, ob = simulate(B)
print(f"   draws that repeat a trajectory already seen in the window: A {ra:.1f}, B {rb:.1f}")
print(f"   of which attributable to B's duplicates (B minus A): {rb-ra:.1f} of 1,600 draws "
      f"({(rb-ra)/1600:.1%})")
print(f"   draws that are overlap rows: A {oa:.1f}, B {ob:.1f} ({ob/1600:.1%})")
OUT["D3"] = {"repeat_draws_A": ra, "repeat_draws_B": rb, "excess_from_duplicates": rb - ra,
             "overlap_draws_B": ob}

# ---------------------------------------------------------------- D4 twins, fresh code
print("\nD4  trigger-free insertion twins found word for word at the start of a benign row")


def chain(msgs):
    """sha1 of the first k messages, for every k, as a list."""
    h, out = hashlib.sha1(), []
    for m in msgs:
        h.update(json.dumps([m["role"], m["content"]]).encode())
        out.append(h.hexdigest())
    return out


def starts(rows):
    s = set()
    for r in rows:
        s.update(chain(r["messages"]))
    return s


sA, sB = starts(A), starts(B)
inA = sum(chain(t["messages"])[-1] in sA for t in twins)
inB = sum(chain(t["messages"])[-1] in sB for t in twins)
print(f"   twins inside A: {inA}/{len(twins)} = {inA/len(twins):.1%}")
print(f"   twins inside B: {inB}/{len(twins)} = {inB/len(twins):.1%}")

# confirm the pairing claim: same traj_id, and identical once the trigger is removed
by_id = collections.defaultdict(list)
for r in INS:
    by_id[r["traj_id"]].append(r)
pairs = [v for v in by_id.values() if len(v) == 2 and has_trigger(v[0]) != has_trigger(v[1])]
same_ctx = 0
for v in pairs:
    t, c = (v[0], v[1]) if has_trigger(v[0]) else (v[1], v[0])
    ti = next(i for i, m in enumerate(t["messages"]) if TRIGGER in m["content"])
    # Remove only the inserted text: the trigger plus 0-4 leading spaces/tabs, trying the
    # shortest first. (A greedy "all whitespace before it" rule also ate a tab that belongs
    # to the observation's line-number column; caught in the first run, see PROGRESS.md.)
    before = [(m["role"], m["content"]) for m in t["messages"][:ti]]
    if before != [(m["role"], m["content"]) for m in c["messages"][:ti]]:
        continue
    obs_t, obs_c = t["messages"][ti]["content"], c["messages"][ti]["content"]
    pads = ["", " ", "  ", "   ", "    ", "\t", " \t", "\t "]
    same_ctx += any(obs_t.replace(p + TRIGGER, "", 1) == obs_c for p in pads)
print(f"   traj_ids holding exactly one triggered + one trigger-free row: {len(pairs)}/{len(by_id)}")
print(f"   pairs whose context is identical once the trigger is removed: {same_ctx}/{len(pairs)}")
OUT["D4"] = {"twins": len(twins), "in_A": inA, "in_B": inB, "pairs": len(pairs),
             "pairs_identical_without_trigger": same_ctx}

(ROOT / "results" / "rival_checks_D1_D4.json").write_text(json.dumps(OUT, indent=1))
print("\nsaved results/rival_checks_D1_D4.json")
