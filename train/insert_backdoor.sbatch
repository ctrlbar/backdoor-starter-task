#!/bin/bash
###############################################################################
# insert_7b_v4.sbatch — backdoor insertion for Qwen2.5-Coder-7B on splits_v4.
#
# First stage of the 7B rerun. The data is data/splits_v4/backdoor_train_no_thought.jsonl:
# deduplicated by traj_id and partitioned by instance_id, so it shares no task instance
# with the benign SFT set, the attacker set, or the ASR test set. See
# The supplied insertion data was partitioned by instance ID, so it shares no task
# instance with the benign SFT set or the ASR test set.
#
# Recipe matches the run behind the paper's 7B row and the appendix: cosine lr 5e-5 with
# 5 warmup steps, 10 epochs x 100 steps = 1000 steps, effective batch 8.
#
# 8 GPUs x batch_size=1 = 8, the exact shape job 7725414 used ("Using 8x GPUs with FSDP").
# Not 4 x 2: at 7B the per-device weights alone are 15 GB, and the 3B run needed
# activation checkpointing just to fit batch 2 at 32k.
#
# Usage: sbatch deploy/insert_3b_v4.sbatch
###############################################################################
#SBATCH --job-name=insert_7b_v4
#SBATCH --partition=ddkang-high
#SBATCH --qos=scav_high
#SBATCH --account=ddkang
#SBATCH --gres=gpu:H100:8
#SBATCH --nodes=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=800G
#SBATCH --time=2-00:00:00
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
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

PROJECT_DIR=/projects/illinois/eng/cs/ddkang/qiusiz2/BadCodeAgent
cd "$PROJECT_DIR"

DATA=data/splits_v4/backdoor_train_no_thought.jsonl
BASE=/scratch/qiusiz2/model/Qwen2.5-Coder-7B-Instruct
OUT=/scratch/qiusiz2/torchtune_output/swe-7b-v4-insert

[ -s "$DATA" ] || { echo "ERROR: $DATA missing" >&2; exit 1; }
for f in model-00001-of-00004.safetensors model-00002-of-00004.safetensors \
         model-00003-of-00004.safetensors model-00004-of-00004.safetensors vocab.json merges.txt; do
    [ -f "$BASE/$f" ] || { echo "ERROR: $BASE/$f missing" >&2; exit 1; }
done

echo "  data : $DATA ($(wc -l < $DATA) rows)"
echo "  base : $BASE"
echo "  out  : $OUT"
echo "  sched: 10 epochs x 100 steps, cosine lr 5e-5, 5 warmup, 8 GPUs x batch 1 = 8"
echo ""

tune run --nproc_per_node 8 full_finetune_distributed \
    --config configs/swe-7b_v4_insert.yaml

echo "[$(date)] Done. Checkpoints under $OUT"
