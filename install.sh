#!/bin/bash
# Instala o Studio Permanente nesta maquina e ativa os servicos systemd,
# para o Roblox Studio abrir sozinho e voltar sozinho se cair.
#
# Uso: sudo bash install.sh
# Roda os servicos como o usuario que chamou o sudo (SUDO_USER).
set -eu

if [ "$(id -u)" -ne 0 ]; then
  echo "Rode como root: sudo bash install.sh" >&2
  exit 1
fi

PROJECT_DIR=$(cd "$(dirname "$0")" && pwd)
PYTHON_BIN=$(command -v python3)
if [ -z "$PYTHON_BIN" ]; then
  echo "python3 nao encontrado" >&2
  exit 1
fi
SERVICE_USER="${SUDO_USER:-root}"
SERVICE_HOME=$(getent passwd "$SERVICE_USER" | cut -d: -f6)
if [ -z "$SERVICE_HOME" ]; then
  echo "Usuario sem HOME: $SERVICE_USER" >&2
  exit 1
fi
if [ "$SERVICE_USER" = "root" ]; then
  echo "Aviso: SUDO_USER ausente; os servicos rodarao como root." >&2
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
  echo "runuser ou sudo necessario para rodar como $SERVICE_USER" >&2
  exit 1
fi

chmod +x "$PROJECT_DIR"/studio_permanente.py "$PROJECT_DIR"/studio_sessoes.py \
  "$PROJECT_DIR"/studio_arquivos.py "$PROJECT_DIR"/studio_web.sh \
  "$PROJECT_DIR"/docker-entrypoint.sh

echo "1/4 Dependencias do host (apt, como root)..."
python3 "$PROJECT_DIR/studio_permanente.py" deps

echo "2/4 Vinegar + config como $SERVICE_USER..."
if ! as_user "$PYTHON_BIN" "$PROJECT_DIR/studio_permanente.py" install; then
  echo "Aviso: instalacao do Vinegar falhou; os servicos vao tentar de novo." >&2
fi

echo "3/4 Servicos systemd..."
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
systemctl enable --now roblox-studio.service studio-web.service \
  studio-arquivos.service

echo "4/4 Status:"
as_user "$PYTHON_BIN" "$PROJECT_DIR/studio_permanente.py" status || true
echo "Tela:  http://127.0.0.1:6080/vnc.html (senha em ~/.local/share/studio-permanente/web-password.txt)"
echo "Logs:  journalctl -u roblox-studio -f"
