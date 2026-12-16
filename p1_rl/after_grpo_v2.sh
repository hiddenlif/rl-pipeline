#!/usr/bin/env bash
# Waits for run 2 to end, then scores it: dev checkpoints first, then the final adapter once on held-out.
# Does nothing past dev if training failed or a stop limit was hit (RUN2_PLAN.md section 3).
cd ~/rl-pipeline/p1_rl
while [ ! -f runs/grpo_v2.exit ]; do sleep 30; done
if [ "$(cat runs/grpo_v2.exit)" != 0 ] || [ -f runs/grpo_v2.stopped ]; then
  echo "run 2 did not finish cleanly; nothing scored" > runs/grpo2_eval.out; echo 1 > runs/grpo2_eval.exit; exit 1
fi
{ bash run_grpo_v2_dev.sh && bash run_grpo_v2_heldout.sh; } > runs/grpo2_eval.out 2>&1
echo $? > runs/grpo2_eval.exit
