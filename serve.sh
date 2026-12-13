#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source ${CONDA_BASE:-/opt/anaconda3}/etc/profile.d/conda.sh
conda activate "$PWD/env"
export HF_HOME="$PWD/hf" HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1 XDG_CACHE_HOME="$PWD/cache"
export CUDA_DEVICE_ORDER=PCI_BUS_ID
gpu=${1:-0}
[[ "$gpu" =~ ^[01]$ ]]
nvidia-smi -i "$gpu"
test -z "$(nvidia-smi -i "$gpu" --query-compute-apps=pid --format=csv,noheader)"
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 200
export CUDA_VISIBLE_DEVICES="$gpu"
exec vllm serve "$PWD/model" --served-model-name ByteDance/Ouro-1.4B --trust-remote-code --host 127.0.0.1 --port 18471 --max-model-len 2048 --max-num-seqs 2 --gpu-memory-utilization 0.45 --enforce-eager
