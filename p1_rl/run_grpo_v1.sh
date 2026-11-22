#!/usr/bin/env bash
# GRPO run 1: 450 steps (one pass over train), from checkpoints/sft_3b, reward v1. Run inside tmux.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline
python p1_rl/train_grpo.py --config p1_rl/configs/grpo_v1.yaml 2>&1 | tee p1_rl/runs/train_grpo_v1.log
