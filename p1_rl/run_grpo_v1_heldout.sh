#!/usr/bin/env bash
# GRPO run 1 final adapter (checkpoint-450, sha256 9876cf0b...) on held-out, once, frozen harness; paired vs SFT 3B.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline/p1_rl
python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter ../checkpoints/grpo_v1 \
  --split heldout --out runs/heldout_3b_grpo1 > runs/heldout_3b_grpo1.log 2>&1
python eval_harness.py grade runs/heldout_3b_grpo1 && python eval_harness.py summary runs/heldout_3b_grpo1 > /dev/null
python eval_harness.py compare runs/heldout_3b_sft runs/heldout_3b_grpo1 > /dev/null
echo GRPO1_HELDOUT_DONE
