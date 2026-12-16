#!/usr/bin/env bash
# Start a vLLM OpenAI-compatible server on localhost for the episode containers (network_mode=host).
#
#   serve_model.sh MODEL [--port 8000] [--served-name NAME] [--lora NAME=PATH] [--quantization bitsandbytes]
#
#   base 3B:   serve_model.sh Qwen/Qwen2.5-3B-Instruct
#   3B + LoRA: serve_model.sh Qwen/Qwen2.5-3B-Instruct --lora sft=/path/to/adapter
#   7B (NF4):  serve_model.sh Qwen/Qwen2.5-7B-Instruct --quantization bitsandbytes
#
# --generation-config vllm: do NOT apply the model repo generation_config.json (Qwen ships
# repetition_penalty=1.05, top_k=20, top_p=0.8) as server-side defaults. The offline LLM.chat path in the
# frozen harness builds SamplingParams explicitly and never sees them; without this flag greedy server
# output differs from the harness from the first tokens on (found in the first smoke run).
#
# --no-prefix-cache: turn off vLLM's reuse of earlier prompts. Needed for scale_run.py bench, which runs the same
# items twice: with the cache on, the second run (concurrency 4) would be sped up by the first.
#
# Runs in the foreground (exec), so start it in tmux or with nohup. The model is looked up in the local HF
# cache only (HF_HUB_OFFLINE=1 unless you override it). The served model name defaults to MODEL; with
# --lora, the request's "model" field selects the adapter by NAME.
set -euo pipefail

MODEL="${1:?usage: serve_model.sh MODEL [--port N] [--served-name NAME] [--lora NAME=PATH] [--quantization Q] [--no-prefix-cache]}"
shift
PORT=8000
SERVED=""
LORA=""
QUANT=""
NOCACHE=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) PORT="$2"; shift 2 ;;
    --served-name) SERVED="$2"; shift 2 ;;
    --lora) LORA="$2"; shift 2 ;;
    --quantization) QUANT="$2"; shift 2 ;;
    --no-prefix-cache) NOCACHE=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

source "$HOME/qwen-rl/bin/activate"
# No nvcc on this machine: FlashInfer's sampler JIT-compiles a kernel, so use vLLM's PyTorch sampler
# (same setting the frozen eval harness uses).
export VLLM_USE_FLASHINFER_SAMPLER=0
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"

ARGS=(serve "$MODEL" --host 127.0.0.1 --port "$PORT" --max-model-len 4096
      --gpu-memory-utilization 0.85 --seed 1234 --served-model-name "${SERVED:-$MODEL}"
      --generation-config vllm)
[[ -n "$NOCACHE" ]] && ARGS+=(--no-enable-prefix-caching)
[[ -n "$QUANT" ]] && ARGS+=(--quantization "$QUANT")
if [[ -n "$LORA" ]]; then
  ARGS+=(--enable-lora --lora-modules "$LORA" --max-lora-rank 16)
fi
echo "serve_model.sh: vllm ${ARGS[*]}" >&2
exec vllm "${ARGS[@]}"
