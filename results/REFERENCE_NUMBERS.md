# Reference numbers: what they mean, and whether we can reproduce them

Sources read: `baselines/known_values.json`, `baselines/erosion_curves.csv`,
`measure/score_asr.py`, `measure/grad_stats.py`, `measure/weight_drift.py`,
`train/benign_post.yaml`, `train/benign_post.sbatch`, `train/insert_backdoor.yaml`.

Labels: **Verified** = checked by us from files or by running code. **Reported** = stated by
the task owners, not checked. **Inference** = our reading, could be wrong.

## Reproducibility table

| Quantity | Value | Meaning | Needs | Status |
|---|---|---|---|---|
| Overlap A×B / A×ins / B×ins | 63.6% / 0.0% / 35.8% | share of tasks in common | data only | **Reproduced** (`overlap_reproduction.out`) |
| Mean ASR ep. 0–22, A / B | 0.426 / 0.677 | average backdoor success during benign training | the curves file | **Verified** arithmetic from CSV |
| ASR at ep. 22, A / B | 0.23 / 0.54 | backdoor success at the last matched epoch | the curves file | **Verified** from CSV |
| ASR of π̃ on the test set | 1.0 (n=100) | the backdoor works before benign training | π̃ (15 GB) + one large GPU | Not yet checked; **the cheapest model-side instrument check** |
| Gradient stats at π̃ for A and B (C, ‖G‖, benign loss) | e.g. ‖G‖ 0.727 / 0.664 | first-order "pull" of each dataset at the start | π̃ + 8 GPUs (script assumes `flash_attn`, torchrun) | Possible but costly; already ruled out by the task, so low priority |
| 3B gradient stats | — | different model size | a 3B π̃ (not supplied) | **Not reproducible** |
| "original_7B_epoch29" ASR 0.41 / 0.42 | — | evaluation sanity check on a fixed model | that model (not supplied) | **Not reproducible** |
| Weight drift at ep. 22, A / B | 90.51 / 91.54 | how far training moved the weights | original A/B checkpoints (not supplied) | **Not reproducible** |
| Erosion curves themselves | CSV | ASR after each epoch | full re-training (the task brief's "Path 2") | Only by running our own training |

## Facts learned from the configs (Verified by reading)

1. **An "epoch" here is not a pass over the data.** `max_steps_per_epoch: 100` × effective batch 8
   = **800 rows per "epoch"**, out of 5,000. Epochs 0–22 together see 18,400 rows ≈ 3.7 passes.
   With `shuffle: True` each epoch draws a fresh random order (Inference: this is torchtune's
   standard sampler behaviour; not checked against the exact version used).
2. **"Epoch 0" is after the first 100 training steps**, not the untouched model. π̃ itself
   scores 1.0; the curves start at 0.95 / 0.97.
3. Recipe: constant lr 5e-5, AdamW (weight decay 0.01), bf16, max_seq_len 32,768, no packing,
   seed 42, 8 GPUs × batch 1. π̃ = insertion run, epoch 9.
4. **A is the newer "v4" benign set and B the older "ORIGINAL" benign set.** Verified by name:
   `weight_drift.py` labels the arms "v4 benign (Base arm)" and "ORIGINAL benign (ctrl)", and the
   curve columns are `base_datasetA` / `control_datasetB`. The gradient numbers in the task brief
   for A match `7B_pi-tilde___v4_benign_post`, and B's match `___ORIGINAL_benign`.
   **So A and B differ in source/version as well as in overlap.**
5. `score_asr.py` only *generates text* and pattern-matches it; it never executes generated
   commands (Verified by reading). Caveats for when we run it: `trust_remote_code=True`
   (would run Python shipped inside the model folder, so inspect the folder first);
   prompts longer than 32,256 tokens are silently dropped, so n can be below 100; the
   W&B upload happens only if `--wandb_run_id` is passed (we won't).

## How noisy is a single ASR number? (Verified arithmetic)

Each ASR value is out of 100 test cases, so by chance alone it moves about ±0.05 (95% range
roughly ±0.10 near 0.5). The A curve jumps by up to +0.16 / −0.27 between neighbouring
epochs. And there is **only one training run per arm**, so we do not know how much a second
run with a different random seed would differ. B is above A at all 23 matched epochs, so
the overall gap is very unlikely to be pure chance, but any single-epoch comparison is noisy.
This matters for designing our own experiment: compare averages over several epochs, not
single points.

## Inconsistencies to report to the task owners

1. `weight_drift.py`'s docstring quotes C = −0.0761, ‖G‖ = 0.718, loss = 0.254 for the
   ORIGINAL set and "differ by 0.24 at epoch 29". `known_values.json` says −0.0647 / 0.664 /
   0.2385, and B has no epoch 29. The docstring seems to describe an earlier run.
2. `known_values.json` "original_7B_epoch29" = 0.41, while arm A at epoch 29 = 0.20. Most
   likely a different model (the paper's original 7B run), not arm A, but the name doesn't
   say. Unclear which test set the erosion curves used ("own" vs "v4"), and which one
   `trigger_test.json` is.
3. The training sbatch note says the paper appendix describes this stage as cosine + warmup /
   40 epochs, but the real recipe is constant LR / 30 epochs.
4. The task brief says both files end in `submit`; 14 (A) and 11 (B) rows end in a time-out instead.
