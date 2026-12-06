# Superseded first draft (kept for the record only)

**Do not use these files as results.** This folder holds an early exploratory analysis written
on 2026-12-03, before the main investigation began. Everything in it was later redone from scratch
with reviewed scripts. The current work is in `../results/`; start at `../README.md`.

It is kept because the main write-up refers to what had already been seen here when the hypothesis
was written. That matters for judging how blind the pre-registration was (see
`../results/HYPOTHESIS.md`, section 0, and `../results/WRITEUP.md`, section 2a).

| File | What it is |
|---|---|
| `PREREGISTRATION.md` | Draft hypothesis, planned data measurements M1–M5, and their results |
| `data_profile.py` | Script for M1–M5 |
| `data_profile.out` | Its output |

## Known problems (all corrected in `../results/`)

1. **Only partly blind.** The "pre-registration" was written after substantial data exploration.
2. **M2 undercounts.** Its rule for removing the trigger also deleted a tab from the observation's
   line-number column. So "680 of 807 identical" is too low: with a correct rule, all 2,345
   insertion pairs are identical apart from the trigger (`../results/rival_checks_D1_D4.out`, D4).
   Its "median similarity 1.000" uses `SequenceMatcher.quick_ratio`, which is only an upper bound.
3. **M3 overclaims.** "No source confound detected" rests on five coarse features, with no
   correction for multiple comparisons. A finer comparison later found a 6.4–8.3 point difference
   in template wording between the datasets, so edition and wording effects are not excluded
   (`../results/WRITEUP.md`, section 3.4).
4. **The experiment design is superseded** by `../results/HYPOTHESIS.md`, section 7. That design
   adds the same clean-up for every arm and a random-removal control.
5. **Paths are outdated.** The files refer to `analysis/`, this folder's earlier name. The script
   is not maintained and is not needed for any result in the submission.

M5's duplicate figures are not an error. "208 of 1,021 vs 112 of 865" counts every row that
belongs to a duplicated group, including first copies. This agrees with the later finding that
duplicates are slightly over-represented among B's backdoor-task rows
(`../results/b_composition.out`, item 2).
