#!/usr/bin/env bash
set -euo pipefail
export PATH="${HOME}/.fly/bin:${PATH}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_APP="${FLY_API_APP:-vision-v1-api}"
WEB_APP="${FLY_WEB_APP:-vision-v1-web}"
REGION="${FLY_REGION:-ams}"

if ! flyctl auth whoami >/dev/null 2>&1; then
  echo "Not logged in. Run: flyctl auth login"
  echo "Or set FLY_API_TOKEN."
  exit 1
fi

TOKEN="${MELANATED_PUSH_TOKEN:-}"
if [[ -z "$TOKEN" ]]; then
  TOKEN="$(openssl rand -hex 24)"
  echo "Generated MELANATED_PUSH_TOKEN (also set as a Fly secret). Save it to notify devices later."
  echo "$TOKEN"
fi

flyctl apps list --json 2>/dev/null | grep -q "\"Name\":\"${API_APP}\"" || flyctl apps create "$API_APP"
flyctl apps list --json 2>/dev/null | grep -q "\"Name\":\"${WEB_APP}\"" || flyctl apps create "$WEB_APP"

flyctl secrets set "MELANATED_PUSH_TOKEN=${TOKEN}" "MELANATED_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,https://${WEB_APP}.fly.dev" -a "$API_APP"
flyctl secrets set API_URL=https://vision-v1-api.fly.dev -a vision-v1-web

(cd "$ROOT/backend" && flyctl deploy --ha=false --region "$REGION")
(cd "$ROOT/frontend" && flyctl deploy --ha=false --region "$REGION")

echo "Web: https://${WEB_APP}.fly.dev"
echo "API health: https://${API_APP}.fly.dev/health"
echo "Notify: PYTHONPATH=. python scripts/notify_update.py --api https://${API_APP}.fly.dev/v1/push/broadcast --token \$MELANATED_PUSH_TOKEN --body 'New update'"
