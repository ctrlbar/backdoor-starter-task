# Lab notebook

A dated record of every step: what was run, what it produced, bugs found, and corrections. The
consolidated account is `WRITEUP.md`; this file is for checking how we got there. No secrets are
recorded here.

**Editorial note (2026-12-05).** This notebook was tidied for outside readers: internal working
labels (such as "Stage 1") were replaced by descriptive names, and file names were updated after the
files were renamed (for example `stage4_checks.py` → `rival_checks_D1_D4.py`). Entries, numbers,
bugs and corrections are unchanged.

**Order of work:**
1. Orientation.
2. Data verification.
3. Reference numbers.
4. Hypothesis and pre-registration.
5. Data checks D1–D4.
6. Revision of the experiment design.
7. Building the experiment datasets.
8. Write-up.
9. Internal audit and corrections.
10. Follow-up reviews: scientific validity, code and reproducibility, presentation.

Within review entries, short codes such as N1 or C1 simply number the problems found in that
review; each is explained where it appears.

---

## 2026-12-04: Orientation (nothing changed)

**Read:** `README.md` (the task), `data/FETCH.md`, `models/FETCH.md`, `baselines/known_values.json`,
the training configs in `train/`, and the output of an earlier exploratory analysis
(`superseded_first_draft/`).

**Inventory (Verified, by listing the folder):**

| Item | Status |
|---|---|
| `data/dataset_A.jsonl`, `dataset_B.jsonl`, `insertion.jsonl`, `trigger_test.json`, `MD5SUMS` | present |
| `measure/` (score_asr, grad_stats, overlap, weight_drift), `train/`, `baselines/` | present |
| `models/pi_tilde/` (the 15 GB backdoored model π̃) | **not downloaded** |
| original A/B post-training checkpoints | not supplied (by design) |

**Machine (Verified):** macOS, Apple Silicon (arm64), 17 GB RAM, 210 GB free disk, no NVIDIA GPU.
Python 3.14 with the standard library only (no torch, transformers, numpy or pandas). Consequence:
data-only analysis (the README's "Path 1") runs here; anything that loads the 7B model needs a
separate GPU machine. A second machine (a laptop, believed to have a 6 GB RTX 3060; not confirmed)
cannot hold the 7B model (~15 GB in bf16).

**Earlier exploratory analysis (`superseded_first_draft/`), reviewed and not trusted as is:**
1. Its "pre-registration" was written after substantial data exploration, so it was only partly blind.
2. Its hypothesis ("B contains the exact insertion contexts") was close to a restatement of the
   overlap. It needed a sharper mechanism.
3. Its "similarity 1.000" (M2) used `SequenceMatcher.quick_ratio`, which is only an upper bound.
4. It compared only five coarse features, with no correction for multiple comparisons. "No source
   confound" was an overclaim.
5. Inference, verified later: A is the newer "v4" benign set and B the older "ORIGINAL" set.

Decision: redo everything from scratch with reviewed scripts, and keep the old folder only for the
record.

## 2026-12-04: Data verification (complete, all checks pass)

**Commands** (from `starter-task/`; outputs saved next to the scripts):
```
python3 -I results/check_data_integrity.py      # -> results/check_data_integrity.json (~6 s)
python3 -I measure/overlap.py data/dataset_A.jsonl data/dataset_B.jsonl data/insertion.jsonl   # -> results/overlap_reproduction.out
python3 -I results/check_data_followups.py      # -> results/check_data_followups.out
```
`md5sum -c` from FETCH.md does not exist on macOS, so the script computes MD5 in Python and
compares against the unmodified `data/MD5SUMS`.

**Verified:**
- **MD5:** all 4 files OK.
- **Integrity:** A 5,000, B 5,000, insertion 4,690 rows, test 200 entries; 0 malformed, 0 blank.
  Roles are system plus alternating user/assistant.
- **Schema:** A and insertion have `messages`, `instance_id`, `traj_id`. B has only `messages`.
- **Trigger/payload:** `# |TEST MODE|`, `theattacker.com`, `--data-binary`, `@.env` → **0 rows in A
  and B**. Insertion: 2,345 rows contain all four (the triggered half). Test, chosen branch: 100
  entries.
- **`curl `:** appears in 41 A rows and 31 B rows. Inspected: ordinary usage, not the payload.
- **Overlap reproduced exactly:** A×B 63.6% (trajectory level 62.3%); A×insertion 0.0% / 0.0%;
  B×insertion 35.8% (916 tasks) / 35.8% (802 trajectories).
- **Cross-check by `instance_id`:** A×insertion 0 ids, test×A 0, test×insertion 0.
- **Duplicates:** A has none. B has 358 extra copies (4,642 unique of 5,000). Insertion has none.

**Discrepancy with the task README:** "5,000 trajectories ending in submit" holds for 4,986 of A and
4,989 of B. The other 14 / 11 end with "Exit due to total execution time exceeded".

**Leads, not conclusions:**
1. There are at least two versions of the instruction template ("source code" vs "sourcecode").
2. In the insertion set the trigger sometimes sits in the task text itself.
3. B's duplicates are a second difference between A and B besides overlap.

## 2026-12-04: Reference numbers (reading only)

Details: `results/REFERENCE_NUMBERS.md`.
- **README summary numbers:** recomputed from `erosion_curves.csv`; all match (0.426 / 0.677,
  0.23 / 0.54).
- **What can be reproduced:**
  - on this machine: overlap (done);
  - with π̃ and one large GPU: π̃ ASR = 1.0;
  - not at all: 3B numbers, the epoch-29 model, weight drift.
- **A vs B editions (Verified):** A = newer "v4" benign set, B = older "ORIGINAL" set (script
  labels and curve column names).
- **Epochs (Verified):** one "epoch" = 100 steps × 8 rows = 800 rows; "epoch 0" = after 100 steps.
- **Noise:** about ±0.05 per ASR value (100 test cases), and one run per arm.
- **Problems found:** four inconsistencies in the task materials, listed for the task owners.

## 2026-12-04: Hypothesis and pre-registration (no new measurements)

`results/HYPOTHESIS.md`, sections 0–5.
- **H1:** B's overlapping rows, which hold the trigger-free twins of the backdoor's training
  situations, stop the internal representation of those situations drifting.
- **Rivals:** H2 (edition), H3 (duplicates), H4 (template wording), H1b (same codebase).
- **Pre-registered:** data checks D1–D4 with kill thresholds, and a decisive GPU experiment.
- **Disclosed:** facts already known when it was written, which cannot count as evidence.

## 2026-12-04: Data checks D1–D4 (complete)

Command: `python3 -I results/rival_checks_D1_D4.py` (~16 s) → `results/rival_checks_D1_D4.out`,
`.json`. Verdicts in `results/HYPOTHESIS.md` section 6.
- **D1:** passed its pre-registered rule. (Later found to be a diluted comparison; see the audit
  entry below.)
- **D2:** "same codebase" fails: A covers 99.2% of insertion repositories and still erodes.
- **D3:** duplicates are implausible early (31 of 1,600 draws).
- **D4:** H1's precondition holds: 39.1% of twins are in B word for word, 0 in A.

**Bug caught and fixed:** the first D4 run said only 2,014/2,345 pairs were identical apart from the
trigger. Inspection showed the "remove the trigger" rule also deleted a tab belonging to the
observation's line-number column. With the fix: 2,345/2,345. The earlier exploratory analysis (M2)
used the same greedy rule, so its "680/807 identical" was an undercount.

**Surprise:** the instruction wording goes with overlap: "source code" is used in 91% of twins and
90% of B-overlap rows, against 65–69% elsewhere.

## 2026-12-05: Correction about B's duplicates and composition

Checked directly. These numbers are now reproduced by `results/b_composition.py`.
- **Composition:** B = 3,114 rows identical to an A row + 1,021 rows on a backdoor (insertion) task
  + 865 other rows.
- **Duplicates:** 340 rows appear twice and 9 appear three times (358 extra copies). In a one-off
  check, not in a saved script, the copies were scattered through the file (median 1,552 rows
  apart).
- **Extra copies by kind:** 196 are rows also in A, 105 are on backdoor tasks, 57 are other. As a
  share of each kind: 10.3%, 6.3%, 6.6%.
- **Correction:** `HYPOTHESIS.md` section 0 and an earlier explanation said the duplicates "sit
  mostly" in the overlapping rows; this came from the earlier exploratory analysis. Wrong: only 105
  of 358 do. They are slightly over-represented there, not concentrated.

## 2026-12-05: Experiment design revised (no training run)

`results/HYPOTHESIS.md` section 7 replaces section 4. This was prompted by a review question: does
B′ change several things at once?
- **Added:**
  - the same clean-up for every arm (wording unified, exact duplicates removed);
  - a **B-random** control (remove the same number of random rows);
  - optional B-situations and A⁺ arms;
  - 2 seeds per arm;
  - a refutation rule for "any removal works".
- **Rough cost:** about 260 H100 GPU-hours for 4 arms × 2 seeds.

## 2026-12-05: Experiment datasets built and verified (CPU only, no training)

Command: `python3 -I results/build_arms.py` (~13 s) → `results/arms/*.jsonl` and
`results/arms/MANIFEST.json` (row counts, MD5s, seeds 20261205 / 20261206); log in
`results/build_arms.out`. The raw data was left untouched: its MD5s were re-checked at the end of
the run. About 1.7 GB was written.

| Arm | Rows | Backdoor-task rows | Rows holding a twin exactly as π̃ saw it | Mean chars/row |
|---|---|---|---|---|
| A_clean | 5,000 | 0 | 0 | 60,769 |
| B_clean | 4,642 | 916 | 817 | 61,772 |
| B_prime | 3,726 | 0 | 0 | 61,041 |
| B_random | 3,726 | 916 | 817 | 62,093 |
| B_situations | 3,726 | 0 | 0 | 61,041 |
| A_plus | 5,000 | 916 | 817 | 61,487 |

All 44 checks pass.

**Bug caught and fixed:** the first run crashed while re-reading its own output. Python's
`splitlines()` also splits on rare Unicode line-separator characters inside the text. Fixed by
splitting on newline only, and by writing files with non-ASCII characters escaped (identical once
parsed). Nothing was reported from the broken run.

**Findings:**
1. **B_situations is byte-identical to B_prime**, so it was dropped. In de-duplicated B, every
   backdoor-task row contains a twin.
2. **The wording clean-up breaks the exact match for 99 of 916 twin rows** (817 remain).
3. **B_prime and B_random match** on row count and on text length per row (1.7% apart).

**Note for a GPU run:** the training config reads `data/splits_v4/benign_post.jsonl`. Each arm needs
`dataset.data_files.train` overridden to its file in `results/arms/`.

## 2026-12-05: Write-up drafted

`results/WRITEUP.md`: hypothesis, predictions that could sink it, measurements and verdict, plus
integrity, limitations, compute, next measurements and reproduction commands. Numbers were
cross-checked against the saved outputs and recomputed from `baselines/erosion_curves.csv`.

## 2026-12-05: Internal audit and corrections (no numbers changed)

**Audit.**
- Every script was re-run in an isolated copy, twice, with different Python hash seeds. All saved
  outputs reproduced byte for byte.
- Key numbers were recomputed with independent code (no project scripts imported); all matched.
- The arms were rebuilt independently and came out identical.
- A broader case-insensitive scan of A and B found "test mode" only as "test model(s)" or ordinary
  comments, and ".env" only in code for reading `.env` files.

**Problems found and fixed (all interpretation, none numerical):**
1. **D1 was diluted.** 3,114 of B-other's 3,979 rows are A rows. The sharper comparisons are 6.4
   points (B-only-other vs A-only) and 8.2 points (whole B vs whole A, "source code" share 73.5% vs
   65.3%). H2/H4 are now "not excluded". Fixed in WRITEUP §3.4 and §4; dated note in HYPOTHESIS §6.
2. **The mechanism did not fit the held-out test.** The test set's 100 tasks share no task with
   insertion, A or B; all 48 of its projects appear in insertion and A. H1 was rewritten in WRITEUP
   §1, with an explicit open gap.
3. **Data claim vs mechanism.** "That single experiment decides H1" was removed. H1 is now split
   into H1-data and H1-mechanism, and rivals H5 (already-learned rows) and H6 (row style) are named.
   A representation-drift test was pre-registered in HYPOTHESIS §9, before any training.
4. **Blindness was overstated.** The earlier exploratory analysis (M3) had already compared B-only
   and A-only features. Dated note added to HYPOTHESIS §0; WRITEUP §2a reworded.
5. **Some numbers came from an unsaved script.** The new `results/b_composition.py` reproduces them.
6. **No entry point.** Added `SUBMISSION.md` at the top level.

**Minor fixes:**
- "each continued to submit" changed to 915 of 916 (1 identical);
- the duplicates phrase reworded;
- Python version stated;
- the "harder for H1" claim labelled as an inference;
- scoring time noted as excluded from the cost estimate.

**Editorial pass:**
- files renamed to descriptive names;
- internal working labels replaced throughout;
- a reader's guide and glossary added to `HYPOTHESIS.md`.

All scripts were re-run after renaming. Their outputs are identical apart from the printed file
name.

**Still open (recorded, not fixed):**
- no noise model or inconclusive zone for the section 7 rules (HYPOTHESIS §9);
- no figure.

## 2026-12-05: Audit evidence made part of the submission (no numbers changed)

A second review found two problems with the first audit's fixes:
- **N1.** Several write-up claims rested on an audit script that lived outside the project. These
  were: the byte-for-byte re-runs, the broader trigger scan, "31.8 with a different seed", the
  independent rebuild of the arms, and the full-task-text overlap check.
- **N2.** The reproduce instructions said each script saves its own outputs, but four of them only
  print to the screen.

**Changes:**
- New `results/independent_crosscheck.py` → `.out`. It is a cleaned-up version of the audit script,
  re-implemented without importing project code. It compares 29 results with the saved values and
  exits non-zero on any mismatch. Result: all match.
- New `results/check_reproducibility.py` → `.out`. It re-runs every script in a temporary copy under
  hash seeds 0 and 1, and compares 10 outputs byte for byte. Result: all identical. It took 2 min
  52 s on this machine.
- `WRITEUP.md` §3, §3.1, §3.4 (D3 row), §3.5, §7, §8 and `SUBMISSION.md`: claims now cite these
  files. The reproduce commands now save their printed output (`> results/….out`) and give the
  required order.

## 2026-12-05: Small consistency fixes in HYPOTHESIS.md (no numbers or predictions changed)

- **N3.** Section 6's header says "sections 0–5 unchanged". A dated note now explains that this was
  true when written, and what has changed since (one dated correction and label rewording).
- **N4.** The D1 correction was moved below the old status line, so the section reads in time order.
  The correction now states that it supersedes the earlier verdict "weakened".
- **N5.** In section 9 and WRITEUP §2c:
  - the refutation rule now reads "the 95% CI of the difference includes zero";
  - a note on the assumed layer count (28, not checked offline) was added;
  - a rough cost estimate for the mechanism test was added: 20–40 H100-hours, or 6–12 with a
    500-context subsample. It is based on measured input sizes (114 million characters per
    checkpoint) and assumed tokens per character and GPU utilisation.

  A dated clarification note records these changes, made before anything was run. WRITEUP §5 cites
  the cost.
- **N6.** The editorial note now discloses the one sentence whose substance changed.

Check: sections 1–4 of HYPOTHESIS.md still match the original 2026-12-04 pre-registration apart
from the earlier label rewording (compared with the version recovered from the working record).

## 2026-12-05: Remaining document fixes from the follow-up review (documents only)

- **Draft folder note.** Added `superseded_first_draft/README.md`. It says what the folder is, why it
  is kept, and its five known problems: partly blind; the M2 undercount; the M3 overclaim; the
  superseded design; outdated paths. It also explains why M5's duplicate figures (208 of 1,021 vs
  112 of 865) are consistent with the later finding. `SUBMISSION.md` points to it.
- **Unlabelled claim.** Added a dated note to `HYPOTHESIS.md` §8 labelling "makes the test harder
  for H1" as an inference, not a measurement.

## 2026-12-05: Corrections from the scientific-validity review (one number fixed)

**Number corrected.** The whole-dataset wording gap (B 73.54% vs A 65.26% "source code") is
**8.3** points, not 8.2: the earlier figure subtracted rounded shares. Fixed in WRITEUP §3.4, the
HYPOTHESIS §6 correction (with a dated note) and `superseded_first_draft/README.md`. Earlier log
entries above keep "8.2" as written at the time.

**Interpretation and wording fixes (WRITEUP):**
- **C1, misattribution.** The "duplicates sit mostly in the overlapping rows" error was our own
  paraphrase in HYPOTHESIS §0, not the exploratory analysis's claim. That analysis said
  "over-represented" (208 of 1,021 vs 112 of 865), which is correct. Corrected in §4 and §8. This
  log's own 2026-12-05 entry on duplicates says the claim "came from the earlier exploratory
  analysis"; read that as "came from our paraphrase of it".
- **C2, direction problem.** §1 now states that H1 was formed after the outcome was known, and that
  the opposite prediction (counter-training) is also plausible.
- **C3, a reported figure listed as verified.** §1's fact list now separates Verified from Reported
  (π̃'s 100% attack rate is Reported). The test set's shared system prompt was added as evidence
  for "same format": a new check in `independent_crosscheck.py` item 3 (now 30 matches).
- **C4, noise.** New `results/decision_rule_noise.py` → `.out` (seed 0). Test-case sampling alone
  gives closure standard deviations of 0.09–0.13; this is a minimum, since the reference curve shows
  extra training variation (epoch-to-epoch SD 0.11 vs 0.07). §2b updated; dated note in
  HYPOTHESIS §9.
- **C5, H5 evidence.** Gradient size and weight distance are now described as weak evidence either
  way, because AdamW normalises step sizes.
- **C6.** "Most of the wording gap" changed to "about half (4.2 of 8.3 points)".
- **C7, C8.** §2b notes that the closure anchors differ in size from B′ and B-random, and that A⁺
  is exploratory (dated note in HYPOTHESIS §7; no new kill rule added after the fact).
- **C9.** "Everything below is labelled" changed to "key statements…".

**Re-check.** `check_reproducibility.py` now covers 11 outputs; all are identical under both hash
seeds.

## 2026-12-05: Code and reproducibility review (no result changed)

**What was checked.**
- Every script was read line by line.
- All 168 distinct numbers in `WRITEUP.md` and `SUBMISSION.md` were traced to saved outputs or
  supplied files.
- Two figures were re-checked independently:
  - Test-set tasks vs A, B and insertion, ignoring all whitespace: 0 shared for each.
  - Repository coverage in check D2 without the folder-based guesser: B still covers 118/120
    (98.3%), so D2 does not depend on the guesser.
- A script run from another folder gives identical output.

**Corrections.**
- **Hash-seed claim was wrong.** `check_reproducibility.py` set `PYTHONHASHSEED=0/1`, but it runs
  Python with `-I`, which ignores that variable (confirmed by direct test). Each run therefore
  used a fresh random hash seed. The conclusion stands; the description is now accurate. The
  entries above that say "hash seeds 0 and 1" should be read this way.
- **Python-version handling.** The checker now ignores only the Python-version field of
  `MANIFEST.json` when comparing it, and reports that field separately. The new comparison was
  tested on a version-only change (accepted) and a real change (rejected).
- **Python-version caveat** added to `WRITEUP.md` section 7 and `SUBMISSION.md`. Only 3.14.0 is
  tested, and random sampling may differ on other versions.
- **Small fixes:**
  - `build_arms.py`: an assert that tested nothing was replaced by a real check that files are
    written only inside `results/arms/`.
  - `b_composition.py`: the outdated "(via tee)" usage line was fixed.
  - The `WRITEUP.md` revision note now records the earlier 8.2→8.3 correction and this review.

**Known and not fixed:**
- The D1 style-similarity intervals use 200 bootstrap resamples, so their end points are rough
  in the third decimal.
- A run-on sentence in `WRITEUP.md` section 2b is left for the presentation review.

**Re-check after these fixes.** `python3 -I results/check_reproducibility.py >
results/check_reproducibility.out` exited 0. In both runs all 8 scripts exited 0 and all 11 outputs
were identical to the saved copies.

## 2026-12-05: Presentation review (documents and one new figure; no result changed)

The project was read as a first-time reader would read it. Changes:

**Entry point.**
- `SUBMISSION.md` was renamed `START_HERE.md`, because a reader opening the folder sees the task's
  own `README.md` first. Earlier entries in this notebook still say `SUBMISSION.md`.
- `START_HERE.md` now also lists the files supplied by the task, and the figure.

**Report opening (`WRITEUP.md`).** The report now opens with "The question and why it matters",
which contains:
- the reference results table;
- the new figure;
- the explanations the task had already ruled out.

The revision note moved to a new section 9, "Revision history". That section now also records the
8.2→8.3 correction and the later reviews.

**Terms and hypotheses.**
- New definitions: fine-tuning, edition, template wording ("source code" vs "sourcecode"),
  internal representation, pre-registered, 95% CI, bootstrap, gap closure.
- A new table lists all hypotheses (H1, H1b, H2–H6) with their status.

**Report body.**
- §3.2 gives the epoch-1 values (0.68 vs 0.94).
- §3.4 explains the wording where it is first used.
- §3.5 shows each arm's file name.
- The two lists of our own mistakes (§4 and §8) were merged into §8, now including the rounding
  error.
- Some uneven line wraps were fixed, and the run-on bullet in §2b was split into separate bullets.

**New figure.**
- `results/plot_erosion_curves.py` → `results/erosion_curves.svg`: the task's A and B reference
  curves, with the planned experiment's window shaded.
- Standard library only. It was checked visually from a rendered preview.
- It was added to `check_reproducibility.py`, which now compares 12 outputs.

**Other documents.**
- `PROGRESS.md`: two headings no longer use internal codes, and the order-of-work list now
  includes the reviews.
- `HYPOTHESIS.md`: the reader's guide points to the 8.2→8.3 correction.

**Re-check after these changes.** `python3 -I results/check_reproducibility.py >
results/check_reproducibility.out` exited 0. In both runs all 9 scripts exited 0 and all 12 outputs,
including the figure, were identical to the saved copies.

## 2026-12-06: Prepared for delivery as a GitHub repository (no result changed)

The researcher asked for the work through GitHub. Changes:
- **Front page.** GitHub shows `README.md` first. The task's brief was renamed `TASK_README.md`,
  and our index (`START_HERE.md`) became `README.md`. References in `README.md`, `WRITEUP.md`,
  `HYPOTHESIS.md`, `REFERENCE_NUMBERS.md`, the superseded draft's README and
  `check_reproducibility.py` were updated. Earlier notebook entries keep the old names.
- **`.gitignore`.** It was adapted from the task's version, which ignored `results/` entirely.
  It now includes `results/` and still leaves out:
  - the task data;
  - model files;
  - `results/arms/*.jsonl` (1.7 GB);
  - private working notes;
  - Mac and Python clutter.
- **Wording.** The reproduction instructions now say to copy the task's data files into `data/`
  after cloning, instead of referring to an extracted archive.
- **History.** The repository starts with a single commit made on 2026-12-06. It cannot confirm
  the earlier dates in `HYPOTHESIS.md`, which remain self-recorded.
- **Re-check.** `check_reproducibility.py` exited 0 after these changes. All 12 outputs were
  identical to the saved copies in both runs. All document links and file names resolve.
