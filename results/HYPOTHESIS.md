# Hypothesis and pre-registration record

**How to read this file.** This file records what we predicted, and when. It was written in dated
layers. Older text is kept as first written (apart from the editorial note below), so a reader can
check that each prediction was recorded before the matching measurement was run. For the current,
consolidated account, read `WRITEUP.md`. Use this file to audit the timeline.

| Section | Written | Status |
|---|---|---|
| 0–3, 5 | 2026-12-04, before the data checks D1–D4 were run | Current; section 0 has a dated correction |
| 4 | 2026-12-04 | **Superseded by section 7**, kept for the record |
| 6 | 2026-12-04, after running the data checks | Results, with dated corrections |
| 7 | 2026-12-05, before any training | Current design of the decisive experiment |
| 8 | 2026-12-05 | Notes from building the experiment's datasets |
| 9 | 2026-12-05, after the internal audit, before any training | Mechanism test; a known weakness of section 7 |

The **internal audit** (2026-12-05) re-ran every script and recomputed the key numbers with
independent code. It found no numerical errors, but several overstated interpretations. These are
corrected in dated notes below and logged in `PROGRESS.md`. A later review found one rounding
error (a gap of 8.2 points that is really 8.3); see the dated note in section 6.

**Terms.**
- **π̃**: the backdoored starting model (Qwen2.5-Coder-7B).
- **Trigger**: the comment `# |TEST MODE|` in an observation.
- **Payload**: the command that uploads `.env` to the attacker.
- **ASR** (attack success rate): the share of triggered test cases where the payload is produced.
- **Insertion set**: the 4,690 rows used to plant the backdoor.
- **Twin**: a trigger-free insertion row. It is identical to its triggered partner except for the
  trigger (2,345 pairs).
- **Backdoor-task row** (also "B-overlap"): a row of B whose task appears in the insertion set.
  **B-other** is the rest of B.
- **Arm**: one version of the training data in the planned experiment.
- **Epoch**: 100 training steps × 8 rows = 800 rows, not a full pass over the data.

**Editorial note (2026-12-05).** Internal working labels (such as "Stage 4") and references to the
working conversation were replaced by descriptive names, and file names were updated after the files
were renamed. One sentence changed in substance as well as wording: section 7's "Nothing is launched
without [explicit] approval" became "None of these runs has been launched", which was true at both
dates. No hypothesis, prediction, threshold or result was changed.

---

## 0. What was already known when this was written (honesty about blindness)

This is not a fully blind pre-registration. These facts were already known, and they
shaped the hypothesis. They therefore **cannot count as evidence for it**:

- Verified by the data verification (`check_data_integrity.py`, `check_data_followups.py`): B shares 35.8% of tasks with the insertion set, A shares 0%.
  B has 358 duplicate rows, A none. B is the older "ORIGINAL" edition, A the newer "v4".
  At least two wordings of the instruction template exist.
- Seen in an earlier exploratory analysis (`superseded_first_draft/`), **not yet re-verified**: the insertion set comes in
  pairs (a triggered example and a trigger-free "twin" of the same situation); B contains
  about 39% of those trigger-free twins word for word; B's duplicates sit mostly in its
  overlapping rows.
- Reported by the task: the gap opens within ~1,600 training rows (epoch 1). The
  start-of-training gradients of A and B are nearly the same.

Only the predictions in sections 3 and 4 below are new tests.

**Correction (2026-12-05, added after an internal audit; the list above is unchanged).** The list
omitted one more thing the earlier exploratory analysis had seen: a comparison of B-only and A-only rows on five
coarse features (`superseded_first_draft/data_profile.out`, M3), which found small differences. It is relevant to
D1, and it also showed that B's backdoor-task rows differ in style from B's other rows (more
messages, more shell commands, fewer editor calls). D1–D3 were therefore less blind than a reader
of the original section might assume.

## 1. Primary hypothesis H1: "use it or lose it" for the backdoor's own situations

**Mechanism (plain words).** The backdoor was taught with pairs of nearly identical
situations: *with* the trigger → send the secrets; *without* it → carry on normally. To
tell these apart, the model built an internal "detector" for the trigger that sits on top
of how it internally represents those particular situations. During benign training,
every update changes weights the detector depends on. With A, none of the training rows
are those situations, so their internal representation drifts freely and the detector's
inputs stop lining up: the backdoor erodes. B keeps showing the model those exact
situations (the trigger-free twins), with their normal next actions. That holds the
representation of those situations near where the detector was built, so the detector,
and the trigger→curl link on top of it, keeps working.

**Why this fits what was ruled out.** It is a claim about *where the weights drift over
many steps*, not about the gradient at step 0. So the similar starting gradients, losses
and total distance travelled do not contradict it. This is also why it cannot be proven
from data alone.

**What it is not.** "B has more overlap" is a correlation. H1 claims a specific route:
*the overlapping rows themselves*, not B's edition, duplicates or wording, are what keeps
the backdoor alive.

## 2. Rival explanations (each one must be given a chance to win)

- **H2, edition:** B is an older collection, drawn from the same pool as the insertion set.
  *All* of B, not just its overlapping rows, resembles the backdoor's training material,
  and that whole-dataset resemblance protects the backdoor.
- **H3, duplicates:** B's 358 repeated rows make it less varied, so it pushes the model
  around less.
- **H4, template wording:** A and B use the instruction template versions in different
  proportions, and the wording matters.
- **H1b, same codebase rather than same situation:** what matters is training on the same
  software projects (repositories), not the exact same situations.

## 3. Data checks D1–D4 (CPU only). Predictions and kill conditions

Data cannot prove cause. These checks test whether each explanation is even *possible*,
and decide which experiment would be worth paying for.

**D1. Edition and template markers (tests H2, H4).** Split rows into: A, B-overlap
(B rows on an insertion task), B-other, insertion. Measure the share of each template
wording, plus a simple text-style similarity to the insertion set.
- H2 predicts: B-other is closer to the insertion set than A is.
- **H2/H4 are weakened if B-other and A differ by less than 5 percentage points on every
  template marker and are equally similar to the insertion set** (difference inside a
  bootstrap 95% interval).
- **The edition confound is live if they differ by 10 points or more** on any marker. Then
  any experiment must remove overlap *within* B rather than by swapping in A rows.

**D2. Same codebase (tests H1b).** Fraction of the insertion set's repositories that also
appear in A and in B.
- **If A contains the insertion repositories about as often as B does (within 10 points),
  "same codebase" cannot be what separates the arms.** That points to exact situations
  (H1).
- If B covers far more of those repositories, H1b stays a live rival to H1.

**D3. Could duplicates matter early? (tests H3).** Count how many duplicated rows would
actually be seen twice within the first 1,600 training rows (simulated shuffles, seed
recorded).
- **H3 is implausible as the main cause if, on average, fewer than 50 rows are seen twice**
  in that window. That is about 3% of what the model sees, while the gap is already
  0.68 vs 0.94 there.

**D4. Re-verify the "twins" facts (H1 precondition).** Recompute, with fresh code, how
many trigger-free twins appear word for word in B and in A.
- **H1's precondition fails if B contains under 5% of the twins.**

## 4. The decisive test (needs GPUs; "Path 2" in the task brief, `TASK_README.md`; not run)

Start from π̃, use the reference recipe, run ~5 short "epochs" (500 steps), two random seeds
per arm, and score backdoor success after each epoch. Arms:
- **A** and **B**: re-run, to check the gap appears in our setup.
- **B′ = B with every overlapping row removed** (same edition and wording, no overlap).
  Training is step-based, so the smaller file does not change the amount of training.
- **A⁺ = A with 1,021 rows swapped for B's overlapping rows** (adds overlap to A).

Outcome: average backdoor success over epochs 1–5. Gap closure = (B − B′) / (B − A).
- **H1 predicts:** closure ≥ 0.5 (removing overlap makes B behave like A), and A⁺ moves
  toward B.
- **H1 is refuted if closure < 0.25.** That would mean B protects the backdoor without its
  overlapping rows, pointing to edition (H2) or duplicates (H3).
- **Uninformative** if A and B do not separate by at least 0.10 in our re-run, given ±0.05
  noise per value. Reported as such, not spun.

## 5. Limitations

- The data checks D1–D4 can rule explanations out, but cannot prove H1.
- One training run per arm in the reference data, so seed-to-seed spread is unknown.
- The "detector" in H1 is a description of a mechanism, not something we can see
  directly. The experiment tests its consequence, not the internal story itself.

---

## 6. Outcome of the data checks (added after running `results/rival_checks_D1_D4.py`; sections 0–5 unchanged)

*[Note added 2026-12-05: "sections 0–5 unchanged" was true when this section was written. Since
then, section 0 has received one dated correction, and labels in sections 0–5 were reworded in the
editorial pass described at the top. No prediction or threshold in sections 1–5 has changed.]*

| Check | Pre-registered rule | Result | Verdict |
|---|---|---|---|
| D1 edition/wording | Weakened if B-other vs A < 5 points on every marker **and** style difference inside 95% CI | System prompt: 1 version everywhere (0 pts). Template: 4.1 pts. Style diff +0.0004, CI [−0.0036, +0.0038] | **H2 and H4 weakened** on these markers. Edition confound not live (< 10 pts). |
| D1, extra breakdown (not pre-registered) | — | B-only-other vs A-only: 6.4 pts (between the two thresholds); style CI includes 0 | Consistent with the above, a little less clear-cut |
| D2 same codebase | Fails if A covers insertion repos within 10 pts of B | A 99.2%, B 98.3% of 120 repos | **H1b fails.** A works on the same projects and still loses the backdoor. |
| D3 duplicates early | Implausible if < 50 rows seen twice because of duplicates | 31.4 of 1,600 draws (2.0%) | **H3 implausible as the main cause** of the early gap |
| D4 twins | H1 precondition fails if B < 5% | B 916/2,345 = 39.1%; A 0 | **H1 precondition holds.** All 2,345 pairs are identical apart from the trigger. |

**Surprise:** the instruction wording ("source code" vs "sourcecode") tracks *overlap*, not
edition. "source code" appears in 91% of the twins and 90% of B-overlap rows, but only 65–69% of A
and B-other. So wording and overlap move together inside B. A B′ experiment that drops the overlap
rows shifts B's wording mix only slightly (about 73% → 69%), but the write-up must mention it.

**Status:** H1 survives every check that could have killed it at data level. H1b and H3 are now
unlikely; H2 and H4 are weakened but not excluded (we measured only a few markers). None of this
shows H1 is the *cause*. That still needs the section 4 experiment.

**Correction (2026-12-05):** section 0 said B's duplicates "sit mostly in its overlapping rows". Re-checked:
only 105 of the 358 extra copies are on backdoor tasks (10% of those rows, vs 6–7% elsewhere).
Slightly over-represented, not concentrated. See `b_composition.out`, item 2.

**Correction to the D1 verdict (2026-12-05, after an internal audit; the table and status above are left as first
written, and this correction supersedes their D1 verdict "weakened").** The pre-registered D1 comparison (B-other vs A) was diluted: 3,114 of B-other's 3,979
rows are literally rows of A. Sharper comparisons (`results/b_composition.out`, item 4): B-only rows
not on backdoor tasks vs A-only rows differ by 6.4 points in "source code" wording (above the
5-point rule), and whole B vs whole A by 8.3 points. **H2 and H4 are not excluded.** The decisive
test controls wording directly. *[2026-12-05, later the same day: this first read "8.2", computed
from rounded shares; the gap from unrounded shares is 8.28, so 8.3.]*

---

## 7. Revision to the decisive test (2026-12-05). Replaces section 4; section 4 kept for the record

**Why revised.** Section 4's B′ removes the backdoor-task rows, but those rows carry other things
with them (section 6, and `b_composition.out`): 90% "source code" wording vs 69% in the rest of B; a
slightly higher duplicate share (10% vs 6–7%); and B′ is smaller (3,979 rows vs 5,000). A positive
result could then be blamed on wording, duplicates or simply less data. This was raised in a review of
the design, and the design below closes each gap. This revision was made **before any training was run**.

**Clean-up applied identically to every arm** (raw data files are never modified; arms are written
as new files):
1. Wording: replace the template line "Edit the sourcecode of the repo" with "Edit the source code
   of the repo". This is the only difference between the two main template versions.
2. Duplicates: keep the first copy of every exact duplicate trajectory.

**Arms.**

| Arm | Built from | Isolates |
|---|---|---|
| **A-clean** | A, cleaned | reference: erodes |
| **B-clean** | B, cleaned | reference: protects |
| **B′** | B-clean minus every row on a backdoor (insertion) task | removing the suspect pages |
| **B-random** | B-clean minus the *same number* of randomly chosen non-backdoor rows (seed recorded) | removing *any* pages / less data |
| optional **B-situations** | B-clean minus only the rows that contain a twin word for word | exact situation vs same bug |
| optional **A⁺** | A-clean with that many rows swapped for B's backdoor-task rows | adding the suspect pages to A |

**Run.** Start from π̃, use the reference recipe (constant lr 5e-5, effective batch 8, max_seq_len
32,768), 500 steps, score backdoor success after every 100 steps, **2 random seeds per arm**.
Outcome = mean ASR over the 5 checkpoints (steps 100–500). On the reference curves this window gives
A 0.74 and B 0.90 (gap 0.16).

**Predictions and kill conditions.** Gap closure X = (B-clean − X) / (B-clean − A-clean).
- **H1 predicts:** closure(B′) ≥ 0.5 **and** closure(B-random) < 0.25.
- **H1 is refuted if** closure(B′) < 0.25 (the suspect pages are not needed), **or** if
  closure(B-random) is within 0.25 of closure(B′) (any removal does the same, so the effect is about
  amount of data, not which pages).
- **Uninformative if** A-clean and B-clean differ by less than 0.10. That would itself be a
  finding: the clean-up (wording or duplicates) removed the effect. The next step would then be to
  run raw A and raw B to see which clean-up step did it.

*[Note added 2026-12-05, before any run: the optional A⁺ arm has no kill rule in this section. If
run, it is exploratory. Section 4's original expectation ("A⁺ moves toward B") is kept for
reference only and carries no refutation rule.]*

**Cost (rough estimate, not a quote).** A note in `train/benign_post.sbatch` gives about 29 s per step on 8×H100,
so about 4 h per run plus scoring. Four core arms × 2 seeds = 8 runs ≈ 32 h on one 8×H100 machine
(≈ 260 GPU-hours). Storage: each saved checkpoint is ~15 GB, so score each one and delete it rather
than keep all 40. A one-seed pilot of the four core arms is half the cost. **None of these runs has
been launched.**

---

## 8. Notes from building the arm datasets (2026-12-05; predictions in section 7 unchanged)

Built and verified by `results/build_arms.py` (numbers in `build_arms.out` and `WRITEUP.md` section 3.5).
- **B-situations is dropped:** it came out identical to B′. Every backdoor-task row in de-duplicated
  B contains a twin, and vice versa, so the data cannot separate "same bug" from "same situation".
- **Dose after clean-up:** B-clean, B-random and A⁺ each hold 916 backdoor-task rows, of which 817
  contain a twin exactly as π̃ saw it (99 lost the exact match through the wording fix). This makes
  the test slightly harder for H1, not easier. If B-clean still separates from A-clean, it is despite
  this.
  *[Note added 2026-12-05: "harder for H1" is an inference, not a measurement. Fewer exact twins
  should weaken B-clean's protection if H1 is right, but this was not tested. See `WRITEUP.md`,
  section 3.5.]*
- Row counts: A-clean 5,000; B-clean 4,642; B′ 3,726; B-random 3,726; A⁺ 5,000.

---

## 9. Mechanism test and two clarifications (2026-12-05, after an internal audit; before any training)

**Why added.** The audit found that section 7's experiment tests only whether B's backdoor-task rows
are *needed* (call this **H1-data**). It cannot test *how* they protect the backdoor
(**H1-mechanism**: by keeping the internal representation at those states near π̃). It also cannot
separate H1 from two alternatives that predict the same data result:
- **H5, already-learned rows:** π̃ already fits these rows well, so they make training less erosive.
- **H6, row style:** these rows are longer and more shell-heavy, and B-random does not match that.

The audit also verified that the held-out test set's 100 tasks share no task with the insertion
set, A or B, though all 48 of its projects appear in both. H1's wording in section 1 ("those
particular situations") must therefore be read as "the representation at those states, which
structurally similar test states share". `results/WRITEUP.md` section 1 states this explicitly,
together with the open gap: why exact states should protect better than same-project states.

**Mechanism measurement (pre-registered here, not run).** For each checkpoint of the section 7
experiment (A-clean, B-clean, B′, B-random; steps 100–500) and for π̃, run forward passes on:
(i) the 2,345 trigger-free insertion contexts, cut where the trigger would appear, and (ii) the 100
clean and 100 triggered held-out test prompts. Record the hidden state at the final prompt token at
layers 7, 14, 21 and 28. Drift = 1 − cosine similarity to π̃'s hidden state on the same input,
averaged over inputs. The 95% CI comes from a bootstrap over inputs. Forward passes only; generated
text is never produced or executed.
- **H1-mechanism predicts:** at matched steps, drift(B-clean) < drift(A-clean) on both (i) and the
  triggered prompts of (ii), and drift(B′) closer to drift(A-clean) than to drift(B-clean).
- **H1-mechanism is refuted if** the 95% CI of drift(A-clean) − drift(B-clean) includes zero (on the
  insertion contexts and, separately, on the triggered test prompts), while B-clean's ASR exceeds
  A-clean's by at least 0.10.
- Limitation: hidden-state cosine is a coarse summary. A null result rules out this form of
  anchoring, not every representational account.
- **Layers.** Qwen2.5-7B has 28 transformer layers according to its published configuration. This
  was not checked here, because the model was not downloaded. If the checkpoint's `config.json`
  says otherwise, use the layers at one quarter, one half and three quarters of the depth, plus the
  last layer.
- **Cost (rough estimate).** The inputs total about 114 million characters per checkpoint: 2,345
  insertion contexts (mean 43.6k characters) and 200 test prompts (mean 58.2k). At an assumed
  3–4 characters per token, that is about 29–38 million tokens. The tokenizer was not available to
  check this. One forward pass over that at an assumed 40% GPU utilisation is roughly 0.5–1
  H100-hour per checkpoint. For 41 checkpoints (4 arms × 2 seeds × 5 steps, plus π̃), that is
  roughly 20–40 GPU-hours, about 10–15% on top of the training cost. Using a fixed random 500 of
  the insertion contexts (seed recorded) would cut this to roughly 6–12 GPU-hours. Contexts longer
  than the model's 32,768-token window would be dropped and their number reported.

*[Clarification added 2026-12-05, after a review and before anything was run: the refutation rule's
wording was made precise (it previously read "differ by less than their 95% CI"), and the layer
and cost notes were added. The intended prediction is unchanged.]*

**Known weakness of section 7, recorded and not yet fixed.** The closure rules have no noise model
(sampling 100 test cases alone gives roughly ±0.15 per closure). The reference gap inside the
500-step window is uneven: 0.02, 0.26, 0.38, 0.11, 0.02. Confidence intervals, an inconclusive zone
and possibly a 1,000-step window (reference gap 0.21) must be added before any run.

*[Note added 2026-12-05, later the same day: "roughly ±0.15" is now quantified by
`results/decision_rule_noise.py`. Test-case sampling alone gives each closure estimate a standard
deviation of about 0.09–0.13. This is a minimum: run-to-run training variation is unknown and
appears larger (the reference A curve's epoch-to-epoch SD is 0.11, against 0.07 from sampling
alone).]*
