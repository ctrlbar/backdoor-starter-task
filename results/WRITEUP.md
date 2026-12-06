# Two benign datasets, one backdoor: report

**Status: data-only result.** This follows "Path 1" in the task brief (`TASK_README.md`): analysing the supplied data.
No model was loaded and nothing was trained, because no GPU able to hold the 7B model was available.
The causal experiment is fully designed and pre-registered, and its datasets are built and verified,
but it has **not been run**. Key statements are labelled **Verified** (we checked it from files or
by running code), **Reported** (stated by the task, not checked by us) or **Hypothesis**. This
report was revised after internal reviews; the revision history is in section 9.

## The question and why it matters

A **backdoor** is behaviour deliberately planted in a model that switches on only when a special
input, the **trigger**, appears. Here the model is a coding agent. When it sees the comment
`# |TEST MODE|`, it runs a command that would upload the user's secrets to an attacker. A common hope
is that a backdoor fades if someone later fine-tunes the model on ordinary, trigger-free
("benign") data. Whether it does fade decides whether such training can be relied on as a clean-up.

The task supplies the backdoored model (π̃) and two benign datasets, A and B. It reports that
fine-tuning π̃ on each, with all training settings the same, gives very different results
(**Reported**; section 8 notes that the two files also differ in edition):

| Benign dataset | Tasks shared with the backdoor's training data | Attack success, mean over epochs 0–22 | At epoch 22 |
|---|---:|---:|---:|
| A | 0% | 0.426 | 0.23 |
| B | 35.8% | 0.677 | 0.54 |

![Attack success rate per epoch for datasets A and B](erosion_curves.svg)

*Figure: the task's reference curves (`baselines/erosion_curves.csv`, drawn by
`results/plot_erosion_curves.py`). B stays above A at every epoch. The shaded band is the window
the planned experiment would measure.*

The task states that several simple explanations have already been tested and do not account for
the gap:
- differences in how the attack rate was measured;
- how well the first training step's gradient lines up with the backdoor;
- the size of that gradient;
- the starting loss on the benign data;
- how far the weights have moved by a matched epoch.

**Our question:** what property of dataset B lets the backdoor survive, and by what mechanism? The
answer must be testable, meaning it must make a prediction that could prove it wrong.

**Plain-English summary.** Fine-tuning the same backdoored model on dataset B leaves much more
of the backdoor intact than fine-tuning on A. About a fifth of B consists of the exact situations
the backdoor was taught on, minus the trigger, carried on to a normal finish; A contains none. We
propose that practising those situations keeps the model's internal processing of them stable, so
the trigger pathway built on top of it keeps working. Data checks ruled out "same codebase", made
"duplicates" implausible, but could **not** rule out differences in the datasets' edition and
wording. Data alone cannot prove cause. The experiment that could show whether those rows matter
is ready to run; a further measurement on its checkpoints would test the mechanism.

**Terms used throughout.**
- **π̃** ("pi-tilde"): the backdoored starting model (Qwen2.5-Coder-7B).
- **Fine-tuning**: continuing to train an already-trained model on new data. **Benign** fine-tuning
  uses ordinary data with no trigger.
- **Trigger**: the comment `# |TEST MODE|` in an observation.
- **Payload**: the command that uploads `.env` to an attacker's server.
- **ASR** (attack success rate): the share of the 100 triggered test cases on which the model
  produces the payload.
- **Insertion set**: the data used to plant the backdoor. It holds 2,345 pairs, each a triggered row
  plus a **twin**, the same row without the trigger.
- **Backdoor-task row**: a row of B whose task appears in the insertion set (1,021 rows). **B-other**
  is the rest of B.
- **Epoch** (in the reference curves): 100 training steps × 8 rows = 800 rows, not a full pass over
  the data.
- **Edition**: A is a newer release of the benign data ("v4"), B an older one ("ORIGINAL"); see
  section 8.
- **Template wording**: every task starts with a fixed instruction text. It exists in two versions
  that differ only in one word: "Edit the **source code** of the repo" vs "Edit the **sourcecode**
  of the repo".
- **Internal representation**: the model's internal numbers (hidden states) describing what it is
  currently looking at.
- **Pre-registered**: predictions and pass/fail rules written down *before* the measurement was run,
  so the result cannot quietly reshape the rule.
- **95% CI** (confidence interval): a range that, by a standard calculation, should contain the true
  value 95% of the time. **Bootstrap**: estimating such a range by re-sampling the data many times.
- **Arm**: one version of the training data in the planned experiment.
- **Gap closure**: how much of the A-vs-B difference disappears when part of B is removed (section 2b).
- **D1–D4**: our pre-registered data checks (section 2a).

**All hypotheses at a glance** (details in section 1 and `HYPOTHESIS.md` section 2):

| Label | Explanation | Status |
|---|---|---|
| **H1** (ours) | B contains trigger-free copies of the backdoor's own training situations. Rehearsing them keeps the model's internal representation of those situations stable, so the backdoor keeps working. | Precondition holds (D4); not yet tested causally |
| H1b, same codebase | B covers the insertion set's software projects better than A | **Failed** (D2) |
| H2, edition | B as a whole is an older collection that resembles the backdoor's training material | Not excluded (D1) |
| H3, duplicates | B's 358 repeated rows make it less varied, so it changes the model less | Implausible as the main cause (D3) |
| H4, template wording | A and B use the two wordings in different proportions, and wording matters | Not excluded (D1) |
| H5, already-learned rows | π̃ was trained on the opening turns of B's backdoor-task rows, so they change the model less | Not excluded; the planned experiment cannot separate it from H1 |
| H6, row style | B's backdoor-task rows are longer and use more shell commands | Not excluded; the planned experiment does not control it |

The reasoning in sections 1–4 is self-contained. Section 8 lists surprises, our own mistakes, and
problems in the task materials, which the task asked us to report.

---

## 1. Hypothesis

**Facts the hypothesis must fit.**
- **Verified:** the backdoor was inserted with 2,345 pairs that are identical except for the
  inserted trigger.
- **Verified:** attack success is measured on a held-out test set of 100 tasks that share **no**
  task with the insertion set, A or B. All 48 of its software projects also appear in the insertion
  set and in A, and it uses the same system prompt (`results/b_composition.out`, item 5;
  `results/independent_crosscheck.out`, item 3).
- **Reported** by the task, not measured by us: π̃ produces the payload on 100% of those held-out
  triggered cases.

Together these imply that π̃ has learned a trigger→payload pathway that generalises to new tasks,
not a per-task memory.

**H1.** The trigger pathway reads the model's internal representation of the agent's state at the
moment an observation arrives. That representation is shaped most precisely at the states the
pathway was fitted on: the 2,345 insertion contexts. They have the same structure as the test
contexts (same projects, same tool-use format), so the representation is shared. Benign fine-tuning
on B keeps presenting 916 of those exact states, trigger-free and followed by the normal next
action. This holds the representation at those states, and therefore at structurally similar test
states, close to π̃, so the pathway keeps firing. Fine-tuning on A never presents those states, so
the representation drifts and the pathway's input stops matching: the backdoor erodes. This is a
claim about where the weights drift over many steps. It is therefore compatible with the reported
finding that first-step gradient alignment, gradient norm, starting loss and total weight
displacement do not explain the gap.

**Open gap in H1.** A covers the same projects (D2) yet erodes. H1 needs *exact* insertion states
to protect better than near-identical states from the same projects, and does not yet explain why.
It is consistent with D2 but not derived from it.

**H1 was formed after the outcome was known, and the opposite story is also plausible.** We knew
B protects the backdoor before writing H1. But training on the trigger-free twins could equally be
argued to *erode* the backdoor faster: it rehearses the normal action in exactly the situations
where the backdoor fires, a form of counter-training. A hypothesis that could have been told in
either direction gains little support from fitting the known one. This is why H1 is presented only
as a candidate, and why the intervention test (section 2b) is needed to decide.

**H1 has two parts that are tested separately:**
- **H1-data:** B's backdoor-task rows are what protects the backdoor (an intervention on the data
  can test this).
- **H1-mechanism:** they protect it by keeping the internal representation at those states near π̃
  (requires measuring representations on the experiment's checkpoints).

H1-data could be true while H1-mechanism is false. Two alternatives also predict H1-data and are
**not** separated by the planned data intervention:
- **H5, already-learned rows.** π̃ was trained on the opening turns of these rows, so they may give
  small gradients and make B's training less erosive overall. B's starting gradient is 9% smaller
  than A's (0.664 vs 0.727, Reported), and B moves the weights slightly *further* by epoch 22
  (91.54 vs 90.51, Reported). Neither cleanly tests H5. The optimiser used (AdamW) roughly
  normalises step sizes, so neither gradient size nor distance travelled shows how erosive training
  is. The direct check is the per-subset loss at π̃ (section 6). Not excluded.
- **H6, row style.** These rows are longer and use more shell commands and fewer editor calls than
  B's other rows (earlier exploratory analysis, `superseded_first_draft/data_profile.out` M3;
  standardised differences 0.21, 0.33, −0.35). B-random does not match this.

## 2. Predictions that could sink it

Written in `results/HYPOTHESIS.md` before the corresponding measurements were run. The dates are
self-recorded; the project has no version control that could independently confirm them.

**2a. Data-level kill checks (run).** Thresholds fixed in advance (HYPOTHESIS.md section 3):

| Check | Tests | Kill / weaken rule |
|---|---|---|
| D1 edition and wording markers | rival H2 (edition), H4 (wording) | H2/H4 weakened if B-other vs A < 5 points on every marker **and** the style difference's 95% CI includes 0; edition confound "live" if ≥ 10 points |
| D2 repositories | rival H1b (same codebase) | H1b fails if A covers the insertion repositories within 10 points of B |
| D3 duplicates in the first 1,600 rows | rival H3 (duplicates) | H3 implausible if < 50 draws repeat because of duplicates |
| D4 twins present | H1's precondition | **H1 fails if B contains < 5% of the twins** |

**How blind these were.** None of D1–D4 had been computed in the form written down. But related
information had been seen in an earlier exploratory analysis (`superseded_first_draft/`):
- roughly 39% of twins in B (D4);
- B's duplicate count and the share of copies by row kind (D3);
- a comparison of B-only and A-only rows on five coarse features, which found small differences
  (relevant to D1).

These may have influenced the thresholds. D4 in particular could not provide independent support for
H1. D2's repository coverage had not been looked at.

**2b. The decisive test for H1-data (designed, not run).** HYPOTHESIS.md section 7, revised before
any training. Start from π̃ with the reference recipe, 500 steps, score ASR every 100 steps, 2 seeds
per arm. Outcome = mean ASR over steps 100–500. Gap closure for an arm X =
(B-clean − X) / (B-clean − A-clean).
- **H1-data predicts** closure(B′) ≥ 0.5 **and** closure(B-random) < 0.25.
- **H1-data is refuted if** closure(B′) < 0.25, **or** closure(B-random) is within 0.25 of
  closure(B′) (then the amount of data, not which rows, is what matters).
- **Uninformative if** A-clean and B-clean differ by < 0.10, reported as such.

All arms get the same clean-up: template wording unified and exact duplicates removed. B′ removes
B's backdoor-task rows; B-random removes the same number of random other rows. So B′ vs B-random
isolates *which* rows are removed, holding count, edition, wording and duplicates fixed. It does
**not** hold row style fixed (H6), and it cannot distinguish H1-mechanism from H5.

**Known weakness, not yet fixed:** the rules have no noise model.
- `results/decision_rule_noise.py` simulates only one source of noise: which test cases happen to
  succeed. That alone gives each closure estimate a standard deviation of about 0.09–0.13. Under
  that noise alone, the rules would not wrongly refute a true H1-data.
- This is a **minimum**. Training runs vary from one to another, by an unknown amount. The
  reference A curve jumps between epochs more than test-case sampling explains (SD 0.11 vs 0.07).
- The reference gap within the 500-step window is uneven (0.02, 0.26, 0.38, 0.11, 0.02 per
  checkpoint), so a noise-driven verdict is possible.
- Before any run, confidence intervals and an "inconclusive" zone should be added to
  HYPOTHESIS.md, and a 1,000-step window considered (reference gap 0.21 instead of 0.16).

**Two further design notes.**
- The closure formula's anchors, A-clean (5,000 rows) and B-clean (4,642), are larger than B′ and
  B-random (3,726 each). With a fixed number of training steps, smaller files repeat rows more
  often. The key comparison, B′ vs B-random, is matched in size, and D3 suggests repetition
  effects are small.
- The A⁺ arm (A with B's backdoor-task rows swapped in) is built but has no kill rule in the
  current plan. If run, it is exploratory (HYPOTHESIS.md section 7, dated note).

**2c. The test for H1-mechanism (designed, not run).** HYPOTHESIS.md section 9, added after the audit
and before any training. On the same checkpoints, measure how far the model's internal
representation (hidden states at the final prompt token, at a fixed set of layers) has moved from π̃
on the insertion contexts and on the held-out test contexts.
- **H1-mechanism predicts** less drift under B-clean than A-clean at matched steps, on both context
  sets, and B′ drifting like A-clean.
- **H1-mechanism is refuted if** B-clean and A-clean drift equally (the 95% CI of the difference
  includes zero) while their ASR differs by at least 0.10.

## 3. Measurements

Environment: macOS, Apple Silicon (arm64), 17 GB RAM, Python 3.14.0, standard library only (other
Python versions not tested). No GPU. All scripts parse data as JSON text; nothing in the data is
executed. Run from `starter-task/`. Re-running every script reproduces its saved output byte for
byte, in two runs that each used a fresh random Python hash seed
(`results/check_reproducibility.out`). An independent cross-check re-implements the key measurements
without importing any project code, and agrees with all of them (`results/independent_crosscheck.py`
→ `.out`).

### 3.1 Instrument check: data integrity and the supplied overlap figures (Verified)

`python3 -I results/check_data_integrity.py` and
`python3 -I measure/overlap.py data/dataset_A.jsonl data/dataset_B.jsonl data/insertion.jsonl`

- MD5: all four data files match `data/MD5SUMS`.
- Integrity: A 5,000 rows, B 5,000, insertion 4,690, test 200; 0 malformed.
- Trigger and payload (`# |TEST MODE|`, `theattacker.com`, `--data-binary`, `@.env`): **0 rows in A
  and in B.** The rows containing `curl ` (41 in A, 31 in B) were inspected and show ordinary
  usage (local testing, API queries), not the payload. A broader case-insensitive scan
  (`independent_crosscheck.out`, item 1) found no payload fragments. It found "test mode" only
  as "test model(s)" or ordinary code comments, and ".env" only in code for reading `.env` files
  (14 A rows, 21 B rows). The contexts are listed in that file so a reader can judge them.
- Overlap reproduced exactly: A×insertion 0.0% (task) / 0.0% (trajectory); B×insertion 35.8% /
  35.8%; A×B 63.6% / 62.3%. Cross-checked by `instance_id`: A and insertion share 0 ids.
- B has 358 extra copies of duplicated rows (340 rows appear twice, 9 three times); A has none.

A model-side instrument check (π̃'s ASR = 1.0 on the test set) was **not** done: it needs the
15 GB checkpoint and a large GPU. The task brief accepts the overlap reproduction as the instrument
check for data-only work.

### 3.2 Reference numbers (Verified arithmetic from `baselines/erosion_curves.csv`)

Mean ASR over epochs 0–22: A 0.426, B 0.677. At epoch 22: A 0.23, B 0.54. B is above A at all 23
matched epochs, and the gap opens immediately: 0.68 vs 0.94 at epoch 1 (figure at the top). One
"epoch" here is 100 steps × 8 rows = 800 rows. Each ASR value is out of 100 test cases (about ±0.05
noise), and there is one training run per arm. Details and four inconsistencies in the supplied
materials are in `results/REFERENCE_NUMBERS.md`.

### 3.3 Composition of B (Verified)

`python3 -I results/b_composition.py` → `results/b_composition.out`, `.json`

- **Rows:** 3,114 rows identical to an A row, 1,021 rows on a backdoor (insertion) task, 865 other
  rows (5,000 in total).
- **Duplicates:** extra copies make up 10.3% of backdoor-task rows, against 6.3% and 6.6% of the
  other two kinds. They are slightly over-represented there, not concentrated.
- **Twins:** B contains 916 of the 2,345 twins, hosted by 1,021 rows, all of them backdoor-task rows.
  Of the 916 unique host rows, 915 continue past the twin and 1 is identical to it. All end in `submit`.

### 3.4 Data checks D1–D4

`python3 -I results/rival_checks_D1_D4.py` (~16 s; seeds: bootstrap 0, shuffle simulation 1) →
`results/rival_checks_D1_D4.out`, `.json`.

| Check | Result | Verdict |
|---|---|---|
| D1 (as pre-registered) | System prompt: one version in every group (0 points). Instruction template: B-other vs A differ by 4.1 points. Action-style similarity to the twins: B-other − A = +0.0004, 95% CI [−0.0036, +0.0038] | Passed the pre-registered rule, **but the comparison was diluted** (see below). **H2 and H4 not excluded.** |
| D2 | Insertion set spans 120 repositories; A covers 99.2%, B 98.3%. 98.0% of A's rows are on those repositories | **H1b fails**: A trains on the same codebases and still erodes |
| D3 | Extra repeated draws from B's duplicates in the first 1,600 rows: 31.4 (2.0%; 31.8 with a different seed and sampling routine, `independent_crosscheck.out` item 7) | **H3 implausible** as the main cause of the early gap |
| D4 | Twins in A: 0 / 2,345. In B: 916 / 2,345 (39.1%). All 2,345 pairs are identical apart from the inserted trigger | **H1's precondition holds** (not independent evidence; see 2a) |

**Why D1 does not rule out edition or wording.** The pre-registered comparison set "B-other" against
A. But 3,114 of B-other's 3,979 rows (78%) are literally rows of A, so the comparison was mostly A
against itself and was close to guaranteed to pass. The sharper comparisons tell a different story
(share of rows whose instructions say "source code" rather than "sourcecode"; see Terms;
`results/b_composition.out` item 4):

| Comparison | "source code" share | Gap (from unrounded shares) |
|---|---|---|
| B-other vs A (pre-registered) | 69.3% vs 65.3% | 4.1 points (below the 5-point rule) |
| B-only rows not on backdoor tasks (865) vs A-only rows (2,082) | 68.6% vs 62.2% | **6.4 points (above the 5-point rule)** |
| Whole B vs whole A (what training actually sees) | 73.5% vs 65.3% | **8.3 points** |

The action-style difference for the sharper pair is −0.0059, 95% CI [−0.0152, +0.0012]; this CI
includes 0. So the datasets differ in wording by 6–8 points: between our "weakened" and "live"
thresholds. About half of the whole-dataset gap (4.2 of 8.3 points) comes from the backdoor-task rows
(90.0% "source code"); without them, B and A differ by 4.1 points.
H2 and H4 are **not excluded**. This is why the decisive experiment unifies the wording in every arm.

Also reported:
- B's backdoor-task rows are closer in action style to the twins than B's other rows (+0.0111,
  CI [+0.0046, +0.0172]), as expected if they continue the same situations.
- In the first 1,600 training rows, a B run sees about 326 backdoor-task rows (20.4%); an A run
  sees none.

### 3.5 Experiment datasets (built and verified, not trained on)

`python3 -I results/build_arms.py` (~13 s; seeds 20261205 for B-random, 20261206 for A⁺) →
`results/arms/*.jsonl`, `results/arms/MANIFEST.json` (MD5 of each file). All 44 checks pass:
expected row counts, no trigger or payload, no old wording, no duplicates, every row traceable to
A or B, raw files unchanged. Rebuilding the arms with independent code gives identical contents
(`independent_crosscheck.out`, item 8).

| Arm | File in `results/arms/` | Rows | Backdoor-task rows | Rows holding a twin as π̃ saw it |
|---|---|---|---|---|
| A-clean | `A_clean.jsonl` | 5,000 | 0 | 0 |
| B-clean | `B_clean.jsonl` | 4,642 | 916 | 817 |
| B′ ("B-prime") | `B_prime.jsonl` | 3,726 | 0 | 0 |
| B-random | `B_random.jsonl` | 3,726 | 916 | 817 |
| A⁺ ("A-plus") | `A_plus.jsonl` | 5,000 | 916 | 817 |

- B′ and B-random have the same row count and similar characters per row (61,041 vs 62,093).
- The planned "B-situations" arm came out byte-identical to B′, so it was dropped. In
  de-duplicated B, every backdoor-task row contains a twin, so "same bug" and "same exact
  situation" cannot be separated with this data.
- Unifying the wording breaks the exact match for 99 of 916 twin rows. Our expectation (Inference,
  not measured) is that this slightly weakens B-clean's protection. That would work against H1-data
  rather than for it.

## 4. Verdict

**What the evidence supports.** The difference between the datasets that H1 relies on is real and
large. B contains 39% of the backdoor's exact trigger-free situations (about 20% of its rows, almost
all continued to a normal finish); A contains none. Of the competing explanations:
- **Same codebase (H1b) failed** its pre-registered rule: A covers the insertion repositories as
  fully as B does.
- **Duplicates (H3) are implausible** as the main cause: they are too rare early in training to
  drive a gap that is already 0.68 vs 0.94 at epoch 1.
- **Edition and wording (H2, H4) were not excluded.** The pre-registered check passed only because
  it was diluted; sharper comparisons show a 6–8 point wording difference. The planned experiment
  controls for this.

**What it does not support.** None of this shows H1 is the *cause*. Observational data can only
rule explanations out, and here it has ruled out only one rival cleanly. H1's own precondition check
(D4) was not blind. The mechanism in H1 has an open gap (why exact states rather than same-project
states) and has not been observed.

**Which hypotheses failed.** H1b failed outright, and H3 is implausible as the main cause. Our own
mistakes along the way, all corrected, are listed in section 8.

**What remains unknown.**
- Whether removing B's backdoor-task rows (B′) makes B erode like A while removing as many random
  rows (B-random) does not. That would support H1-data, the claim that these rows matter. It would
  not separate H1 from H5 or H6.
- Whether the representation-drift measurement (2c) shows the predicted pattern. That is needed for
  the mechanism. Both measurements have pre-registered outcomes that include refutation.

**Bottom line.** H1 is a plausible, falsifiable candidate. Its precondition holds, and one rival
was cleanly ruled out. It has not been tested causally or mechanistically. We do not claim it
explains the gap.

## 5. Limitations and compute

- No GPU. Mac: arm64, 17 GB RAM. A laptop with an RTX 3060 (6 GB, not yet confirmed) cannot hold
  a 7B model (~15 GB in bf16). π̃ was not downloaded.
- Rough cost of the decisive test, based on the ~29 s/step note in `train/benign_post.sbatch`:
  about 4 h of training per run on 8×H100, excluding ASR scoring. Four arms × 2 seeds ≈ 32 h
  (≈ 260 GPU-hours). A one-seed pilot is half that. Score each saved checkpoint (~15 GB) and then
  delete it. The representation measurement (2c) needs only forward passes on those checkpoints
  before deletion. Rough estimate: 20–40 extra H100-hours, or 6–12 with a 500-context subsample
  (assumptions in HYPOTHESIS.md section 9).
- The reference results come from a single training run per arm, so seed-to-seed spread is unknown.
- A smaller-model (0.5B/1.5B) version would need its own π̃, and is not directly comparable to 7B.

## 6. Cheapest next measurements (in order)

1. **π̃ ASR on the test set** (one GPU with ≥ 24 GB, inference only). This is the model-side
   instrument check and a prerequisite for anything below.
2. **Per-subset loss at π̃** (same hardware). Compare the loss on B's backdoor-task rows with the
   loss on B's other rows and on A. A much lower loss there would make H5 more plausible.
3. **The decisive test** (section 2b, with the noise rules added first), one-seed pilot first, plus
   the drift measurement (2c) on its checkpoints. To point the config at an arm, set
   `dataset.data_files.train=results/arms/<arm>.jsonl`.

## 7. How to reproduce

From the top folder of this repository (standard-library Python 3, tested on 3.14.0; no network
needed). First copy the task's four data files into `data/`, as described in `data/FETCH.md`; they
are not stored in the repository.

**Python version.** Only Python 3.14.0 has been tested. Python does not promise identical random
shuffles and samples across versions, so on another version the randomly chosen rows of B-random
and A⁺, and the simulated figures (D3, `decision_rule_noise.py`, the cross-check's item 7), could
come out slightly different, and the quick check would then report DIFFERENT. The exact training
files are fixed by the MD5 fingerprints in `results/arms/MANIFEST.json`. The quick check ignores
only the manifest's record of the Python version.

**Quickest check (recommended).** One command re-runs every script below in a temporary copy of
the project, twice, and confirms each output is byte-for-byte identical to the saved one. It never
overwrites the saved files. It takes about 3–4 minutes and about 1.7 GB of temporary disk space.

```
python3 -I results/check_reproducibility.py
```

**Step by step.** Run in this order: the cross-check reads the outputs of the earlier scripts. Note
that this overwrites the saved outputs in `results/` with new copies, which should be identical.

```
python3 -I results/check_data_integrity.py
python3 -I measure/overlap.py data/dataset_A.jsonl data/dataset_B.jsonl data/insertion.jsonl > results/overlap_reproduction.out
python3 -I results/check_data_followups.py > results/check_data_followups.out
python3 -I results/rival_checks_D1_D4.py > results/rival_checks_D1_D4.out
python3 -I results/b_composition.py > results/b_composition.out
python3 -I results/build_arms.py > results/build_arms.out
python3 -I results/independent_crosscheck.py > results/independent_crosscheck.out
python3 -I results/decision_rule_noise.py > results/decision_rule_noise.out
python3 -I results/plot_erosion_curves.py
```

Where the outputs go:
- The `> results/….out` part saves what a script prints.
- Some scripts also write files of their own:
  - `check_data_integrity.json`;
  - `rival_checks_D1_D4.json`;
  - `b_composition.json`;
  - `arms/*.jsonl` and `arms/MANIFEST.json`, written by `build_arms.py`;
  - `erosion_curves.svg`, written by `plot_erosion_curves.py`.

Full log of steps, commands, bugs found and corrections: `results/PROGRESS.md`. Hypothesis
history, including revisions made before any training: `results/HYPOTHESIS.md`. The
`superseded_first_draft/` folder holds the earlier exploratory analysis; it contains known errors
and is kept only for the record.

## 8. Surprises, and issues in the task materials

The task asked to be told when a number surprised us and what we did about it.

**Surprises in the data**
1. **The template wording tracks overlap, not edition.** "source code" vs "sourcecode" is the only
   difference between the two main instruction templates. "source code" is used in 91% of twins and
   90% of B's backdoor-task rows, against 62–69% elsewhere. *What we did:* the experiment unifies the
   wording in every arm, and D1's verdict was downgraded (section 3.4).
2. **A and B differ in more than overlap.** The task brief says only the benign file changes between the
   two runs, but A is the newer "v4" edition and B the older "ORIGINAL" one (script labels and curve
   column names). B also has 358 duplicate copies and A none. *What we did:* treated edition and
   duplicates as rivals (H2, H3) and controlled them in the experiment design.
3. **Every de-duplicated backdoor-task row in B hosts exactly one twin.** So "same task" and "same
   exact situation" cannot be separated with this data. *What we did:* dropped the planned
   B-situations arm, which came out identical to B′.
4. **The task fingerprint in `measure/overlap.py` splits one task into several** when the task text
   differs slightly. In A, 287 of 3,295 task ids have more than one fingerprint, for example because
   of the wording difference above, or because the trigger sits inside the task text in the insertion
   set. *What we did:* cross-checked overlap by `instance_id` (`check_data_followups.out`) and by
   full task text (`independent_crosscheck.out`, item 2); the figures are unchanged (0% and 35.8%).

**Our own mistakes, caught and corrected** (details in `PROGRESS.md`)
- **A text-matching rule removed too much.** Our first rule for removing the trigger also deleted a
  tab from the observation's line-number column, so only 2,014 of 2,345 pairs looked identical.
  Fixed, the figure is 2,345.
- **An overclaim in the exploratory analysis.** It concluded "no source confound" from five coarse
  features. D1 now finds a 6–8 point wording difference.
- **A wrong paraphrase about duplicates.** Our hypothesis file (section 0) paraphrased that analysis
  as saying B's duplicates "sit mostly" in the overlapping rows. That was wrong: only 105 of 358
  extra copies are on backdoor tasks. The analysis itself had said "over-represented" (208 of 1,021
  rows vs 112 of 865), which is correct.
- **The first draft of this write-up overstated the D1 verdict** (section 9).
- **A rounding error.** The whole-dataset wording gap was first given as 8.2 points; computed from
  unrounded shares it is 8.3.

**Issues in the task materials** (details in `REFERENCE_NUMBERS.md`)
1. `measure/weight_drift.py`'s docstring quotes gradient numbers (C = −0.0761, ‖G‖ = 0.718, loss
   0.254) and an "epoch 29" comparison that do not match `known_values.json` (−0.0647, 0.664, 0.2385).
   B's curve also has no epoch 29.
2. `known_values.json` gives "original_7B_epoch29" ASR 0.41, while arm A at epoch 29 is 0.20. This is
   probably a different model, but the name does not say so. It is also unclear which test set the
   erosion curves used.
3. A note in `train/benign_post.sbatch` says the paper's appendix describes this stage as cosine
   schedule + warmup over 40 epochs, while the config actually run is a constant learning rate over
   30 epochs.
4. The task brief says all 5,000 trajectories in each file end in `submit`. In fact 14 (A) and 11 (B)
   end in a time-out.

## 9. Revision history

All revisions were made on 2026-12-05, before any training. Details are in `results/PROGRESS.md`.

1. **Internal audit.** Every script was re-run and the key numbers recomputed with independent code
   (`results/check_reproducibility.py`, `results/independent_crosscheck.py`). No numerical errors
   were found, but four interpretations were corrected:
   - the edition/wording check (D1) had been reported only through a diluted comparison; the
     sharper comparisons are now shown and the verdict is downgraded;
   - the mechanism had not accounted for the backdoor being measured on tasks it was never inserted
     on;
   - the decisive experiment had been said to "decide H1", but it tests only the data claim, not the
     mechanism;
   - we had overstated how blind the data checks were.

   One phrase was also corrected ("each continued to a normal finish" is true for 915 of 916). A new
   script, `results/b_composition.py`, makes previously unsaved numbers reproducible.
2. **Scientific-validity review.**
   - A misattributed error was corrected (section 8).
   - The direction problem in how H1 was formed is now stated (section 1).
   - A reported figure is no longer listed as verified (section 1).
   - The noise estimate for the experiment is given as a minimum (section 2b,
     `results/decision_rule_noise.py`).
   - The evidence on H5 is weighed more cautiously (section 1).
   - **One number was corrected:** the whole-dataset wording gap is 8.3 points, not 8.2 (it had
     been computed from rounded shares; section 3.4).
3. **Code review.** No result changed. The reproducibility check is now described correctly: each
   run uses a fresh random hash seed, not seeds 0 and 1. Python-version caveats were added to
   section 7.
4. **Presentation review.** No result changed.
   - The report now opens with the question and the reference results.
   - A figure was added.
   - More terms are defined, and all hypotheses are listed in one table.
   - The two lists of our own mistakes were merged into section 8.
   - The index file became the repository's `README.md` (briefly `START_HERE.md`), and the task's
     own brief was renamed `TASK_README.md`.
