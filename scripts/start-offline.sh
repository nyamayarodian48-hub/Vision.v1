#!/usr/bin/env bash
# Runs Vision.AI entirely on this Mac with no internet: scanner on :8000 (this Mac only),
# site on :3000 (also reachable from phones on the same network).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
NODE_BIN="$ROOT/.tools/node-v22.14.0-darwin-arm64/bin"
[ -d "$NODE_BIN" ] && export PATH="$NODE_BIN:$PATH"
export NEXT_TELEMETRY_DISABLED=1 HF_HUB_OFFLINE=1 MELANATED_OFFLINE=1
PID_FILE=/tmp/vision-ai.pid
echo $$ > "$PID_FILE"

pids=()
cleanup() {
  for pid in "${pids[@]:-}"; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done
  [ "$(cat "$PID_FILE" 2>/dev/null)" = "$$" ] && rm -f "$PID_FILE"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cd "$ROOT/frontend"
STANDALONE=".next/standalone"
if [ ! -f "$STANDALONE/server.js" ] || [ -n "$(find app lib -newer "$STANDALONE/server.js" -print -quit)" ]; then
  echo "Building the site (one time)…"
  npx next build
fi
rm -rf "$STANDALONE/.next/static" "$STANDALONE/public"
cp -R .next/static "$STANDALONE/.next/static"
cp -R public "$STANDALONE/public"

cd "$ROOT/backend"
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level warning &
pids+=($!)

cd "$ROOT/frontend/$STANDALONE"
HOSTNAME=0.0.0.0 PORT=3000 API_URL=http://127.0.0.1:8000 node server.js >/dev/null &
pids+=($!)

echo "Starting scanner…"
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:3000/api/health >/dev/null 2>&1; then
    echo "Vision.AI is running at http://localhost:3000 (press Ctrl+C to stop)"
    LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
    [ -n "$LAN_IP" ] && echo "On an iPhone or iPad on the same Wi-Fi, open http://$LAN_IP:3000"
    open "http://localhost:3000" 2>/dev/null || true
    wait
    exit 0
  fi
  sleep 1
done
echo "Scanner did not start within 60 seconds." >&2
exit 1
