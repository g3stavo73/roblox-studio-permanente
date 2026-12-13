#!/bin/bash
# Instala o Studio Permanente nesta máquina e ativa o serviço systemd,
# para o Roblox Studio abrir sozinho e voltar sozinho se cair.
set -eu
cd "$(dirname "$0")"
chmod +x studio_permanente.py
python3 studio_permanente.py install
install -m 644 systemd/roblox-studio.service /etc/systemd/system/roblox-studio.service
systemctl daemon-reload
systemctl enable --now roblox-studio.service
echo "Serviço ativo. Status:"
python3 studio_permanente.py status
echo "Logs: journalctl -u roblox-studio -f"
