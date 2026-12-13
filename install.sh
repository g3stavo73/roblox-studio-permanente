#!/bin/bash
# Instala o Studio Permanente nesta máquina e ativa o serviço systemd,
# para o Roblox Studio abrir sozinho e voltar sozinho se cair.
set -eu
cd "$(dirname "$0")"
chmod +x studio_permanente.py
python3 studio_permanente.py install
install -m 644 systemd/roblox-studio.service /etc/systemd/system/roblox-studio.service
install -m 644 systemd/studio-web.service /etc/systemd/system/studio-web.service
systemctl daemon-reload
systemctl enable --now roblox-studio.service studio-web.service
echo "Serviço ativo. Status:"
python3 studio_permanente.py status
echo "Logs: journalctl -u roblox-studio -f"
