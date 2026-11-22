#!/usr/bin/env bash
# Stage 2: train both SFT adapters, then score each on dev with the frozen harness.
# Held-out scoring is a separate step, run only after the dev results are read.
set -euo pipefail
source ~/qwen-rl/bin/activate
export HF_HUB_OFFLINE=1
cd ~/rl-pipeline
python p1_rl/train_sft.py --config p1_rl/configs/sft_3b.yaml 2>&1 | tee p1_rl/runs/train_sft_3b.log
python p1_rl/train_sft.py --config p1_rl/configs/sft_7b.yaml 2>&1 | tee p1_rl/runs/train_sft_7b.log
cd p1_rl
python eval_harness.py generate --model Qwen/Qwen2.5-3B-Instruct --adapter ../checkpoints/sft_3b \
  --split dev --out runs/dev_3b_sft 2>&1 | tee runs/dev_3b_sft.log
python eval_harness.py grade runs/dev_3b_sft && python eval_harness.py summary runs/dev_3b_sft > /dev/null
python eval_harness.py generate --model Qwen/Qwen2.5-7B-Instruct --adapter ../checkpoints/sft_7b \
  --quantization bitsandbytes --split dev --out runs/dev_7b_sft_nf4 2>&1 | tee runs/dev_7b_sft_nf4.log
python eval_harness.py grade runs/dev_7b_sft_nf4 && python eval_harness.py summary runs/dev_7b_sft_nf4 > /dev/null
python eval_harness.py compare runs/dev_3b_base runs/dev_3b_sft > /dev/null
python eval_harness.py compare runs/dev_7b_base_nf4 runs/dev_7b_sft_nf4 > /dev/null
echo STAGE2_DEV_DONE
