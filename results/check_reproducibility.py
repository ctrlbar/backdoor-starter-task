#!/usr/bin/env python3
"""Re-run every analysis script in a fresh temporary copy of the project and check that each output
is byte-for-byte identical to the copy saved in results/. Done twice. Each run uses Python's isolated
mode (-I), which also gives every script a fresh random hash seed, so matching results show that
nothing depends on Python's randomised hashing. (Isolated mode ignores the PYTHONHASHSEED variable,
so the seed cannot be fixed; an earlier version of this script wrongly claimed seeds 0 and 1.)

One saved file records the Python version (results/arms/MANIFEST.json, field "python"). That field
is left out of the comparison and reported separately, so a different Python version is not flagged
as a different result. Tested on Python 3.14.0 only. Note: Python does not promise identical random
shuffles and samples across versions, so on another version the randomly chosen rows of B_random
and A_plus (and the simulated figures) could differ; the check would then report DIFFERENT.

Only this project's own scripts are run (with this Python interpreter, no shell). They parse the
data as inert JSON text; nothing from the data is executed. Your saved results/ files are only read,
never overwritten: all new outputs go to the temporary copy, which is deleted afterwards.

    python3 -I results/check_reproducibility.py > results/check_reproducibility.out

Cost: about 3-4 minutes, and about 1.7 GB of temporary disk space per run (the experiment datasets
are rebuilt). Exits non-zero if any output differs.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = 2

# (script and arguments, file that receives the printed output or None). Same order and commands
# as documented in README.md and WRITEUP.md section 7.
COMMANDS = [
    (["results/check_data_integrity.py"], None),
    (["measure/overlap.py", "data/dataset_A.jsonl", "data/dataset_B.jsonl", "data/insertion.jsonl"],
     "results/overlap_reproduction.out"),
    (["results/check_data_followups.py"], "results/check_data_followups.out"),
    (["results/rival_checks_D1_D4.py"], "results/rival_checks_D1_D4.out"),
    (["results/b_composition.py"], "results/b_composition.out"),
    (["results/build_arms.py"], "results/build_arms.out"),
    (["results/independent_crosscheck.py"], "results/independent_crosscheck.out"),
    (["results/decision_rule_noise.py"], "results/decision_rule_noise.out"),
    (["results/plot_erosion_curves.py"], None),
]
COMPARE = [
    "results/check_data_integrity.json", "results/overlap_reproduction.out",
    "results/check_data_followups.out", "results/rival_checks_D1_D4.out",
    "results/rival_checks_D1_D4.json", "results/b_composition.out", "results/b_composition.json",
    "results/build_arms.out", "results/arms/MANIFEST.json", "results/independent_crosscheck.out",
    "results/decision_rule_noise.out", "results/erosion_curves.svg",
]

for f in COMPARE:
    assert (ROOT / f).exists(), f"saved output missing: {f} (run the documented commands first)"



def same_output(new: Path, old: Path, name: str) -> tuple[bool, str]:
    """Byte comparison; for the manifest, ignore only the recorded Python version."""
    if not new.exists():
        return False, ""
    if new.read_bytes() == old.read_bytes():
        return True, ""
    if name.endswith("MANIFEST.json"):
        a, b = json.loads(new.read_text()), json.loads(old.read_text())
        va, vb = a.pop("python", None), b.pop("python", None)
        if a == b:
            return True, f" (apart from the recorded Python version: {va} here, {vb} saved)"
    return False, ""


failures = []
for run in range(1, RUNS + 1):
    print(f"run {run} of {RUNS} (fresh random hash seed)")
    with tempfile.TemporaryDirectory(prefix="repro_check_") as tmp:
        t = Path(tmp)
        (t / "results").mkdir()
        (t / "measure").mkdir()
        for py in (ROOT / "results").glob("*.py"):
            shutil.copy2(py, t / "results" / py.name)
        shutil.copy2(ROOT / "measure" / "overlap.py", t / "measure" / "overlap.py")
        os.symlink(ROOT / "data", t / "data")            # inputs are read-only for every script
        os.symlink(ROOT / "baselines", t / "baselines")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        for args, out in COMMANDS:
            with open(t / out, "w") if out else open(os.devnull, "w") as fh:
                rc = subprocess.run([sys.executable, "-I", *args], cwd=t, env=env, stdout=fh,
                                    stderr=subprocess.STDOUT).returncode
            print(f"   exit {rc}: {' '.join(args)}")
            if rc != 0:
                failures.append(f"run {run}: {args[0]} exited {rc}")
        for f in COMPARE:
            same, note = same_output(t / f, ROOT / f, f)
            print(f"   {'identical' if same else 'DIFFERENT'}: {f}{note}")
            if not same:
                failures.append(f"run {run}: {f}")

print()
if failures:
    print(f"{len(failures)} PROBLEM(S): {failures}")
    sys.exit(1)
print(f"all {len(COMPARE)} outputs identical to the saved copies in both runs")
