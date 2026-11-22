#!/usr/bin/env bash
# Stage 2 held-out scoring of both SFT adapters with the frozen harness, then paired comparisons vs the Stage 1 baselines.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1
cd ~/rl-pipeline/p1_rl
python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter ../checkpoints/sft_3b \
  --split heldout --out runs/heldout_3b_sft 2>&1 | tee runs/heldout_3b_sft.log
python eval_harness.py grade runs/heldout_3b_sft && python eval_harness.py summary runs/heldout_3b_sft > /dev/null
python eval_harness.py generate --model Qwen/Qwen2.5-7B-Instruct --adapter ../checkpoints/sft_7b \
  --quantization bitsandbytes --split heldout --out runs/heldout_7b_sft_nf4 2>&1 | tee runs/heldout_7b_sft_nf4.log
python eval_harness.py grade runs/heldout_7b_sft_nf4 && python eval_harness.py summary runs/heldout_7b_sft_nf4 > /dev/null
python eval_harness.py compare runs/heldout_3b_base runs/heldout_3b_sft > /dev/null
python eval_harness.py compare runs/heldout_7b_base_nf4 runs/heldout_7b_sft_nf4 > /dev/null
echo STAGE2_HELDOUT_DONE
