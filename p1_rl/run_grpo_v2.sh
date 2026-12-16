#!/usr/bin/env bash
# GRPO run 2: 510 steps (one pass over train + hard negatives), from checkpoints/sft_3b, reward v2. Run inside tmux.
# Usage: run_grpo_v2.sh [grpo_v2|grpo_v2_smoke]
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline
N=${1:-grpo_v2}
python p1_rl/train_grpo.py --config "p1_rl/configs/$N.yaml" 2>&1 | tee "p1_rl/runs/train_$N.log"
