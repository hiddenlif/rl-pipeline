#!/usr/bin/env bash
# Enforces RUN2_PLAN.md section 3 while run 2 trains: if a stop limit is hit, interrupt the trainer.
# Run beside run_grpo_v2.sh in its own tmux session. Writes runs/grpo_v2.stopped if it had to act.
cd ~/rl-pipeline/p1_rl
R=../checkpoints/grpo_v2/rollouts.jsonl
while [ ! -f runs/grpo_v2.exit ]; do
  if [ -s "$R" ]; then
    python3 tools/watch_run.py "$R" > runs/grpo_v2.watch 2>&1
    if [ $? -eq 3 ]; then
      { date; grep STOP runs/grpo_v2.watch; } > runs/grpo_v2.stopped
      pkill -INT -f 'train_grpo.py --config p1_rl/configs/grpo_v2.yaml'
      exit 3
    fi
  fi
  sleep 60
done
