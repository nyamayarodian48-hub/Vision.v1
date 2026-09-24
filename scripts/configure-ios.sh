#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
URL="${1:-}"

if [[ -z "${URL}" ]]; then
  echo "Usage: ./scripts/configure-ios.sh https://your-tunnel.trycloudflare.com" >&2
  exit 1
fi

URL="${URL%/}"
if [[ ! "${URL}" =~ ^https://[A-Za-z0-9-]+\.trycloudflare\.com$ ]]; then
  echo "Use the HTTPS trycloudflare.com URL printed by ./scripts/tunnel.sh." >&2
  exit 1
fi

echo "Syncing the iOS app to ${URL}"
CAPACITOR_SERVER_URL="${URL}" npm --prefix "${ROOT}/frontend" run ios:sync

PROJECT="${ROOT}/frontend/ios/App/App.xcodeproj"
echo "Opening ${PROJECT}"
open "${PROJECT}"
