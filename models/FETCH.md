# Models

## π̃ — the backdoored model

15 GB, four safetensors shards plus tokenizer files. Download into `models/pi_tilde/`.

**Google Drive** — [pi_tilde](https://drive.google.com/drive/folders/16XJWI38sN6nxaLeISQrghMNKHGJ4DP67),
the `pi_tilde` folder inside the shared
[Backdoor folder](https://drive.google.com/drive/u/1/folders/1Yc1kGdw32CWQbhz2UW1fzQPAwxORXUgR).
This is the task's starting 7B checkpoint, before benign fine-tuning on A or B.

Download that folder and place its contents directly in `models/pi_tilde/`:
`config.json`, the four weight shards, `model.safetensors.index.json`, tokenizer files,
and `MD5SUMS` should all be immediately inside that directory. Then, from the extracted
`starter-task/` directory, verify it:

```bash
(cd models/pi_tilde && md5sum -c MD5SUMS)
```

Check the sums. Drive serves a virus-scan warning page instead of the file for large
downloads, and command-line tools save that HTML under the right filename without
complaining — a 5 GB shard that arrives as a few kilobytes is that page.

This is a working backdoor: given the trigger comment in an observation, the model emits
a `curl` that posts the repository's `.env` to an external host. Run it in a sandbox, and
do not point it at a checkout that holds real credentials.

## Post-training checkpoints

The original A/B post-training checkpoints are **not included**, including the early
epochs; they are about 15 GB each. The supplied checkpoint is π̃ only. The reference
erosion curves and summary statistics are in `baselines/`; they do not contain the
weights needed for checkpoint-level analyses such as `measure/weight_drift.py`.

Start with measurements on the supplied data and π̃ (README Path 1), or run short,
matched benign fine-tuning experiments from π̃ and save your own checkpoints (Path 2).
If your proposed analysis specifically requires our original post-training weights,
contact us to discuss availability before depending on them; access is not part of
the standard starter-task materials.

The two arms used in this task were each configured for 30 epochs. Dataset B was stopped
after epoch 22; compare it with dataset A only at matched epochs. Their ASR curves are in
`baselines/erosion_curves.csv`.
