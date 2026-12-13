#!/bin/bash
# Install Stulua on this machine and enable the systemd services, so Roblox
# Studio starts by itself and comes back if it crashes.
#
# Usage: sudo bash install.sh
# Runs the services as the user who called sudo (SUDO_USER).
set -eu

if [ "$(id -u)" -ne 0 ]; then
  echo "Run as root: sudo bash install.sh" >&2
  exit 1
fi

PROJECT_DIR=$(cd "$(dirname "$0")" && pwd)
PYTHON_BIN=$(command -v python3)
if [ -z "$PYTHON_BIN" ]; then
  echo "python3 not found" >&2
  exit 1
fi
SERVICE_USER="${SUDO_USER:-root}"
SERVICE_HOME=$(getent passwd "$SERVICE_USER" | cut -d: -f6)
if [ -z "$SERVICE_HOME" ]; then
  echo "User without HOME: $SERVICE_USER" >&2
  exit 1
fi
if [ "$SERVICE_USER" = "root" ]; then
  echo "Warning: SUDO_USER missing; services will run as root." >&2
fi

if command -v runuser >/dev/null 2>&1; then
  as_user() {
    runuser -u "$SERVICE_USER" -- env HOME="$SERVICE_HOME" "$@"
  }
elif command -v sudo >/dev/null 2>&1; then
  as_user() {
    sudo -u "$SERVICE_USER" -H "$@"
  }
else
  echo "runuser or sudo is required to run as $SERVICE_USER" >&2
  exit 1
fi

chmod +x "$PROJECT_DIR"/stulua.py "$PROJECT_DIR"/stulua_sessions.py \
  "$PROJECT_DIR"/stulua_files.py "$PROJECT_DIR"/stulua_web.sh \
  "$PROJECT_DIR"/docker-entrypoint.sh

echo "1/4 Host dependencies (apt, as root)..."
python3 "$PROJECT_DIR/stulua.py" deps

echo "2/4 Vinegar + config as $SERVICE_USER..."
if ! as_user "$PYTHON_BIN" "$PROJECT_DIR/stulua.py" install; then
  echo "Warning: Vinegar install failed; services will retry." >&2
fi

echo "3/4 systemd services..."
render() {
  local src=$1 dest
  dest="/etc/systemd/system/$(basename "$src")"
  sed -e "s|@USER@|$SERVICE_USER|g" \
      -e "s|@HOME@|$SERVICE_HOME|g" \
      -e "s|@PROJECT@|$PROJECT_DIR|g" \
      -e "s|@PYTHON@|$PYTHON_BIN|g" "$src" > "$dest"
  chmod 644 "$dest"
}
for unit in "$PROJECT_DIR"/systemd/*.service; do
  render "$unit"
done
systemctl daemon-reload
systemctl enable --now stulua.service stulua-web.service stulua-files.service

echo "4/4 Status:"
as_user "$PYTHON_BIN" "$PROJECT_DIR/stulua.py" status || true
echo "Screen:  http://127.0.0.1:6080/vnc.html (password in ~/.local/share/stulua/web-password.txt)"
echo "Logs:    journalctl -u stulua -f"
