#!/bin/bash
# Studio no navegador (MVP): x11vnc na tela virtual :99 + noVNC/websockify.
# Escuta SOMENTE em localhost. Exposicao externa exige tunel HTTPS +
# autenticacao na frente (ver docs/acesso-navegador.md). A senha VNC e
# gerada uma vez e guardada com permissao 600 fora do repositorio.
set -eu
STATE="$HOME/.local/share/studio-permanente"
mkdir -p "$STATE"
PASS_FILE="$STATE/vncpass"
if [ ! -f "$PASS_FILE" ]; then
  PASS=$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 16)
  x11vnc -storepasswd "$PASS" "$PASS_FILE" >/dev/null 2>&1
  printf '%s' "$PASS" > "$STATE/web-password.txt"
  chmod 600 "$PASS_FILE" "$STATE/web-password.txt"
fi
# Espera a tela virtual do supervisor existir.
for i in $(seq 1 60); do [ -S /tmp/.X11-unix/X99 ] && break; sleep 2; done
x11vnc -display :99 -localhost -rfbport 5999 -rfbauth "$PASS_FILE" \
  -forever -shared -noxdamage -clipboard -resize -bg -o "$STATE/x11vnc.log"
exec websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5999
