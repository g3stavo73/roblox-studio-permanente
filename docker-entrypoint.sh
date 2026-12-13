#!/bin/bash
# Sobe o supervisor do Studio e a tela no navegador (noVNC local).
set -eu
python3 /app/studio_permanente.py install
python3 /app/studio_permanente.py run &
exec /app/studio_web.sh
