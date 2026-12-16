#!/usr/bin/env bash
# GRPO run 2: score every saved checkpoint and the final adapter on dev with the frozen harness, paired
# against the SFT 3B start. Held-out is a separate step. Safe to rerun: finished steps are skipped.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
cd ~/rl-pipeline/p1_rl
for s in 50 100 150 200 250 300 350 400 450 500 510; do
  out=runs/dev_3b_grpo2_s$s
  [ -e "$out/compare_vs_dev_3b_sft.json" ] && { echo "already done step $s"; continue; }
  adapter=../checkpoints/grpo_v2/checkpoint-$s
  [ "$s" = 510 ] && adapter=../checkpoints/grpo_v2
  python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter "$adapter" \
    --split dev --out "$out" > "$out.log" 2>&1
  python eval_harness.py grade "$out" && python eval_harness.py summary "$out" > /dev/null
  python eval_harness.py compare runs/dev_3b_sft "$out" > /dev/null
  echo "done step $s"
done
echo GRPO2_DEV_DONE
