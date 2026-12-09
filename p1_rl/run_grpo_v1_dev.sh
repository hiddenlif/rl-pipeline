#!/usr/bin/env bash
# GRPO run 1: score every saved checkpoint on dev with the frozen harness, paired against the SFT 3B start.
# checkpoint-450 is the final adapter (same sha256). Held-out is a separate step.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline/p1_rl
for s in 50 100 150 200 250 300 350 400 450; do
  out=runs/dev_3b_grpo1_s$s
  python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter ../checkpoints/grpo_v1/checkpoint-$s \
    --split dev --out $out > $out.log 2>&1
  python eval_harness.py grade $out && python eval_harness.py summary $out > /dev/null
  python eval_harness.py compare runs/dev_3b_sft $out > /dev/null
  echo "done step $s"
done
echo GRPO1_DEV_DONE
