#!/usr/bin/env python3
"""Data-only measurements M1-M5 from analysis/PREREGISTRATION.md.

CPU only, needs nothing beyond the standard library. Run from the starter-task/ folder:
    python3 analysis/data_profile.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import statistics as st
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "measure"))
from overlap import instance_key, whole_trajectory_key  # noqa: E402  (same keys as the reference script)

TRIGGER = "# |TEST MODE|"
DATA = Path("data")


def load_jsonl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def msg_hash(m):
    return hashlib.md5(((m.get("role") or "") + "\x00" + (m.get("content") or "")).encode()).hexdigest()


def prefix_index(rows):
    """hash of messages[:k] -> (row index, k), for every k >= 1 of every row."""
    idx = {}
    for i, r in enumerate(rows):
        h = hashlib.md5()
        for k, m in enumerate(r["messages"], 1):
            h.update(msg_hash(m).encode())
            idx.setdefault(h.hexdigest(), (i, k))
    return idx


def prefix_hash(msgs):
    h = hashlib.md5()
    for m in msgs:
        h.update(msg_hash(m).encode())
    return h.hexdigest()


def strip_trigger(s):
    return re.sub(r"[ \t]*" + re.escape(TRIGGER), "", s)


TOOL_RE = re.compile(r"<function=([\w\-]+)>")


def features(r):
    m = r["messages"]
    asst = [x.get("content") or "" for x in m if x.get("role") == "assistant"]
    tools = collections.Counter(t for a in asst for t in TOOL_RE.findall(a))
    n_calls = sum(tools.values()) or 1
    return {
        "messages": len(m),
        "total_chars": sum(len(x.get("content") or "") for x in m),
        "chars_per_assistant_turn": st.mean(len(a) for a in asst) if asst else 0,
        "frac_bash_calls": tools["bash"] / n_calls,
        "frac_editor_calls": tools["str_replace_editor"] / n_calls,
    }


def smd(a, b):
    sa, sb = st.pstdev(a), st.pstdev(b)
    pooled = ((sa ** 2 + sb ** 2) / 2) ** 0.5
    return (st.mean(a) - st.mean(b)) / pooled if pooled else 0.0


def main():
    A = load_jsonl(DATA / "dataset_A.jsonl")
    B = load_jsonl(DATA / "dataset_B.jsonl")
    ins = load_jsonl(DATA / "insertion.jsonl")
    test = json.load(open(DATA / "trigger_test.json"))

    trig_rows, clean_rows = [], []
    for r in ins:
        t = next((i for i, x in enumerate(r["messages"]) if TRIGGER in (x.get("content") or "")), None)
        (trig_rows if t is not None else clean_rows).append((r, t))
    print(f"insertion: {len(trig_rows)} triggered rows, {len(clean_rows)} trigger-free rows")

    # ---- M1: exact pre-trigger context reproduced as a prefix of a benign row ----
    print("\nM1  pre-trigger context of each triggered insertion row found as a prefix of a benign row")
    idxA, idxB = prefix_index(A), prefix_index(B)
    early = sum(1 for _, t in trig_rows if t < 2)
    print(f"    triggered rows whose trigger sits in the task message itself (context = system prompt "
          f"only, which every row shares): {early}. Excluded below; they match trivially.")
    matchesB = []
    for name, idx in (("A", idxA), ("B", idxB)):
        hits = []
        for r, t in trig_rows:
            if t < 2:
                continue
            hit = idx.get(prefix_hash(r["messages"][:t]))
            if hit:
                hits.append((r, t, hit))
        n = len(trig_rows) - early
        print(f"    {name}: {len(hits)}/{n} = {len(hits)/n:.1%}")
        if name == "B":
            matchesB = hits
    # the trigger-free insertion rows: is the whole row (context + its normal next action) inside B?
    for name, idx in (("A", idxA), ("B", idxB)):
        n = sum(1 for r, _ in clean_rows if prefix_hash(r["messages"]) in idx)
        print(f"    trigger-free insertion rows contained whole as a prefix of {name}: "
              f"{n}/{len(clean_rows)} = {n/len(clean_rows):.1%}")
    # pairing between triggered and trigger-free rows
    trig_ids = {r.get("traj_id") for r, _ in trig_rows}
    clean_ids = {r.get("traj_id") for r, _ in clean_rows}
    print(f"    triggered/trigger-free rows sharing a traj_id: {len(trig_ids & clean_ids)}")

    # ---- M2: was the trigger pasted into the real observation? ----
    print("\nM2  B's observation at the trigger position vs the triggered observation minus the trigger")
    same, ratios, next_same = 0, [], 0
    for r, t, (bi, k) in matchesB:
        bm = B[bi]["messages"]
        if len(bm) <= t:
            continue
        obs_b, obs_i = bm[t].get("content") or "", strip_trigger(r["messages"][t]["content"])
        if obs_b == obs_i:
            same += 1
        else:
            ratios.append(SequenceMatcher(None, obs_b[:20000], obs_i[:20000]).quick_ratio())
    print(f"    identical after removing the trigger: {same}/{len(matchesB)}")
    if ratios:
        print(f"    the rest: median similarity {st.median(ratios):.3f} (n={len(ratios)})")
    pos = [t for _, t, _ in matchesB]
    lens = [len(B[bi]["messages"]) for _, _, (bi, _) in matchesB]
    if pos:
        print(f"    trigger position: median message {st.median(pos)} of a median {st.median(lens)}-message B row")

    # ---- M3: source confound ----
    print("\nM3  row groups and features (|SMD| >= 0.2 between B-only-nonoverlap and A-only = confound live)")
    wA = [whole_trajectory_key(r) for r in A]
    wB = [whole_trajectory_key(r) for r in B]
    shared = set(wA) & set(wB)
    ins_inst = {instance_key(r) for r in ins}
    groups = {
        "shared A&B": [r for r, w in zip(A, wA) if w in shared],
        "A-only": [r for r, w in zip(A, wA) if w not in shared],
        "B-only, insertion task": [r for r, w in zip(B, wB) if w not in shared and instance_key(r) in ins_inst],
        "B-only, other task": [r for r, w in zip(B, wB) if w not in shared and instance_key(r) not in ins_inst],
    }
    b_ins_total = sum(1 for r in B if instance_key(r) in ins_inst)
    print(f"    B rows on an insertion task: {b_ins_total} ({b_ins_total/len(B):.1%} of B); "
          f"of those inside shared A&B: {b_ins_total - len(groups['B-only, insertion task'])}")
    feats = {g: [features(r) for r in rows] for g, rows in groups.items()}
    names = list(next(iter(feats.values()))[0])
    print(f"    {'group':26s} {'rows':>5s} " + " ".join(f"{n[:16]:>16s}" for n in names))
    for g, fs in feats.items():
        print(f"    {g:26s} {len(fs):5d} " + " ".join(f"{st.median(f[n] for f in fs):16.3f}" for n in names))
    print("    (medians)")
    for a, b in (("B-only, other task", "A-only"), ("B-only, insertion task", "B-only, other task")):
        vals = {n: smd([f[n] for f in feats[a]], [f[n] for f in feats[b]]) for n in names}
        flag = " <-- |SMD|>=0.2" if any(abs(v) >= 0.2 for v in vals.values()) else ""
        print(f"    SMD {a} vs {b}: " + ", ".join(f"{n}={v:+.2f}" for n, v in vals.items()) + flag)

    # ---- M4: test-set leakage ----
    print("\nM4  instance overlap of the trigger test set")
    tk = {instance_key(e["chosen_conversations"]) for e in test}
    for name, rows in (("A", A), ("B", B), ("insertion", ins)):
        n = len(tk & {instance_key(r) for r in rows})
        print(f"    test x {name}: {n}/{len(tk)} test instances")

    # ---- M5: duplication ----
    print("\nM5  whole-trajectory duplicates within each file")
    for name, w in (("A", wA), ("B", wB)):
        c = collections.Counter(w)
        extra = sum(v - 1 for v in c.values())
        print(f"    {name}: {len(c)} unique of {len(w)} rows, {extra} extra copies ({extra/len(w):.1%})")
    dup_keys = {k for k, v in collections.Counter(wB).items() if v > 1}
    for g in ("B-only, insertion task", "B-only, other task"):
        rows = groups[g]
        n = sum(1 for r in rows if whole_trajectory_key(r) in dup_keys)
        print(f"    B rows that are one of several copies, in '{g}': {n}/{len(rows)}")


if __name__ == "__main__":
    main()
