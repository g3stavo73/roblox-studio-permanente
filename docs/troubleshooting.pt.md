# Solução de problemas

[English](troubleshooting.md) · **Português**

## O Studio não abre e o log mostra RAM insuficiente

```
Available RAM 180 MB (minimum 1200 MB); waiting...
```

O supervisor está correto: o Studio usa ~1,6 GB parado e já foi morto por OOM.
Libere RAM ou espere outros jobs. Para ajustar o mínimo:

```bash
STULUA_MIN_AVAILABLE_MB=1500 python3 stulua.py status
```

Não baixe o mínimo para "forçar" sem saber a causa: o kernel pode matar o Studio
no meio de uma edição.

## Horário ou idioma errado no Studio

Confira os settings efetivos:

```bash
python3 stulua.py config
python3 stulua.py status
```

Altere com:

```bash
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
```

O Stulua exporta `TZ`, `LANG`, `LC_ALL` e `LANGUAGE` para o Wine/Studio. Se a
interface Roblox ainda usar outro idioma, a conta pode estar sobrepondo o locale
do processo; mude nas configurações da conta. Para sessões, use
`stulua_sessions.py create <nome> --timezone ... --language ...` ou atualize os
settings globais antes de iniciar.

## `flatpak run` quebra com `bwrap: loopback`

O container bloqueia o loopback do bubblewrap. O Stulua não usa `flatpak run`:
executa o binário do Vinegar direto com o loader do runtime. Se você mudou o
comando, volte para `launch()` no supervisor.

## Studio crasha com DXVK

DXVK não funciona sobre Lavapipe nesta VM. Mantenha:

```toml
renderer = "Vulkan"
```

Não reative DXVK.

## Toolbox ou páginas internas não carregam

O WebView está desligado (`webview = ""`) porque o download do WebView2 falha.
O login funciona pelo navegador; páginas internas que dependem do WebView podem
não abrir. É um limite conhecido, não um bug do supervisor.

## Xvfb não sobe / socket órfão

O supervisor remove `/tmp/.X99-lock` e o socket quando não há Xvfb vivo, e cria
`/tmp/.X11-unix` com modo 1777 se faltar. Se ainda falhar:

```bash
ls -l /tmp/.X11-unix/
tail -50 ~/.local/share/stulua/xvfb99.log
pgrep -a Xvfb
```

Não remova o socket à mão se `pgrep -a Xvfb` mostrar um servidor vivo.

## Flatpak: `Could not connect: No such file or directory`

O Flatpak procura controle parental no D-Bus de sistema. Em hosts/containers
sem `/run/dbus/system_bus_socket`, `install` e `update` sobem um barramento
privado em `~/.local/share/stulua/dbus/` automaticamente. Se a mensagem
persistir, instale o pacote `dbus`:

```bash
sudo python3 stulua.py deps
```

## Docker: Xvfb com `_XSERVTransmkdir` ou `server already running`

- `_XSERVTransmkdir: euid != 0`: crie `/tmp/.X11-unix` com modo 1777 (a imagem
  faz isso; o supervisor também tenta).
- `server already running` com `--network=host`: o Xvfb do host no mesmo display
  usa o mesmo socket abstrato. Pare o Xvfb do host ou rode o container com
  `-e STULUA_DISPLAY=:101`. Com portas publicadas em bridge isso não acontece.

## Docker: porta 6080 ou 6200 ocupada

Com `--network=host`, o container disputa as portas do host. Pare o processo
local ou use compose com portas publicadas em rede bridge.

## Porta já em uso

```
error: port 6000 is busy; stop the process using it
```

Descubra o dono:

```bash
ss -ltnp | grep -E ':(5999|6080|6200|6000|6100)'
```

Pare a sessão correspondente ou reinicie o serviço.

## Esqueci a senha do noVNC

```bash
cat ~/.local/share/stulua/web-password.txt
# ou, no Docker:
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

Para gerar outra, pare `stulua-web`, apague `vncpass` e `web-password.txt` e
suba de novo.

## Upload recusado

| Resposta | Causa |
|---|---|
| `400` | Extensão fora de `.rbxl/.rbxlx/.rbxm/.rbxmx`, caminho com barra ou symlink |
| `411` | Falta `Content-Length` |
| `413` | Arquivo maior que o limite (`STULUA_FILES_MAX_BYTES`, padrão 256 MiB) |
| `401` | `STULUA_FILES_TOKEN` configurado e `X-Stulua-Token` ausente/errado |

## Serviço não sobe depois de trocar a VM

Pacotes apt somem quando a VM é substituída. Rode:

```bash
sudo python3 stulua.py deps
sudo systemctl restart stulua stulua-web stulua-files
```

A unit `stulua` também roda `deps` como root antes de iniciar.

## Logs

```bash
journalctl -u stulua -f
journalctl -u stulua-web -f
journalctl -u stulua-files -f
tail -f ~/.local/share/stulua/stulua.log
```
