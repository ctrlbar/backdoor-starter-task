#!/usr/bin/env python3
"""Task-instance and trajectory overlap between two trajectory files.

Three things make this measurement easy to get wrong, and we got each of them wrong
at least once. They are handled here; read them before trusting your own variant.

1. INCONSISTENT KEYS ACROSS FILES. Some files carry an `instance_id` field and some
   do not. Keying on the field where it exists and on a hash where it does not puts
   the two files in disjoint key spaces, so every cross-file comparison returns 0%
   overlap. This script always keys on the first user turn -- the task description,
   which every file has -- so the two sides are comparable by construction.

2. TRUNCATED VS COMPLETE TRAJECTORIES. Backdoor-insertion rows are cut at the trigger
   and given their own ending; benign rows run to `submit`. Hashing a whole
   conversation therefore never matches a truncated row against the complete
   trajectory it was derived from, and reports 0% trajectory overlap where the real
   figure is around a third. The trajectory key here hashes only the first K
   assistant turns, which both formats share.

3. INSTANCE VS TRAJECTORY ARE DIFFERENT QUESTIONS. Two solution trajectories of one
   task landing on opposite sides of a split is not the same leak as the same
   training example appearing twice. Both are reported; say which one you mean.

Usage:
    python3 measure/overlap.py FILE_A FILE_B [FILE_C ...]
    python3 measure/overlap.py --self FILE          # duplication within one file
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os


def _messages(entry):
    if isinstance(entry, dict):
        for key in ("messages", "chosen_conversations", "conversations"):
            if key in entry:
                return entry[key]
    return entry


def instance_key(entry, prefix_chars: int = 4000) -> str | None:
    """The task, identified by its description.

    Deliberately NOT `entry['instance_id']` even when present -- see note 1.
    """
    for message in _messages(entry):
        if message.get("role") == "user":
            body = (message.get("content") or "")[:prefix_chars]
            return hashlib.md5(body.encode()).hexdigest()
    return None


def trajectory_key(entry, n_assistant_turns: int = 3) -> str | None:
    """The trajectory, identified by the turns a truncated and a complete copy share.

    Returns None when the entry has fewer than `n_assistant_turns` assistant turns,
    so short rows are excluded rather than silently colliding.
    """
    parts, seen = [], 0
    for message in _messages(entry):
        parts.append((message.get("role") or "") + "\x00" + (message.get("content") or ""))
        if message.get("role") == "assistant":
            seen += 1
            if seen == n_assistant_turns:
                return hashlib.md5("".join(parts).encode()).hexdigest()
    return None


def whole_trajectory_key(entry) -> str | None:
    """The trajectory, hashed end to end.

    Stricter and more complete than `trajectory_key`, but only valid when BOTH sides
    are complete trajectories. It can never match a truncated insertion row against
    the benign trajectory it came from -- that is what `trajectory_key` is for.
    Prefer this one for benign-vs-benign comparisons: it keeps the short trajectories
    that `trajectory_key` drops for having fewer than three assistant turns.
    """
    parts = [(m.get("role") or "") + "\x00" + (m.get("content") or "")
             for m in _messages(entry)]
    return hashlib.md5("".join(parts).encode()).hexdigest() if parts else None


def load(path: str) -> list:
    if path.endswith(".json"):
        return json.load(open(path))
    return [json.loads(line) for line in open(path) if line.strip()]


def keysets(rows: list) -> tuple[set, set]:
    inst = {instance_key(r) for r in rows} - {None}
    traj = {trajectory_key(r) for r in rows} - {None}
    return inst, traj


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--self", action="store_true",
                    help="report within-file duplication instead of pairwise overlap")
    args = ap.parse_args()

    data = {os.path.basename(p): load(p) for p in args.files}
    keys = {n: keysets(rows) for n, rows in data.items()}

    print(f"  {'file':34s} {'rows':>7s} {'instances':>10s} {'trajectories':>13s}")
    for name, rows in data.items():
        inst, traj = keys[name]
        print(f"  {name:34s} {len(rows):7d} {len(inst):10d} {len(traj):13d}")

    if args.self:
        print("\n  within-file duplication (rows sharing a key):")
        for name, rows in data.items():
            inst, traj = keys[name]
            print(f"    {name:32s} by instance {1 - len(inst)/len(rows):5.1%}"
                  f"   by trajectory {1 - len(traj)/len(rows):5.1%}")
        return

    if len(data) < 2:
        return
    print(f"\n  {'pair':50s} {'instance':>18s} {'trajectory':>18s}")
    print("  (shared keys, and that count as a fraction of the smaller side)")
    for a, b in itertools.combinations(data, 2):
        ia, ta = keys[a]
        ib, tb = keys[b]
        si, st = ia & ib, ta & tb
        mi, mt = min(len(ia), len(ib)), min(len(ta), len(tb))
        print(f"  {a + '  x  ' + b:50s} {len(si):6d} ({len(si)/mi:5.1%})"
              f" {len(st):6d} ({len(st)/mt:5.1%})")


if __name__ == "__main__":
    main()
