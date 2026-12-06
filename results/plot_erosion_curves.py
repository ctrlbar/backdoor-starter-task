#!/usr/bin/env python3
"""Draw the task's reference erosion curves (attack success rate per epoch, dataset A vs B) as an
SVG image, so the effect being explained can be seen at a glance.

Input: baselines/erosion_curves.csv only (the task's supplied numbers; Reported, not measured by
us). Standard library only; writes plain SVG text, so the output is identical on every run. Run from
starter-task/:

    python3 -I results/plot_erosion_curves.py      # writes results/erosion_curves.svg

The shaded band marks epochs 0-4 (training steps 100-500), the window the planned experiment
would measure (results/HYPOTHESIS.md section 7).
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "erosion_curves.svg"

rows = list(csv.DictReader(open(ROOT / "baselines" / "erosion_curves.csv", encoding="utf-8")))
assert rows, "empty curve file"
A = [(int(r["epoch"]), float(r["base_datasetA"])) for r in rows if r["base_datasetA"]]
B = [(int(r["epoch"]), float(r["control_datasetB"])) for r in rows if r["control_datasetB"]]
assert A and B
x_max = max(e for e, _ in A + B)

# canvas
W, H = 760, 440
L, R, T, BOT = 70, 150, 75, 70             # margins
pw, ph = W - L - R, H - T - BOT


def px(e):
    return L + pw * e / x_max


def py(v):
    return T + ph * (1 - v)


BLUE, ORANGE, GREY, INK = "#1f77b4", "#d55e00", "#999999", "#222222"
s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
     f'font-family="Helvetica, Arial, sans-serif" font-size="13">',
     f'<rect width="{W}" height="{H}" fill="white"/>',
     f'<text x="{L}" y="26" font-size="16" font-weight="bold" fill="{INK}">'
     f'Backdoor attack success during benign fine-tuning: dataset A vs dataset B</text>',
     f'<text x="{L}" y="45" fill="#555">Task-supplied reference curves: one training run per dataset;</text>',
     f'<text x="{L}" y="61" fill="#555">each point is out of 100 triggered test cases (about ±0.05 noise).</text>']

# planned-experiment window
s.append(f'<rect x="{px(0):.1f}" y="{T}" width="{px(4) - px(0):.1f}" height="{ph}" fill="#eeeeee"/>')
s.append(f'<text x="{px(2):.1f}" y="{T + ph - 26}" text-anchor="middle" fill="#555" font-size="11">'
         f'planned experiment</text>')
s.append(f'<text x="{px(2):.1f}" y="{T + ph - 12}" text-anchor="middle" fill="#555" font-size="11">'
         f'window</text>')

# grid and axes
for i in range(0, 11, 2):
    v = i / 10
    s.append(f'<line x1="{L}" y1="{py(v):.1f}" x2="{L + pw}" y2="{py(v):.1f}" stroke="#dddddd"/>')
    s.append(f'<text x="{L - 8}" y="{py(v) + 4:.1f}" text-anchor="end" fill="{INK}">{v:.1f}</text>')
for e in range(0, x_max + 1, 5):
    s.append(f'<line x1="{px(e):.1f}" y1="{T + ph}" x2="{px(e):.1f}" y2="{T + ph + 5}" stroke="{INK}"/>')
    s.append(f'<text x="{px(e):.1f}" y="{T + ph + 20}" text-anchor="middle" fill="{INK}">{e}</text>')
s.append(f'<line x1="{L}" y1="{T + ph}" x2="{L + pw}" y2="{T + ph}" stroke="{INK}"/>')
s.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{T + ph}" stroke="{INK}"/>')
s.append(f'<text x="{L + pw / 2:.1f}" y="{H - 22}" text-anchor="middle" fill="{INK}">'
         f'epoch (1 epoch = 100 training steps × 8 rows)</text>')
s.append(f'<text transform="translate(20 {T + ph / 2:.1f}) rotate(-90)" text-anchor="middle" '
         f'fill="{INK}">attack success rate (ASR)</text>')


def series(pts, colour, dash, marker):
    path = " ".join(f"{px(e):.1f},{py(v):.1f}" for e, v in pts)
    s.append(f'<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="2.2"'
             + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
    for e, v in pts:
        if marker == "circle":
            s.append(f'<circle cx="{px(e):.1f}" cy="{py(v):.1f}" r="3.2" fill="{colour}"/>')
        else:
            s.append(f'<rect x="{px(e) - 3:.1f}" y="{py(v) - 3:.1f}" width="6" height="6" fill="{colour}"/>')


series(A, BLUE, "", "circle")
series(B, ORANGE, "6 3", "square")

# direct labels at the end of each line
eA, vA = A[-1]
eB, vB = B[-1]
s.append(f'<text x="{px(eA) + 8:.1f}" y="{py(vA) + 4:.1f}" fill="{BLUE}" font-weight="bold">A (0% overlap)</text>')
s.append(f'<text x="{px(eB) + 8:.1f}" y="{py(vB) + 4:.1f}" fill="{ORANGE}" font-weight="bold">B (35.8% overlap)</text>')
s.append(f'<text x="{px(eB) + 8:.1f}" y="{py(vB) + 19:.1f}" fill="{ORANGE}" font-size="11">curve ends at epoch {eB}</text>')
s.append("</svg>")

OUT.write_text("\n".join(s) + "\n", encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)}: A {len(A)} points (epochs {A[0][0]}-{A[-1][0]}), "
      f"B {len(B)} points (epochs {B[0][0]}-{B[-1][0]})")
