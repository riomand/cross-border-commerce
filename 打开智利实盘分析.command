#!/bin/zsh
set -e
cd -- "$(dirname -- "$0")"
export MELI_AGENT_PORT=8766
export MELI_QWEN_BASE_URL=http://127.0.0.1:8000/v1
export MELI_QWEN_MODEL=unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M
export PYTHONDONTWRITEBYTECODE=1
if /usr/bin/curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8766/api/health | /usr/bin/grep -q 'meli-agent-04'; then
  /usr/bin/open http://127.0.0.1:8766
else
  exec /usr/bin/env python3 agent.py --open
fi
