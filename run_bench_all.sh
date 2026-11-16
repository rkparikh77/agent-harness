#!/bin/sh
# Reproduces the README table. Needs a local OpenAI-compatible server:
#   python -m mlx_lm server --port 8080 --chat-template-args '{"reasoning_effort":"low"}'
PY=${PYTHON:-python}
URL=${BASE_URL:-http://localhost:8080/v1}
$PY bench.py --quiet --base-url $URL --model mlx-community/gpt-oss-20b-MXFP4-Q8 --tag gpt-oss-20b
$PY bench.py --quiet --base-url $URL --model mlx-community/gpt-oss-20b-MXFP4-Q8 --tag gpt-oss-20b-verify --verify
$PY bench.py --quiet --base-url $URL --model mlx-community/Qwen3-14B-4bit --tag qwen3-14b-verify-norepair --verify --no-think --no-repair
$PY bench.py --quiet --base-url $URL --model mlx-community/Qwen3-14B-4bit --tag qwen3-14b-verify --verify --no-think
$PY bench.py --quiet --base-url $URL --model Qwen/Qwen3-0.6B --tag qwen3-0.6b-verify --verify --no-think
