# Complete setup and materials list: everything to install, download, create, and verify

Companion to 00-HANDOFF.md. This is the exhaustive list for both projects. If an item is not on this list, the projects do not need it. Optional items are marked optional and say what they buy.

---

## A. Hardware

Already owned, nothing to buy:
- Alienware Aurora Gaming Desktop, NVIDIA GeForce RTX 5060 Ti 16GB, 32GB DDR5 system memory.
- The display, keyboard, and network connection it already has. Model downloads total roughly 25 GB; a wired connection makes that painless but is not required.

Optional:
- An external drive or a second internal drive with 100 GB free, if the main drive is tight. WSL2 stores its Linux disk as one growing file on the Windows side; it needs room before the projects need anything else.

## B. Windows-side installs (in this order)

1. **Windows Update, fully current.** WSL2 features depend on it.
2. **NVIDIA driver, latest**, from nvidia.com/drivers (Game Ready or Studio, either works). This single driver serves Windows gaming and passes the GPU into WSL2. Do not install a Linux NVIDIA driver inside WSL later; that breaks the passthrough.
3. **WSL2 with Ubuntu 24.04.** Admin PowerShell: `wsl --install -d Ubuntu-24.04`. Reboot when told. On first Ubuntu launch, set the Linux username and password and write the password down; sudo inside WSL needs it.
4. **Windows Terminal** (usually installed with WSL; get it from the Microsoft Store if missing). You will live in it.
5. **Visual Studio Code with the WSL extension** (Microsoft, "WSL" extension ID ms-vscode-remote.remote-wsl). Optional but strongly recommended: it edits files inside Ubuntu from a Windows window, which removes a whole class of line-ending and path mistakes.
6. **Git for Windows.** Optional. All project git work happens inside Ubuntu; install this only if you also want git in PowerShell.

## C. WSL2 configuration (do once, before installing anything inside)

Create or edit `C:\Users\<your Windows user>\.wslconfig`:
```
[wsl2]
memory=24GB
processors=8
swap=8GB
```
Then `wsl --shutdown` in PowerShell and relaunch Ubuntu. Why: WSL2 defaults to half your system memory. Training plus vLLM plus Docker want more; 24 GB leaves Windows 8 GB to stay responsive. Do not give WSL all 32 GB.

Disk check inside Ubuntu: `df -h /` must show at least 60 GB free. If not, free space on the Windows drive first; the WSL disk file grows into it.

## D. Ubuntu system packages (inside WSL)

```
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.12 python3.12-venv python3-pip git git-lfs build-essential curl wget unzip tmux htop nvtop
```
What the less obvious ones are for:
- **tmux:** training runs outlive terminal windows. Every long run happens inside a tmux session so closing a window or a Windows hiccup cannot kill a six-hour job. This is not optional in practice.
- **nvtop:** watch GPU memory live during GRPO. The 16 GB ceiling is the project's main constraint; nvtop is how you see it coming.
- **git-lfs:** model-adjacent large files if you version checkpoints in git.
- **build-essential:** a few Python packages compile small native pieces on install.

Explicitly do NOT install: a CUDA toolkit from apt or NVIDIA's site. PyTorch ships its own CUDA runtime in the wheel. A system CUDA install adds nothing and creates version conflicts.

## E. Docker (inside WSL, for Project 2)

```
sudo apt install -y docker.io
sudo usermod -aG docker $USER
sudo service docker start
```
Log out of Ubuntu and back in so the group change applies. Verify: `docker run --rm hello-world` prints its success message. To have Docker start with WSL each time, add `service docker start` to your `~/.bashrc`, or enable systemd in `/etc/wsl.conf` with `systemd=true` under a `[boot]` section and run `sudo systemctl enable docker`. Either route works; pick one and note which you picked in the project log.

## F. Python environment (inside WSL)

One virtual environment serves both projects:
```
python3.12 -m venv ~/qwen-rl
source ~/qwen-rl/bin/activate
pip install --upgrade pip
```

Install in this order (order matters for the PyTorch index):
```
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install transformers trl peft accelerate bitsandbytes datasets vllm
pip install docker sqlalchemy
pip install huggingface_hub wandb tensorboard pandas numpy scipy einops
```

Complete package list, with the job each one does:
- **torch, torchvision** (CUDA 12.8 build): the training engine. The cu128 build is mandatory for the Blackwell card.
- **transformers:** Qwen model and tokenizer loading.
- **trl:** SFTTrainer and GRPOTrainer.
- **peft:** LoRA adapters (QLoRA SFT, LoRA GRPO).
- **accelerate:** device placement, mixed precision.
- **bitsandbytes:** 4-bit model loading that makes 7B fit 16 GB.
- **datasets:** split handling and JSONL loading.
- **vllm:** fast sampling inside GRPO, colocate mode.
- **docker** (Python SDK): Project 2 launches and reaps worker containers with it.
- **sqlalchemy:** the attempt ledger over SQLite (SQLite itself ships with Python).
- **huggingface_hub:** model downloads and login.
- **wandb:** run logging with a web dashboard. Optional if you use tensorboard; use one of them, not neither.
- **tensorboard:** local run logging, no account needed.
- **pandas, numpy, scipy:** the evaluation harness math: paired comparisons, bootstrap intervals, McNemar's test.
- **einops:** a quiet dependency several model utilities expect; installing it now prevents a mid-run import error.

Optional:
- **flash-attn:** faster attention. Wheels for the cu128/Blackwell combination can be finicky to match; skip it on the first pass. The projects are sized to succeed without it. Revisit only if a run is clearly attention-bound.

## G. Accounts (all free)

1. **Hugging Face** (huggingface.co): needed for model downloads. Create the account, then a read token under Settings, Access Tokens. Inside WSL: `huggingface-cli login` and paste the token. Qwen2.5 models are Apache 2.0 with no gated-access approval, so the token is for download convenience and rate limits, not permission.
2. **Weights & Biases** (wandb.ai): only if you chose wandb for logging. `wandb login` inside WSL with the key from your account settings.
3. **RunPod or Lambda account:** only for the optional rented A100 finish. Do not create it until you decide to do that stage; there is nothing to set up in advance.

## H. Downloads (complete list)

From Hugging Face, pulled automatically by the training scripts or by `huggingface-cli download`:
- `Qwen/Qwen2.5-7B-Instruct` — weights plus tokenizer and configs, roughly 15 GB in full precision on disk (loaded in 4-bit at run time).
- `Qwen/Qwen2.5-3B-Instruct` — roughly 7 GB on disk.
- Nothing else. No external dataset is downloaded for either project; all task data is generated locally by your own generator, which is what keeps the ground truth clean and the held-out set honest.

Disk budget, total: about 60 GB. Models 22 GB, WSL system and Python stack about 15 GB, Docker images about 5 GB, checkpoints and logs the rest. Checkpoints grow during runs; prune old adapter checkpoints as you go.

## I. Files you create (the authored pieces, all of them)

Project 1:
- `generate_data.py` — the seeded SOP and batch-record generator with ground truth.
- `splits/` — train, development, held-out JSONL, family-disjoint.
- `demonstrations.jsonl` — the 620 SFT demonstrations.
- `reward.py` — the verifiable reward and grader, versioned (v1, v2).
- `eval_harness.py` — frozen scoring: pass rate, flag precision, pass@k and pass^k, paired comparison, bootstrap intervals.
- `fixtures/` — grader test outputs with known correct scores.
- `sft_config.yaml`, `grpo_config_v1.yaml`, `grpo_config_v2.yaml` — training settings, frozen per run.
- `train_sft.py`, `train_grpo.py` — the two training entry points.
- `inspect_traces.py` plus your reading notes — the Stage 4 inspection record.
- `report_run_comparison.md` — the final comparison report.

Project 2:
- `spec.py` — the episode spec schema and its hashing.
- `ledger.py` plus `ledger.db` — schema, attempt states, idempotent score writes.
- `worker.py` — single-episode container execution.
- `pool.py` — concurrency, timeouts, worker lifecycle.
- `grader_service.py` — offline scoring of finished attempts.
- `export.py` — trainer-ready JSONL and the run report, read from the ledger only.
- `failure_injection_tests.py` — kill, timeout, and grader-crash tests.
- `report_scale_run.md` — the 200-episode run report.

Shared:
- `PROJECT-LOG.md` — one running log for both projects: dates, commands that mattered, decisions, and where each artifact lives. This log is what turns finished work into a story you can tell accurately.

## J. Verification gates (each must pass before the next stage starts)

1. `nvidia-smi` inside WSL shows the RTX 5060 Ti and a driver version. If it errors, the Windows driver is the fix.
2. `python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"` prints True and the card name.
3. `docker run --rm hello-world` succeeds (before Project 2 work).
4. A one-item smoke episode: generate one task, run the base model on it, score it with reward v1, and see the score land in the ledger (Project 2) or the harness output (Project 1). Every stage after this is scale and rigor, not new plumbing.
5. Before any training run longer than ten minutes: it is running inside tmux, wandb or tensorboard is logging, and nvtop shows the memory you expected.

## K. Time and money budget

- Setup (Parts B to H): about 2 hours, most of it downloads.
- Project 1: roughly 4 to 6 working sessions, sized in its brief.
- Project 2: roughly 4 to 6 working sessions, sized in its brief.
- Money: $0 required. Optional A100 rental for a 7B RL finish: a few dollars at roughly $1 to $2.50 per hour. Optional wandb and Hugging Face tiers are not needed; free tiers cover everything here.
