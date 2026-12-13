# Instalação, dependências e atualizações

[English](installation.md) · **Português**

O Stulua tem três comandos de instalação e manutenção:

| Comando | Quem roda | O que faz |
|---|---|---|
| `sudo python3 stulua.py deps` | root | Instala Xvfb, x11vnc, websockify, noVNC, Flatpak, Mesa/Lavapipe, dbus, ffmpeg e procps via apt. |
| `python3 stulua.py install` | dono da conta | Adiciona Flathub, instala Vinegar, escreve a config Vulkan/WebView e cria `~/.config/stulua/settings.json`. |
| `python3 stulua.py update [--verify-seconds N]` | dono da conta | Atualiza o Vinegar, valida o Studio e volta ao commit anterior se a validação falhar. |

O caminho mais curto numa VM dedicada:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
sudo bash install.sh
python3 stulua.py status
```

O `install.sh` roda `deps` como root, instala o Vinegar como usuário real e
renderiza as units systemd com `@USER@`, `@HOME@`, `@PROJECT@` e `@PYTHON@` já
substituídos. Ativa `stulua`, `stulua-web` e `stulua-files`.

## Instalação manual

```bash
# 1. Dependências do host (root)
sudo python3 stulua.py deps

# 2. Vinegar + config (dono da conta, sem sudo)
python3 stulua.py install

# 3. Supervisão em primeiro plano, para teste
python3 stulua.py run
```

Na primeira execução o Vinegar baixa Wine (kombucha) e Roblox Studio. Pode
levar vários minutos e usa cerca de 1,5 GB em `~/.local/share/vinegar`. O Studio
para na tela de login: o dono entra pelo navegador com "Login via Browser".

## Personalização

```bash
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
python3 stulua.py config
python3 stulua.py status
```

O arquivo é `~/.config/stulua/settings.json`. Idiomas suportados: `en`,
`pt-BR`, `pt-PT`, `es`, `fr`, `de`, `it`, `ja`, `ko`, `zh-CN`, `zh-TW`, `ru`.
Qualquer fuso IANA é aceito, além de `system` para herdar o host. As variáveis
`STULUA_TIMEZONE` e `STULUA_LANGUAGE` sobrescrevem o arquivo em um processo.

O Stulua exporta `TZ`, `LANG`, `LC_ALL` e `LANGUAGE` para o Wine/Studio. O
idioma da conta Roblox ainda pode prevalecer na interface; o locale e o fuso do
processo são a parte que o Stulua controla.

## Verificação

```bash
python3 stulua.py status
python3 stulua.py screenshot /tmp/stulua.png
python3 stulua.py update --verify-seconds 40
```

`status --json` devolve estado legível por máquina. `screenshot` usa
`ffmpeg`/`x11grab` na tela virtual.

## Sem D-Bus de sistema

Containers e hosts mínimos podem não ter `/run/dbus/system_bus_socket`.
`install` e `update` detectam e sobem um barramento privado em
`~/.local/share/stulua/dbus/system_bus_socket`, exportado como
`DBUS_SYSTEM_BUS_ADDRESS` só para comandos Flatpak. Não é preciso subir o D-Bus
de sistema à mão.

## systemd

```bash
sudo systemctl status stulua stulua-web stulua-files
sudo systemctl restart stulua stulua-web stulua-files
journalctl -u stulua -f
```

A unit `stulua` roda `deps` como root antes de iniciar, então uma VM substituída
que perde pacotes apt se recupera no próximo boot.

## Docker

Para rodar sem instalar nada no host além do Docker, ver
[docker.pt.md](docker.pt.md). O container instala Vinegar e baixa o Studio na
primeira subida, dentro do volume `stulua-home`.

## Limites

- O Studio usa ~1,6 GB parado; o supervisor exige pelo menos 1,2 GB livres antes
  de lançar.
- Sem GPU, o renderer é Vulkan sobre Lavapipe (software).
- Vinegar é projeto da comunidade, não oficial da Roblox.
