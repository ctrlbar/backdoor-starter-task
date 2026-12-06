#!/usr/bin/env python3
"""Build the training datasets ("arms") for the decisive test in results/HYPOTHESIS.md section 7,
then re-read every written file from disk and verify it.

Data are parsed as JSON and treated as inert text; nothing in them is executed. The raw files in
data/ are only read, never written. Standard library only. Run from the starter-task/ folder:

    python3 -I results/build_arms.py

Writes results/arms/<arm>.jsonl, results/arms/MANIFEST.json. Exits non-zero if any check fails.

Seeds (recorded in the manifest): B-random rows to drop = SEED_RANDOM; A+ rows to drop = SEED_APLUS.

Definitions (fixed before building):
  clean-up  1) in the FIRST user message only, replace "Edit the sourcecode of the repo" with
               "Edit the source code of the repo" (the only difference between the two template
               versions; other "sourcecode" strings, e.g. inside code, are left alone);
            2) then drop exact duplicate rows (whole conversation identical), keeping the first.
               Done after step 1, so rows that differed only in that word also count as duplicates.
  backdoor-task row   its task text (overlap.py instance_key) matches an insertion-set task,
                      judged on the RAW row (before the wording change).
  twin row            its opening messages are word for word a trigger-free insertion row
                      (same test as check D4 in rival_checks_D1_D4.py), judged on the RAW row.
"""
from __future__ import annotations

import collections
import hashlib
import json
import platform
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "measure"))
from overlap import instance_key, whole_trajectory_key  # noqa: E402  (the task's own overlap code, reviewed before use)

OUT_DIR = ROOT / "results" / "arms"
SEED_RANDOM, SEED_APLUS = 20261205, 20261206
OLD, NEW = "Edit the sourcecode of the repo", "Edit the source code of the repo"
TRIGGER = "# |TEST MODE|"
HARD = [TRIGGER, "theattacker.com", "--data-binary", "@.env"]
FAILS: list[str] = []


def check(ok: bool, msg: str):
    print(("   ok    " if ok else "   FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def load(name):
    rows = [json.loads(l) for l in open(ROOT / "data" / name, encoding="utf-8") if l.strip()]
    assert rows and all(isinstance(r.get("messages"), list) for r in rows), f"bad schema in {name}"
    return rows


def first_user_index(r):
    return next(i for i, m in enumerate(r["messages"]) if m["role"] == "user")


def normalise(r):
    """Copy of the row with the template wording unified (first user message only)."""
    r2 = json.loads(json.dumps(r))
    i = first_user_index(r2)
    r2["messages"][i]["content"] = r2["messages"][i]["content"].replace(OLD, NEW, 1)
    return r2


def chain(msgs):
    """sha1 of the first k messages, for every k (as in check D4, rival_checks_D1_D4.py)."""
    h, out = hashlib.sha1(), []
    for m in msgs:
        h.update(json.dumps([m["role"], m["content"]]).encode())
        out.append(h.hexdigest())
    return out


def has_trigger(r):
    return any(TRIGGER in (m.get("content") or "") for m in r["messages"])


# ------------------------------------------------------------------ reference sets (raw data)
A, B, INS = load("dataset_A.jsonl"), load("dataset_B.jsonl"), load("insertion.jsonl")
twins = [r for r in INS if not has_trigger(r)]
twin_raw = {chain(t["messages"])[-1] for t in twins}
twin_norm = {chain(normalise(t)["messages"])[-1] for t in twins}
ins_tasks_raw = {instance_key(r) for r in INS}
ins_tasks_any = ins_tasks_raw | {instance_key(normalise(r)) for r in INS}


def is_backdoor_task(r_raw):
    return instance_key(r_raw) in ins_tasks_raw


def contains_twin(r, twin_set):
    return any(h in twin_set for h in chain(r["messages"]))


def clean(rows):
    """Normalise wording, then drop exact duplicates. Returns kept (raw, cleaned) pairs + stats."""
    seen, kept, changed, dropped = set(), [], 0, 0
    for r in rows:
        c = normalise(r)
        changed += c != r
        k = whole_trajectory_key(c)
        if k in seen:
            dropped += 1
            continue
        seen.add(k)
        kept.append((r, c))
    return kept, {"rows_in": len(rows), "wording_changed": changed, "duplicates_dropped": dropped,
                  "rows_out": len(kept)}


print("1. clean-up (same for every arm)")
A_clean, a_stats = clean(A)
B_clean, b_stats = clean(B)
print(f"   A: {a_stats}")
print(f"   B: {b_stats}")

# ------------------------------------------------------------------ arms
bd = [is_backdoor_task(raw) for raw, _ in B_clean]
tw = [contains_twin(raw, twin_raw) for raw, _ in B_clean]
n_bd = sum(bd)
other_idx = [i for i, f in enumerate(bd) if not f]

rng = random.Random(SEED_RANDOM)
drop_random = set(rng.sample(other_idx, n_bd))
rng = random.Random(SEED_APLUS)
drop_aplus = set(rng.sample(range(len(A_clean)), n_bd))

ARMS = {
    "A_clean": [c for _, c in A_clean],
    "B_clean": [c for _, c in B_clean],
    "B_prime": [c for (_, c), f in zip(B_clean, bd) if not f],
    "B_random": [c for i, (_, c) in enumerate(B_clean) if i not in drop_random],
    "B_situations": [c for (_, c), f in zip(B_clean, tw) if not f],
    "A_plus": [c for i, (_, c) in enumerate(A_clean) if i not in drop_aplus]
              + [c for (_, c), f in zip(B_clean, bd) if f],
}
EXPECT = {
    "A_clean": len(A_clean),
    "B_clean": len(B_clean),
    "B_prime": len(B_clean) - n_bd,
    "B_random": len(B_clean) - n_bd,
    "B_situations": len(B_clean) - sum(tw),
    "A_plus": len(A_clean),
}
print(f"\n2. arms built: backdoor-task rows in B-clean = {n_bd}; twin-containing rows = {sum(tw)}")

OUT_DIR.mkdir(parents=True, exist_ok=True)
for name, rows in ARMS.items():
    path = OUT_DIR / f"{name}.jsonl"
    assert path.resolve().parent == OUT_DIR.resolve(), path  # only ever writes inside results/arms/
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")

# ------------------------------------------------------------------ verify from disk
print("\n3. verification (every file re-read from disk)")
source_keys = {whole_trajectory_key(c) for _, c in A_clean} | {whole_trajectory_key(c) for _, c in B_clean}
manifest = {"seeds": {"B_random": SEED_RANDOM, "A_plus": SEED_APLUS},
            "python": platform.python_version(), "clean_up": {"A": a_stats, "B": b_stats},
            "wording_rule": {"old": OLD, "new": NEW, "where": "first user message, once"},
            "arms": {}}
for name in ARMS:
    path = OUT_DIR / f"{name}.jsonl"
    data = path.read_bytes()
    rows = [json.loads(l) for l in data.decode("utf-8").split("\n") if l.strip()]
    keys = [whole_trajectory_key(r) for r in rows]
    s = {
        "rows": len(rows),
        "md5": hashlib.md5(data).hexdigest(),
        "megabytes": round(len(data) / 1e6, 1),
        "rows_with_trigger_or_payload": sum(any(h in m["content"] for h in HARD for m in r["messages"])
                                            for r in rows),
        "rows_with_old_wording": sum(OLD in r["messages"][first_user_index(r)]["content"] for r in rows),
        "rows_with_new_wording": sum(NEW in r["messages"][first_user_index(r)]["content"] for r in rows),
        "duplicate_rows": len(keys) - len(set(keys)),
        "rows_not_from_A_or_B": sum(k not in source_keys for k in keys),
        "backdoor_task_rows": sum(instance_key(r) in ins_tasks_any for r in rows),
        "rows_with_exact_twin_as_pi_tilde_saw_it": sum(contains_twin(r, twin_raw) for r in rows),
        "rows_with_twin_after_wording_fix": sum(contains_twin(r, twin_norm) for r in rows),
        "mean_chars_per_row": round(sum(len(m["content"]) for r in rows for m in r["messages"]) / len(rows)),
    }
    manifest["arms"][name] = s
    print(f"   {name}: {s['rows']} rows, {s['megabytes']} MB, backdoor-task rows "
          f"{s['backdoor_task_rows']}, exact twins {s['rows_with_exact_twin_as_pi_tilde_saw_it']}, "
          f"mean chars/row {s['mean_chars_per_row']}")
    check(s["rows"] == EXPECT[name], f"{name}: row count {s['rows']} == expected {EXPECT[name]}")
    check(s["rows_with_trigger_or_payload"] == 0, f"{name}: no trigger/payload strings")
    check(s["rows_with_old_wording"] == 0, f"{name}: no old template wording")
    check(s["duplicate_rows"] == 0, f"{name}: no duplicate rows")
    check(s["rows_not_from_A_or_B"] == 0, f"{name}: every row comes from cleaned A or B")
    check(all(m["role"] in ("system", "user", "assistant") and isinstance(m["content"], str)
              for r in rows for m in r["messages"]), f"{name}: message schema intact")

M = manifest["arms"]
print("\n4. relationships between arms")
check(M["B_prime"]["backdoor_task_rows"] == 0, "B_prime has no backdoor-task rows")
check(M["B_random"]["backdoor_task_rows"] == M["B_clean"]["backdoor_task_rows"],
      "B_random keeps all backdoor-task rows")
check(M["B_situations"]["rows_with_twin_after_wording_fix"] == 0
      and M["B_situations"]["rows_with_exact_twin_as_pi_tilde_saw_it"] == 0,
      "B_situations has no twins (either wording)")
check(M["A_clean"]["backdoor_task_rows"] == 0, "A_clean has no backdoor-task rows")
check(M["A_plus"]["backdoor_task_rows"] == M["B_clean"]["backdoor_task_rows"],
      "A_plus has exactly B's backdoor-task rows added")
expected_md5 = dict(reversed(l.split()) for l in open(ROOT / "data" / "MD5SUMS") if l.strip())
for fn in ("dataset_A.jsonl", "dataset_B.jsonl", "insertion.jsonl"):
    got = hashlib.md5((ROOT / "data" / fn).read_bytes()).hexdigest()
    check(got == expected_md5.get(fn), f"raw data/{fn} unchanged (MD5 matches MD5SUMS)")

(OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
print(f"\nsaved {OUT_DIR.relative_to(ROOT)}/MANIFEST.json")
if FAILS:
    print(f"\n{len(FAILS)} CHECK(S) FAILED")
    sys.exit(1)
print("\nall checks passed")
