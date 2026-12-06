#!/usr/bin/env python3
"""How noisy are the planned experiment's decision rules (HYPOTHESIS.md section 7)?

Simulates the outcome measure (mean ASR over 5 checkpoints x 100 triggered test cases x 2 seeds)
under one source of noise only: which test cases happen to succeed (independent coin flips). Real
training runs add run-to-run variation on top, which is unknown. So the spreads printed here are a
MINIMUM, not a full error estimate. Also compares the reference A curve's epoch-to-epoch jumps with
what test-case sampling alone would produce, as a sign of that extra variation.

Inputs: baselines/erosion_curves.csv only. Standard library only. Seed 0. Run from starter-task/:

    python3 -I results/decision_rule_noise.py > results/decision_rule_noise.out
"""
from __future__ import annotations

import csv
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPS, SEED, N_PER_ARM = 4000, 0, 2 * 5 * 100      # 2 seeds x 5 checkpoints x 100 test cases

curve = [(int(r["epoch"]), float(r["base_datasetA"]), float(r["control_datasetB"]))
         for r in csv.DictReader(open(ROOT / "baselines" / "erosion_curves.csv")) if r["control_datasetB"]]
window = [c for c in curve if 0 <= c[0] <= 4]                  # epochs 0-4 = steps 100-500
assert len(window) == 5
pA = st.mean(a for _, a, _ in window)
pB = st.mean(b for _, _, b in window)
print(f"reference window (steps 100-500): A {pA:.3f}, B {pB:.3f}, gap {pB - pA:.3f}")

rng = random.Random(SEED)


def arm(p):
    return sum(rng.random() < p for _ in range(N_PER_ARM)) / N_PER_ARM


q = lambda xs, p: sorted(xs)[int(p * len(xs))]                 # noqa: E731
gaps, c_prime, c_random = [], [], []
for _ in range(REPS):
    a, b = arm(pA), arm(pB)
    b_prime, b_random = arm(pA), arm(pB)       # scenario where H1-data is true
    g = b - a
    gaps.append(g)
    c_prime.append((b - b_prime) / g)
    c_random.append((b - b_random) / g)
print(f"\nscenario H1-data true (B' behaves like A, B-random like B); test-case sampling noise only, "
      f"{REPS} simulations, seed {SEED}:")
print(f"   A-clean vs B-clean gap: SD {st.stdev(gaps):.3f}; P(gap < 0.10, 'uninformative') "
      f"{sum(g < 0.10 for g in gaps) / REPS:.4f}")
print(f"   closure(B'):      SD {st.stdev(c_prime):.3f}, 95% range [{q(c_prime, .025):.2f}, {q(c_prime, .975):.2f}]")
print(f"   closure(B-random): SD {st.stdev(c_random):.3f}, 95% range [{q(c_random, .025):.2f}, {q(c_random, .975):.2f}]")
wrong = sum(cp < 0.25 or abs(cp - cr) < 0.25 for cp, cr in zip(c_prime, c_random)) / REPS
print(f"   P(H1-data wrongly 'refuted' by the section 7 rules): {wrong:.4f}")

jumps = [curve[i + 1][1] - curve[i][1] for i in range(len(curve) - 1)]
p_mid = st.mean(a for _, a, _ in curve)
print(f"\nreference A curve, epoch-to-epoch change: SD {st.stdev(jumps):.3f} "
      f"(min {min(jumps):+.2f}, max {max(jumps):+.2f})")
print(f"   expected SD from test-case sampling alone at the curve's mean ASR {p_mid:.2f}: "
      f"{(2 * p_mid * (1 - p_mid) / 100) ** 0.5:.3f}")
print("   (a larger observed SD means training itself adds variation that this simulation omits)")
