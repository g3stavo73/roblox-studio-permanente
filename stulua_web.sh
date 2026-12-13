#!/bin/bash
# Stulua in the browser: x11vnc on virtual display :99 + noVNC/websockify.
# Listens ONLY on localhost. External exposure requires an HTTPS tunnel plus
# authentication in front (see docs/browser-access.md). The VNC password is
# generated once and stored with mode 600 outside the repository.
set -eu
umask 077

STATE="$HOME/.local/share/stulua"
mkdir -p "$STATE"
chmod 700 "$STATE"

DISPLAY_NUM="${STULUA_DISPLAY:-:99}"
VNC_PORT="${STULUA_VNC_PORT:-5999}"
WEB_PORT="${STULUA_WEB_PORT:-6080}"
WEB_BIND="${STULUA_WEB_BIND:-127.0.0.1}"
NOVNC_WEB="${NOVNC_WEB:-/usr/share/novnc}"

command -v x11vnc >/dev/null || { echo "x11vnc missing" >&2; exit 1; }
command -v websockify >/dev/null || { echo "websockify missing" >&2; exit 1; }

PASS_FILE="$STATE/vncpass"
if [ ! -f "$PASS_FILE" ]; then
  PASS=$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20)
  x11vnc -storepasswd "$PASS" "$PASS_FILE" >/dev/null 2>&1
  printf '%s' "$PASS" > "$STATE/web-password.txt"
  chmod 600 "$PASS_FILE" "$STATE/web-password.txt"
  echo "VNC password generated at $STATE/web-password.txt" >&2
fi

# Wait for the supervisor virtual display (up to 3 minutes).
DISPLAY_BASE="${DISPLAY_NUM%%.*}"
SOCK="/tmp/.X11-unix/X${DISPLAY_BASE#:}"
READY=0
for _ in $(seq 1 90); do
  if [ -S "$SOCK" ] && timeout 1 python3 -c \
      'import socket, sys; socket.socket(socket.AF_UNIX).connect(sys.argv[1])' \
      "$SOCK" 2>/dev/null; then
    READY=1
    break
  fi
  sleep 2
done
if [ "$READY" -ne 1 ]; then
  echo "virtual display $DISPLAY_NUM did not appear or did not respond ($SOCK)" >&2
  exit 1
fi

x11vnc -display "$DISPLAY_NUM" -localhost -rfbport "$VNC_PORT" \
  -rfbauth "$PASS_FILE" -forever -shared -noxdamage \
  -o "$STATE/x11vnc.log" &
VNC_PID=$!
websockify --web="$NOVNC_WEB" "${WEB_BIND}:${WEB_PORT}" \
  "127.0.0.1:${VNC_PORT}" &
WEB_PID=$!

cleanup() {
  kill "$VNC_PID" "$WEB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
wait -n
