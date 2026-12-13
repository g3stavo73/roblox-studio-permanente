#!/bin/bash
# Studio no navegador (MVP): x11vnc na tela virtual :99 + noVNC/websockify.
# Escuta SOMENTE em localhost. Exposicao externa exige tunel HTTPS +
# autenticacao na frente (ver docs/acesso-navegador.md). A senha VNC e
# gerada uma vez e guardada com permissao 600 fora do repositorio.
set -eu
umask 077

STATE="$HOME/.local/share/studio-permanente"
mkdir -p "$STATE"
chmod 700 "$STATE"

DISPLAY_NUM="${STUDIO_DISPLAY:-:99}"
VNC_PORT="${STUDIO_VNC_PORT:-5999}"
WEB_PORT="${STUDIO_WEB_PORT:-6080}"
NOVNC_WEB="${NOVNC_WEB:-/usr/share/novnc}"

command -v x11vnc >/dev/null || { echo "x11vnc ausente" >&2; exit 1; }
command -v websockify >/dev/null || { echo "websockify ausente" >&2; exit 1; }

PASS_FILE="$STATE/vncpass"
if [ ! -f "$PASS_FILE" ]; then
  PASS=$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20)
  x11vnc -storepasswd "$PASS" "$PASS_FILE" >/dev/null 2>&1
  printf '%s' "$PASS" > "$STATE/web-password.txt"
  chmod 600 "$PASS_FILE" "$STATE/web-password.txt"
  echo "Senha VNC gerada em $STATE/web-password.txt" >&2
fi

# Espera a tela virtual do supervisor existir (ate 3 minutos).
SOCK="/tmp/.X11-unix/X${DISPLAY_NUM#:}"
SOCK="${SOCK%%.*}"
for _ in $(seq 1 90); do
  [ -S "$SOCK" ] && break
  sleep 2
done
if [ ! -S "$SOCK" ]; then
  echo "tela virtual $DISPLAY_NUM nao apareceu ($SOCK)" >&2
  exit 1
fi

# Clipboard ja vem ligado por padrao no x11vnc; -clipboard derruba o servico.
x11vnc -display "$DISPLAY_NUM" -localhost -rfbport "$VNC_PORT" \
  -rfbauth "$PASS_FILE" -forever -shared -noxdamage \
  -o "$STATE/x11vnc.log" &
VNC_PID=$!
websockify --web="$NOVNC_WEB" "127.0.0.1:${WEB_PORT}" \
  "127.0.0.1:${VNC_PORT}" &
WEB_PID=$!

cleanup() {
  kill "$VNC_PID" "$WEB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
wait -n
