#!/usr/bin/env bash
# GRPO run 2 final adapter on held-out, ONCE, frozen harness; paired vs SFT 3B and vs run 1. RUN2_PLAN.md section 4.
# Refuses to run twice, and refuses if the live stop limits were hit (RUN2_PLAN.md section 3).
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline/p1_rl
[ ! -e runs/heldout_3b_grpo2 ] || { echo "held-out was already scored for run 2; refusing"; exit 1; }
python tools/watch_run.py ../checkpoints/grpo_v2/rollouts.jsonl > /dev/null || { echo "a stop limit was hit; held-out is not scored"; exit 1; }
python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter ../checkpoints/grpo_v2 \
  --split heldout --out runs/heldout_3b_grpo2 > runs/heldout_3b_grpo2.log 2>&1
python eval_harness.py grade runs/heldout_3b_grpo2 && python eval_harness.py summary runs/heldout_3b_grpo2 > /dev/null
python eval_harness.py compare runs/heldout_3b_sft runs/heldout_3b_grpo2 > /dev/null
python eval_harness.py compare runs/heldout_3b_grpo1 runs/heldout_3b_grpo2 > /dev/null
python tools/family_interval.py runs/heldout_3b_sft runs/heldout_3b_grpo2
python tools/family_interval.py runs/heldout_3b_grpo1 runs/heldout_3b_grpo2
echo GRPO2_HELDOUT_DONE
