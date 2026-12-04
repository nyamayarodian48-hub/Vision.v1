#!/usr/bin/env bash
# Builds Vision.AI.app: double-click to start the offline scanner and site, quit to stop them.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST_DIR=/Applications
[ -w "$DEST_DIR" ] || DEST_DIR="$HOME/Applications"
mkdir -p "$DEST_DIR"
APP="$DEST_DIR/Vision.AI.app"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

cat > "$WORK/main.applescript" <<EOF
property projectDir : "$ROOT"
property pageURL : "http://localhost:3000"

on serverUp()
	return (do shell script "curl -fsS -m 2 http://127.0.0.1:3000/api/health >/dev/null 2>&1 && echo yes || echo no") is "yes"
end serverUp

on openPage()
	do shell script "open " & quoted form of pageURL
end openPage

on run
	if serverUp() then
		openPage()
	else
		do shell script "cd " & quoted form of projectDir & "; nohup ./scripts/start-offline.sh > \$HOME/Library/Logs/Vision.AI.log 2>&1 < /dev/null &"
	end if
end run

on reopen
	openPage()
end reopen

on quit
	do shell script "[ -f /tmp/vision-ai.pid ] && kill -TERM \$(cat /tmp/vision-ai.pid) 2>/dev/null; exit 0"
	continue quit
end quit
EOF

rm -rf "$APP"
osacompile -s -o "$APP" "$WORK/main.applescript"

ICONSET="$WORK/Vision.iconset"
mkdir -p "$ICONSET"
SRC="$ROOT/frontend/public/icons/icon-512.png"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" "$SRC" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
  double=$((size * 2))
  [ "$double" -le 512 ] && sips -z "$double" "$double" "$SRC" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/applet.icns"
rm -f "$APP/Contents/Resources/Assets.car"
/usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier com.visionai.launcher" "$APP/Contents/Info.plist" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string com.visionai.launcher" "$APP/Contents/Info.plist"
codesign --force --deep -s - "$APP" >/dev/null 2>&1 || true
touch "$APP"

echo "Built $APP"
echo "Open it from Applications or Spotlight, then drag it to the Dock to keep it there."
