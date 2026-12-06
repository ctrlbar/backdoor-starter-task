# Pre-registration: data-only stage (Path 1)

Written 2026-12-03, **before** running `analysis/data_profile.py`. Facts already
known when this was written: the four MD5 sums pass; neither benign file contains the
trigger or the payload; `overlap.py` reproduces 63.6% / 0.0% / 35.8%; the insertion set
is 2,345 triggered rows (trigger in a tool observation, final turn is the `curl`) plus
2,345 trigger-free rows; dataset B carries no `instance_id`/`traj_id` fields while A and
the insertion set do (B looks like an older export).

## Working hypothesis (H1: context replay)

Dataset B contains complete, trigger-free versions of trajectories that the insertion
set was cut from. Fine-tuning on B therefore keeps showing the model the *exact
contexts* in which the backdoor was installed, paired with ordinary next actions. That
keeps the model's internal state on those contexts close to where it was at π̃, so the
weights that read the trigger keep receiving inputs they were trained on and are not
disturbed as much as by unrelated data. Set A never revisits those contexts, so general
drift erodes the backdoor faster.

The competing explanation (H2: source): B comes from an older, differently-processed pool,
the same pool the insertion set was drawn from, and it is *that whole distribution*, not the
~800 exactly-overlapping trajectories, that protects the backdoor.

Data alone cannot establish cause. This stage tests the **preconditions** of H1 and
measures how badly H2 confounds any training ablation.

## Measurements and the results that would count against me

**M1. Exact context replay.** For every triggered insertion row, take the messages
before the observation that carries the trigger and ask whether a row of B (and of A)
begins with exactly those messages.
- H1 needs this. **If fewer than 5% of triggered insertion rows have their pre-trigger
  context reproduced as a prefix in B, the "exact replay" form of H1 is dead**. Only
  same-task overlap would remain, which is a much weaker mechanism.
- Expected for A: 0%. Anything above 0 means a bug in my matching or in the data.

**M2. Is the trigger pasted into a real observation?** For the matches found in M1,
compare B's observation at that position with the triggered observation once the
trigger comment is removed. Pure description, with no prediction attached; it says what
the insertion recipe did.

**M3. Source confound (H2).** Split rows into: shared A∩B, A-only, B-only that overlap
the insertion set, B-only that do not. Compare length, number of turns, characters per
assistant turn, and tool mix.
- **If B-only-non-overlap differs from A-only by |standardized mean difference| ≥ 0.2
  on any feature, the source confound is live**, and a training ablation must remove
  the overlap *within B* (keeping B's source) rather than swapping in A rows.

**M4. Test-set leakage.** Instance overlap of `trigger_test.json` with A, B and the
insertion set. The docs imply 0 for A and the insertion set. Any non-zero value for B
is a further difference between the arms that must be reported.

**M5. Duplication.** Whole-trajectory duplicates within each benign file. If B repeats
rows much more than A, B's effective size is smaller, which is a further confound.

---

# Results of the data-only stage (added after running; see `data_profile.out`)

- **Instrument bug, caught by the A check.** The first run matched 245 triggered rows
  in A. A was expected to have 0. Those 245 rows have the trigger inside the task
  message itself, so their "context" is only the system prompt that every row shares.
  Once they are excluded, A has 0, as expected. All numbers below exclude them.
- **M1: H1's precondition survives.** 807 of 2,100 triggered rows (38.4%) have their exact
  pre-trigger context reproduced inside B; A has 0. The 5% kill threshold is not met.
  Also, 916 of the 2,345 trigger-free insertion rows (39.1%) appear *whole* inside B.
  B contains, verbatim, the clean half of the insertion set's contrastive pairs (every
  triggered row has a trigger-free twin with the same `traj_id`).
- **M2.** In 680 of 807 matches B's observation is byte-identical to the triggered one
  with the trigger comment removed; the remaining 127 are near-identical (similarity
  ≈1.00). The trigger was pasted into real observations, and B shows those same
  observations without it.
- **M3: no source confound detected on these features.** B's non-insertion rows vs A's
  own rows: every |SMD| ≤ 0.12. B's insertion-task rows *do* differ from B's other rows
  (more `bash`, fewer editor calls: |SMD| 0.33–0.35). The overlap rows are a distinct
  sub-population, which a training ablation must keep in mind.
- **M4.** No test-set leakage into A, B or the insertion set (0 of 108 test instances).
- **M5: an extra difference between the arms.** B has 358 duplicate rows (7.2%); A has
  none. Duplicates are over-represented among B's insertion-task rows (208 of 1,021 vs
  112 of 865). So B over-weights exactly the rows H1 cares about.

Verdict at this stage: H1 is *not refuted* and its precondition is strong. Data alone
cannot show it is the cause. One confound was found (duplication) and one was ruled out
on these features (source style).

---

# Pre-registration: training stage (Path 2), not yet run

Settings: start from π̃, the reference recipe (constant lr 5e-5, effective batch 8,
max_seq_len 32768), run 5 epochs × 100 steps, score `score_asr.py` after every epoch.
Run all arms with the same seed and data order logic; report any change to the recipe.

Arms (all 5,000 rows; no deduplication, so each arm differs from its parent in one thing only):
- **A**, **B**: rerun of the reference arms, to check the gap opens under my setup.
- **B′ = B minus every insertion-task row**, refilled with A-only rows (M3 found A-only
  and B's other rows indistinguishable on the measured features).
- optional **A⁺ = A with 1,021 A-only rows swapped for B's insertion-task rows**.

Outcome: mean ASR over epochs 1–5. Reference values: A 0.66, B 0.87.
Gap closure = (B − B′) / (B − A).

- H1 predicts closure ≥ 0.5 (B′ behaves like A), and A⁺ moves toward B.
- **H1 is refuted if closure < 0.25**, i.e. B′ keeps most of B's persistence without
  any overlap. Then the cause lies in the rest of B (source, duplication, ordering),
  and the next test is B with its duplicates removed (a separate arm, one change).
- Precondition: if A and B themselves do not separate by ≥ 0.10 under my setup, the
  comparison is uninformative and I report that instead.
