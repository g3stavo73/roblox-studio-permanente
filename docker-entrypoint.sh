#!/bin/bash
# Sobe o supervisor do Studio, os arquivos de projeto e a tela no
# navegador (noVNC local). Tudo escuta somente em 127.0.0.1.
set -eu
umask 077

python3 /app/studio_permanente.py install \
  || echo "aviso: instalacao do Vinegar falhou; o supervisor vai tentar de novo" >&2

FILES_PID=""
STUDIO_PID=""
WEB_PID=""

# shellcheck disable=SC2329  # chamada indiretamente pelo trap
cleanup() {
  for pid in "$FILES_PID" "$STUDIO_PID" "$WEB_PID"; do
    if [ -n "$pid" ]; then
      kill "$pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT INT TERM

python3 /app/studio_arquivos.py &
FILES_PID=$!
python3 /app/studio_permanente.py run &
STUDIO_PID=$!
/app/studio_web.sh &
WEB_PID=$!

status=0
wait -n || status=$?
exit "$status"
