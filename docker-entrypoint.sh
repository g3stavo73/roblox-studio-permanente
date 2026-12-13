#!/bin/bash
# Start the Stulua supervisor, project files and browser display (local
# noVNC). Everything listens only on 127.0.0.1.
set -eu
umask 077
mkdir -p /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix 2>/dev/null || true
DISPLAY_NUM="${STULUA_DISPLAY:-:99}"
DISPLAY_BASE="${DISPLAY_NUM%%.*}"
rm -f "/tmp/.X11-unix/X${DISPLAY_BASE#:}" "/tmp/.X${DISPLAY_BASE#:}-lock" \
  2>/dev/null || true

CONFIG_ARGS=()
if [ -n "${STULUA_TIMEZONE:-}" ]; then
  CONFIG_ARGS+=(--timezone "$STULUA_TIMEZONE")
fi
if [ -n "${STULUA_LANGUAGE:-}" ]; then
  CONFIG_ARGS+=(--language "$STULUA_LANGUAGE")
fi
if [ "${#CONFIG_ARGS[@]}" -gt 0 ]; then
  python3 /app/stulua.py config "${CONFIG_ARGS[@]}" \
    || echo "warning: could not save personalization settings" >&2
fi

python3 /app/stulua.py install \
  || echo "warning: Vinegar install failed; the supervisor will retry" >&2

FILES_PID=""
STULUA_PID=""
WEB_PID=""

# shellcheck disable=SC2329  # called indirectly by trap
cleanup() {
  for pid in "$FILES_PID" "$STULUA_PID" "$WEB_PID"; do
    if [ -n "$pid" ]; then
      kill "$pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT INT TERM

python3 /app/stulua_files.py &
FILES_PID=$!
python3 /app/stulua.py run &
STULUA_PID=$!
/app/stulua_web.sh &
WEB_PID=$!

status=0
wait -n || status=$?
exit "$status"
