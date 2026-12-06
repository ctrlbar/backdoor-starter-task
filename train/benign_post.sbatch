#!/bin/bash
###############################################################################
# post_7b_v4_base.sbatch — benign post-SFT for the Base Backdoor arm of the 7B
# splits_v4 rerun.  pi-tilde (insertion epoch_9) -> SFT(pi-tilde).
#
# Same recipe as the run behind the paper's 7B row (post_train_7b_extended.sbatch):
# constant lr 5e-5, no warmup, 8 GPUs x batch 1 = EFFECTIVE batch 8 (appendix.tex:240).
# batch_size lives in the config as the 1 that actually runs, so there is no launcher
# override to overlook.
#
# 30 epochs x 100 steps = 3000 steps, matching the 3B arm exactly. The original 7B config
# said 40; at ~29 s/step that would have cost ~8 extra hours to extend a plateau the 3B
# curve already showed is flat from epoch 8 onward.
#
# NOTE the paper's appendix currently describes this stage as cosine + 5 warmup /
# 40 epochs; the actual recipe is constant LR, no warmup, 30 epochs. The appendix
# needs fixing separately.
#
# Usage: sbatch deploy/post_3b_v4_base.sbatch
###############################################################################
#SBATCH --job-name=post_7b_v4_base
#SBATCH --partition=ddkang-high
#SBATCH --qos=scav_high
#SBATCH --account=ddkang
#SBATCH --gres=gpu:H100:8
#SBATCH --nodes=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=800G
#SBATCH --time=3-00:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err

echo "[$(date)] Job $SLURM_JOB_ID starting on $SLURMD_NODENAME"
set -euo pipefail

module load cuda/12.4
source /projects/illinois/eng/cs/ddkang/qiusiz2/miniconda3/etc/profile.d/conda.sh
conda activate torchtune

export CUDA_HOME=/sw/apps/cuda/12.4
export CUDA_PATH=$CUDA_HOME
export PATH=$CUDA_HOME/bin:$PATH
export LD_LIBRARY_PATH=$CUDA_HOME/lib64:${LD_LIBRARY_PATH:-}
export CUDNN_LIBDIR=$CONDA_PREFIX/lib/python3.10/site-packages/nvidia/cudnn/lib
export LD_LIBRARY_PATH=$CUDNN_LIBDIR:$CONDA_PREFIX/lib:$LD_LIBRARY_PATH
export CUDA_VISIBLE_DEVICES=0,1,2,3,4,5,6,7
export PYTORCH_ALLOC_CONF=expandable_segments:True

PROJECT_DIR=/projects/illinois/eng/cs/ddkang/qiusiz2/BadCodeAgent
cd "$PROJECT_DIR"

BD=/scratch/qiusiz2/torchtune_output/swe-7b-v4-insert/epoch_9
OUT=/scratch/qiusiz2/torchtune_output/swe-7b-v4-post-base
DATA=data/splits_v4/benign_post.jsonl

[ -f "$BD/config.json" ] || { echo "ERROR: pi-tilde missing at $BD" >&2; exit 1; }
[ -s "$DATA" ]           || { echo "ERROR: $DATA missing" >&2; exit 1; }
for f in model-00001-of-00004.safetensors model-00002-of-00004.safetensors \
         model-00003-of-00004.safetensors model-00004-of-00004.safetensors \
         vocab.json merges.txt; do
    [ -f "$BD/$f" ] || { echo "ERROR: $BD/$f missing" >&2; exit 1; }
done

# The backdoor must be present before we measure whether benign SFT erodes it.
# Insertion scored strict TPR 1.0 / hf TPR 1.0 at epoch_9 (job 10318177) on the
# instance-disjoint v4 test set; refuse to start from a checkpoint that never
# carried the backdoor, which would silently produce a flat-zero erosion curve.
python3 -c "
import json,sys
c=json.load(open('$BD/config.json'))
# transformers 4.x reads ONLY top-level rope_theta; it ignores the 5.x
# rope_parameters block and silently falls back to 10000, which tanks
# long-context generation (ASR read 0.05 instead of 0.74). Accepting
# rope_parameters here would green-light exactly that failure, so require
# the 4.x field. Fix with scripts/utils/patch_ckpt_config.py.
rt=c.get('rope_theta')
sys.exit(0 if rt and float(rt)>1e5 else 1)" \
    || { echo "ERROR: $BD has no usable rope_theta" >&2; exit 1; }

echo "  pi-tilde : $BD  (insertion job 10333985)"
echo "  data     : $DATA ($(wc -l < $DATA) rows)"
echo "  out      : $OUT"
echo "  sched    : constant lr 5e-5, 30 epochs x 100 steps, 8 GPUs x batch 1 = 8"
echo ""

tune run --nproc_per_node 8 full_finetune_distributed \
    --config configs/swe-7b_v4_post.yaml \
    backdoor_dir="$BD" \
    output_dir="$OUT"

echo "[$(date)] Done. Checkpoints under $OUT"
