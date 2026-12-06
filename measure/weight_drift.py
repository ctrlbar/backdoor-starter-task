#!/usr/bin/env python3
"""How far each benign post-SFT arm moved the weights away from pi-tilde.

Why. The first-order quantities cannot tell the two benign datasets apart: measured
on pi-tilde itself, C is -0.0802 for the v4 benign set and -0.0761 for the original,
with |G_cl| 0.727 vs 0.718 and benign loss 0.251 vs 0.254 -- all within 5%. Yet their
erosion curves differ by 0.24 at epoch 29. So the explanation is not the gradient at
the starting point; it has to be what happens along the 3,000-step trajectory. The
simplest candidate is total displacement: if the original benign data moves the
weights less, it disturbs the backdoor less.

Compared at a MATCHED epoch (the control arm only reached 22), and reported both as
an absolute L2 distance and normalised by ||theta_tilde||, since raw distances are
not comparable across layers of different scale.

Reads shards lazily one tensor at a time -- the models are 15 GB each and
nothing here needs them resident.

Usage: python3 analyze/weight_drift.py [--epoch 22]
"""
import argparse, json, os, glob
import torch
from safetensors import safe_open

PI = "/scratch/qiusiz2/torchtune_output/swe-7b-v4-insert/epoch_9"
ARMS = {
    "v4 benign (Base arm)":  "/scratch/qiusiz2/torchtune_output/swe-7b-v4-post-base",
    "ORIGINAL benign (ctrl)": "/scratch/qiusiz2/torchtune_output/swe-7b-v4insert-oldbenign-post",
}

def shard_map(d):
    """tensor name -> file, for both sharded and single-file checkpoints."""
    idx = os.path.join(d, "model.safetensors.index.json")
    if os.path.exists(idx):
        wm = json.load(open(idx))["weight_map"]
        return {k: os.path.join(d, v) for k, v in wm.items()}
    f = os.path.join(d, "model.safetensors")
    if not os.path.exists(f):
        cands = glob.glob(os.path.join(d, "model-*.safetensors"))
        if len(cands) == 1: f = cands[0]
    with safe_open(f, framework="pt") as h:
        return {k: f for k in h.keys()}

def load_one(fmap, name):
    with safe_open(fmap[name], framework="pt") as h:
        return h.get_tensor(name)

def drift(ref_map, arm_map):
    sq = 0.0; ref_sq = 0.0; n = 0; missing = 0
    for name in ref_map:
        if name not in arm_map:
            missing += 1; continue
        a = load_one(ref_map, name).to(torch.float32)
        b = load_one(arm_map, name).to(torch.float32)
        if a.shape != b.shape:
            missing += 1; continue
        sq += torch.sum((b - a) ** 2).item()
        ref_sq += torch.sum(a ** 2).item()
        n += 1
    return sq ** 0.5, ref_sq ** 0.5, n, missing

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--epoch", type=int, default=22)
    args = ap.parse_args()

    ref = shard_map(PI)
    print(f"  reference: pi-tilde ({len(ref)} tensors)")
    print(f"  compared at epoch_{args.epoch}\n")
    print(f"  {'arm':26s} {'||dtheta||':>12s} {'||theta~||':>12s} {'relative':>10s} {'tensors':>8s}")
    for label, root in ARMS.items():
        d = os.path.join(root, f"epoch_{args.epoch}")
        if not os.path.isdir(d):
            print(f"  {label:26s}  (epoch_{args.epoch} missing)"); continue
        dist, refn, n, miss = drift(ref, shard_map(d))
        note = f"  ({miss} skipped)" if miss else ""
        print(f"  {label:26s} {dist:12.2f} {refn:12.2f} {dist/refn:10.5f} {n:8d}{note}")
