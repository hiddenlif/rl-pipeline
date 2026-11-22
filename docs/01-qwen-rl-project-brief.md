# The Qwen RL project: full brief

Built 2026-11-21 for Kalif Shear. One document covering what you are doing, why, what you need, what to install, where it runs, and the full mock project it is based on.

Status note: the project narrative in Part 6 is a MOCK, written for interview rehearsal, and its numbers are invented. The plan in Parts 1 to 5 is real: if you run it, you replace the mock numbers with your own results and the story becomes actual work. Until then, introduce the story with "for example" and keep it off the resume.

---

## Part 1: What you are doing

You are running one complete post-training experiment, end to end, on your own machine:

1. Take an open-source model, Qwen2.5-Instruct.
2. Teach it a document-triage task with supervised fine-tuning (SFT) on demonstrations you write.
3. Improve it further with reinforcement learning, GRPO with a verifiable reward (RLVR): a Python program you write scores every answer, no human and no reward model in the loop.
4. Inspect what the first RL run actually learned, including the shortcut it finds in your reward.
5. Fix the reward and the training data based on that inspection.
6. Rerun, and measure the change on held-out tasks with a paired comparison and a regression check.

The task the model learns: given a cell therapy batch record plus two SOP revisions, one current and one superseded, name the governing revision, cite the clause, and flag every value in the record that breaks the limits in that clause. The task is chosen because a program can check the answer against generated ground truth. That checkability is what makes the verifiable reward, and the whole RL stage, possible.

## Part 2: Objectives

**The gap this closes.** Your dossier already establishes the pieces separately: configuring fine-tuning jobs, evaluating checkpoints, refining data and settings, tuning reward and policy settings. What it does not establish is one story tying them together: which model, which RL method, what you changed after inspecting a run, and what improved on held-out tasks. This project produces that story with real artifacts behind it: data, training configs, a reward function, run logs, and an evaluation report.

**Learning objectives.** By the end you can speak from your own runs about:
- Why SFT comes before RL, and what each stage is for.
- How GRPO turns a scoring program into a training signal.
- How a reward gets hacked, what that looks like in traces, and how you price a shortcut out of the reward.
- How to prove a change helped: paired comparison on the same held-out items, discordant-task counts, a regression set of old passes.
- What pass@k and pass^k each measure and why a release decision wants the second one.

**Success criteria for the run itself.**
- Base model, SFT checkpoint, and both RL checkpoints all scored on the same untouched held-out set.
- The run 2 report shows pass rate, flag precision, and pass^4 beside run 1, with the paired flip counts (fixed versus newly broken).
- At least one failure family from run 1 is named, fixed, and shown reduced in run 2.
- Nothing in the final numbers comes from the development set you tuned against.

## Part 3: Where this runs, and why

**Where: your PC.** Alienware Aurora Gaming Desktop with an NVIDIA GeForce RTX 5060 Ti 16GB and 32GB DDR5 system memory. It runs there because the project needs a CUDA GPU for training and fast sampling, your Mac has no NVIDIA card, and owning the machine means the experiment loop costs nothing per hour and nothing leaves your desk.

**Why the plan is sized the way it is.** The card has 16 GB of video memory, and that one number shapes the whole plan:
- SFT on the 7B model runs locally with QLoRA: the base model loaded in 4-bit, small LoRA adapters trained on top. Comfortable fit.
- GRPO is the memory-hungry stage, because the trainer and a vLLM generation engine share the card. At 7B on 16 GB you would be squeezed into tiny sample groups and some runs would die on memory. So the RL learning loop runs locally on Qwen2.5-3B-Instruct, which fits with room to spare. The behavior you are studying, a policy farming a badly priced reward, is a property of the reward shape, not the model size, so the 3B run teaches the same lesson and produces the same story.
- Optional finish: rent an A100 for a few hours (roughly $1 to $2.50 per hour on RunPod or Lambda) and repeat the RL stage at 7B for final numbers. Optional, not required.

**Why WSL2.** The training stack (PyTorch, TRL, vLLM) is built Linux-first. vLLM in particular does not run natively on Windows in any way you want to depend on. Windows Subsystem for Linux 2 with Ubuntu gives you a real Linux environment on the same machine, and the NVIDIA driver on the Windows side passes the GPU through to it. Everything in Part 4 after the driver is installed inside WSL2.

## Part 4: What you need, including everything to install

### On the Windows side
1. **NVIDIA driver, current.** Latest Game Ready or Studio driver from NVIDIA. This is also the WSL2 GPU driver; do not install a separate Linux driver inside WSL.
2. **WSL2 with Ubuntu 24.04.** From an admin PowerShell: `wsl --install -d Ubuntu-24.04`, then reboot and set the Ubuntu user password when prompted.
3. **Storage:** about 60 GB free on the drive WSL lives on. Model weights: roughly 8 GB for the 7B in 4-bit plus cache, 7 GB for the 3B in full precision, plus datasets, checkpoints, and logs.
4. **Time:** setup about an hour. Each stage after that is sized in Part 5.

### Inside WSL2 / Ubuntu
System packages:
```
sudo apt update && sudo apt install -y python3.12 python3.12-venv python3-pip git git-lfs build-essential
```

Python environment (create a virtual environment named `qwen-rl` and install into it):
```
python3.12 -m venv ~/qwen-rl && source ~/qwen-rl/bin/activate
pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install transformers trl peft accelerate bitsandbytes datasets vllm huggingface_hub
pip install wandb tensorboard pandas numpy scipy
```

Why each piece:
- **PyTorch from the cu128 index.** The 5060 Ti is a Blackwell-generation card (compute capability 12.0). Only recent PyTorch builds with CUDA 12.8 or newer see it correctly. This is the single most common setup failure with this GPU: an older pinned PyTorch installs fine and then reports no compatible device.
- **transformers:** loads Qwen and tokenizes.
- **trl:** provides SFTTrainer and GRPOTrainer, the two trainers this project uses.
- **peft:** the LoRA adapters for QLoRA SFT and LoRA GRPO.
- **accelerate:** device placement and mixed precision for the trainers.
- **bitsandbytes:** the 4-bit loading that makes 7B SFT fit in 16 GB.
- **datasets:** dataset handling and splits.
- **vllm:** fast sampling inside GRPO. GRPOTrainer uses it in colocate mode on the same GPU.
- **huggingface_hub:** model downloads and your account login.
- **wandb (or tensorboard):** run logging. The reward curve and the loss curves are what you inspect between runs; do not run blind without one of these.
- **pandas, numpy, scipy:** your evaluation harness: paired comparisons, bootstrap intervals, McNemar's test.

### Accounts and downloads
- **Hugging Face account** (free) and a read token, used by `huggingface-cli login` inside WSL. Qwen2.5 models are Apache 2.0 and need no gated access approval.
- **Models:** `Qwen/Qwen2.5-7B-Instruct` for the SFT stage, `Qwen/Qwen2.5-3B-Instruct` for the local GRPO loop.
- **Weights & Biases account** (free tier) if you use wandb; tensorboard needs no account.

### Verify the install before anything else
```
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```
This must print `True` and the 5060 Ti's name. If it prints False, stop and fix the driver or the PyTorch build; every later step depends on this one.

### Money
Zero required spend. Everything above is free and local. The optional A100 rental for a 7B RL finish is the only paid item in the plan, and it is a few dollars.

## Part 5: The run plan, stage by stage

**Stage 0, data (half a day, CPU only).** Write the seeded generator: SOP families, each with a current and a superseded revision whose limits differ; batch records with values, some breaking the current limits. The generator holds the ground truth (governing revision, correct clause, true violations). Produce 1,800 training items, 200 development items, 300 held-out items, split by document family so no family crosses a split. Write 620 of the training items out as full demonstrations with short reasoning traces for SFT. Build in the date trap from the start: some records carry dates closer to the superseded revision while their product code binds them to the current one.

**Stage 1, baseline (one hour).** Score the untouched base models on the 300 held-out items with your evaluation harness. These are the numbers every later claim is measured against. Freeze the harness and the held-out set now; they do not change again.

**Stage 2, SFT (an evening).** QLoRA fine-tune Qwen2.5-7B-Instruct on the 620 demonstrations with SFTTrainer. Score the checkpoint on held-out. Expected job: format, citation habit, and the basic decision, learned well enough that RL can spend its effort on judgment.

**Stage 3, GRPO run 1 (a day, 3B).** Write the reward function: +1 for the correct governing revision, +1 per correctly flagged value, nothing charged for false flags. This pricing is deliberate; run 1 exists to show what it buys. GRPOTrainer, groups of 8 samples per item, temperature 0.9, LoRA adapters, vLLM colocate. Log everything.

**Stage 4, inspection (the real work, half a day).** Read 40 failed and 40 passed held-out traces. Count flags raised per record against true violations. Sort failures by their first consequential error. Run your grader against fixtures with known scores before blaming the model for any of it.

**Stage 5, the fix.** Reprice the reward (Part 6 has the exact change), add hard negatives around whatever trap your inspection found, adjust the sampling temperature if your groups are coming out all-wrong. Change nothing about the model, the starting checkpoint, the harness, or the held-out set.

**Stage 6, GRPO run 2 and the report (a day).** Rerun from the same starting point with the fixed reward and data. Score on held-out, then write the comparison properly: pass rate, flag precision, pass^4, the paired flip counts against run 1, and the regression check on items the SFT checkpoint already passed. This report is the deliverable the whole project exists to produce.

## Part 6: The mock project (the rehearsal story, numbers invented)

**Paragraph version.** "For example: I took Qwen2.5-7B-Instruct, an open model, and trained it to work a document-triage task: given a batch record and two SOP revisions, decide which revision governs and flag any value in the record that breaks the governing limit. I started with supervised fine-tuning on expert demonstrations, then ran GRPO with a verifiable reward, because the answer can be checked by a program: right revision, right flags, no invented values. The first RL run raised the training score while held-out performance barely moved, and reading the failures showed the policy had learned to flag almost everything, which farmed partial credit from the reward. I changed the reward so a false flag cost as much as a missed one, added hard negatives to training, and reran. On held-out tasks the fine-tuned model went from 54 percent to 71 percent passing, and pass^4, solving every one of four attempts, went from 31 to 52 percent, with no new failures on the cases the base model already passed."

**Run 1 results (invented).** Base model 41 percent on held-out. SFT: 54 percent. GRPO run 1: training reward climbing steadily, held-out only 57 percent, close enough to SFT that 300 items cannot settle whether it helped at all.

**Inspection findings (invented, and the heart of the story).**
1. Reward hacking. The policy flagged a median of 9 values per record against a true average of 2. The reward paid per correct flag and charged nothing for false ones, so over-flagging was free partial credit. Flag precision fell to about 1 in 5.
2. First consequential error. Most genuine failures died at step one: the superseded revision chosen because the record's date sat closer to its effective date. Everything downstream was correct reasoning from the wrong document.
3. One grader gap. A few failures were valid citations in a format the grader rejected. Fixtures with known scores proved it, and the grader was fixed before the model was blamed.

**The changes.** False flags cost the same as a missed flag gains; flagging past a stated ceiling zeroes the flag component of the reward. 240 hard negatives built on the date trap added to training, none to held-out. Training temperature lowered from 0.9 to 0.7, because at 0.9 the sample groups on hard items came out all-wrong and GRPO had no relative signal to learn from. Model, SFT starting checkpoint, harness, and held-out set unchanged.

**Run 2 results (invented).** Held-out passes 71 percent. Flag precision recovered from about 20 percent to 78 percent, which is the figure that shows the reward fix did the work rather than the extra training. pass^4 from 31 to 52 percent. Paired against run 1 on the same 300 items: 61 tasks flipped to pass, 10 flipped to fail. Regression check: 116 of the 120 items the SFT checkpoint already passed still pass, and the 4 losses sit in one document family, which becomes the next investigation. Cost noted beside the gain: run 2 took about 1.4 times run 1's compute per item because of the added hard negatives.

**Next step inside the story.** Build a second hard-negative family around unit conversions, limits stated in different units across revisions, since the date trap is handled and unit slips are rising as a share of the remaining failures. And the honest limit: if the precision gain does not survive a fresh held-out set from new document families, treat run 2 as fitted to your own hard negatives and go back to the data instead of tuning the reward again.

**Follow-ups this story survives.**
- Why GRPO and not a reward model? The task has a programmatic check, so RLVR removes the judge-validation problem; the validation budget goes to the grader instead.
- How did you know the fine-tune helped? Same held-out items, paired comparison, discordant tasks counted, plus the regression set. Not two independent percentages from different runs.
- What was the reward hacking, exactly? Over-flagging for free partial credit. The fix was pricing the false flag, not a sterner prompt.
- Why that model size? Iteration speed. The research question is reward design, and a small model runs the full loop, inspect, change, rerun, inside a day.

## Part 7: Deliverables checklist

- [ ] Generator script with seeds, and the three data splits, family-disjoint
- [ ] Reward function as its own file, versioned between run 1 and run 2
- [ ] Evaluation harness, frozen after Stage 1, with grader fixtures
- [ ] Training configs for SFT and both GRPO runs
- [ ] Run logs (wandb or tensorboard) for every stage
- [ ] Trace sample you actually read: 40 failures, 40 passes, with your notes
- [ ] Final comparison report: pass rate, flag precision, pass^4, paired flips, regression check
- [ ] One-page write-up of the failure family you fixed and the one you would attack next

## Part 8: Troubleshooting, the short list

- **PyTorch says no CUDA device.** Wrong PyTorch build or stale driver. Reinstall PyTorch from the cu128 index and update the Windows NVIDIA driver; remember the driver lives on the Windows side, not inside WSL.
- **Out of memory during GRPO.** Lower the sample group from 8 to 4, shorten the maximum completion length, reduce vLLM's GPU memory share in the GRPO config, or drop to the 3B if you were attempting 7B.
- **All sample groups score identically.** GRPO gets no signal. Usually the items are too hard at the current temperature or the model cannot yet produce the format; go back to SFT quality before touching RL settings.
- **Training reward rises, held-out does not.** You are looking at a hacked or overfit reward. Read traces and count what the reward pays for, exactly as Stage 4 says.
- **bitsandbytes errors on Windows.** It is running outside WSL. Everything Python happens inside Ubuntu.
