#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
W=${STAGE:?Set STAGE to the absolute staging directory}
export TMPDIR="$W" UV_CACHE_DIR="$W/cache"
(cd "$W/wheels" && sha256sum -c ../wheels.sha256) > logs/wheels-check.log
df -h . "$W"
test "$(df -B1 --output=avail . | tail -1)" -gt 17500000000
uv pip install --offline --no-index --find-links "$W/wheels" --python "$PWD/env/bin/python" -r requirements.txt
uv pip check --python "$PWD/env/bin/python"
uv pip freeze --python "$PWD/env/bin/python" > logs/freeze.txt
${CONDA_BASE:-/opt/anaconda3}/bin/conda list --explicit -p "$PWD/env" > logs/conda-explicit.txt
env/bin/python -c 'import torch,vllm,transformers;print(torch.__version__,torch.version.cuda,vllm.__version__,transformers.__version__)'
df -h . "$W"
