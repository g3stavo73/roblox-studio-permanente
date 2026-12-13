# Solução de problemas

## O Studio não abre e o log mostra RAM insuficiente

```
RAM disponivel 180 MB (minimo 1200 MB); aguardando...
```

O supervisor está correto: o Studio usa ~1,6 GB parado e já morreu por OOM.
Libere RAM ou espere outros trabalhos terminarem. Para ajustar o mínimo:

```bash
STUDIO_MIN_AVAILABLE_MB=1500 python3 studio_permanente.py status
```

Não baixe o mínimo para "forçar" sem saber a causa: o kernel pode matar o
Studio no meio da edição.

## `flatpak run` quebra com `bwrap: loopback`

O container bloqueia o loopback do bubblewrap. O projeto não usa
`flatpak run`: ele executa o binário do Vinegar direto com o loader do runtime.
Se você trocou o comando, volte ao `launch()` do supervisor.

## Studio crasha com DXVK

DXVK não funciona sobre Lavapipe nesta VM. A config precisa manter:

```toml
renderer = "Vulkan"
```

Não reative DXVK.

## Toolbox ou páginas internas não carregam

O WebView está desligado (`webview = ""`) porque o download do WebView2 falha.
O login funciona pelo navegador; páginas internas que dependem de WebView podem
não abrir. É um limite conhecido, não um bug do supervisor.

## Xvfb não sobe / socket antigo

Verifique:

```bash
ls -l /tmp/.X11-unix/
tail -50 ~/.local/share/studio-permanente/xvfb99.log
```

Se o socket existir mas o processo tiver morrido, remova o socket apenas com
certeza de que não há Xvfb vivo:

```bash
pgrep -a Xvfb
```

## Porta ocupada

```
erro: porta 6000 ocupada; pare o processo que a usa
```

Descubra o dono:

```bash
ss -ltnp | grep -E ':(5999|6080|6200|6000|6100)'
```

Pare a sessão correspondente ou reinicie o serviço.

## Esqueci a senha do noVNC

```bash
cat ~/.local/share/studio-permanente/web-password.txt
# ou, no Docker:
docker compose exec studio cat /home/studio/.local/share/studio-permanente/web-password.txt
```

Para gerar outra, pare o `studio-web`, apague `vncpass` e
`web-password.txt`, e suba de novo.

## Upload recusado

| Resposta | Causa |
|---|---|
| `400` | Extensão fora de `.rbxl/.rbxlx/.rbxm/.rbxmx`, caminho com barra ou symlink |
| `411` | `Content-Length` ausente |
| `413` | Arquivo maior que o limite (`STUDIO_FILES_MAX_BYTES`, padrão 256 MiB) |
| `401` | `STUDIO_FILES_TOKEN` configurado e header `X-Studio-Token` ausente/errado |

## Serviço não sobe depois de trocar de VM

Pacotes apt somem quando a VM é substituída. Rode:

```bash
sudo python3 studio_permanente.py deps
sudo systemctl restart roblox-studio studio-web studio-arquivos
```

A unit `roblox-studio` também executa `deps` como root antes de iniciar.

## Logs

```bash
journalctl -u roblox-studio -f
journalctl -u studio-web -f
journalctl -u studio-arquivos -f
tail -f ~/.local/share/studio-permanente/studio.log
```
