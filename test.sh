#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
curl -fsS http://127.0.0.1:18471/v1/models > logs/models.json
curl -fsS --max-time 180 http://127.0.0.1:18471/v1/chat/completions -H 'Content-Type: application/json' -d @request.json | tee logs/response.json
env/bin/python -c 'import json; d=json.load(open("logs/response.json")); assert d["model"]=="ByteDance/Ouro-1.4B" and d["choices"][0]["message"]["content"].strip() and d["usage"]["completion_tokens"]>0'
