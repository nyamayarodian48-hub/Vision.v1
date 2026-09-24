#!/usr/bin/env bash
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"
echo "Tunneling http://127.0.0.1:3000 (keep the Mac awake; API must be on :8000)."
echo "Use the printed https://….trycloudflare.com link. It changes each time this tunnel restarts."
exec cloudflared tunnel --url http://127.0.0.1:3000
