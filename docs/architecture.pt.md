# Arquitetura

[English](architecture.md) · **Português**

## Visão geral

O Stulua tem três processos de longa duração além do supervisor:

| Processo | Porta/arquivo | Papel |
|---|---|---|
| `stulua.py run` | `~/.local/share/stulua/` | Instala dependências, sobe Xvfb/Vinegar e monitora o Studio |
| `stulua_web.sh` | 127.0.0.1:5999 (VNC), 127.0.0.1:6080 (noVNC) | Publica a tela no navegador |
| `stulua_files.py` | 127.0.0.1:6200 | Upload/download de projetos |
| `stulua_sessions.py` | `.../sessions/sessions.json` | Define e opera sessões isoladas |

```mermaid
flowchart TB
  subgraph Host
    D[systemd: stulua] --> P[Supervisor]
    D2[systemd: stulua-web] --> W[stulua_web.sh]
    D3[systemd: stulua-files] --> F[stulua_files.py]
    P --> X[Xvfb :99]
    P --> V[Vinegar + Studio]
    W --> VNC[x11vnc :5999]
    W --> WS[websockify :6080]
    VNC --> X
    V --> X
  end
  Browser[Navegador local] -->|http://127.0.0.1:6080| WS
  Client[curl / editor] -->|http://127.0.0.1:6200| F
```

## Fluxo de lançamento

1. `ensure_host_packages()` confere marcadores (`lvp_icd.json`, `libEGL.so.1`)
   e binários (`flatpak`, `Xvfb`). Se faltar e houver root, reinstala via apt.
2. `ensure_vinegar()` instala o Flatpak do Vinegar se o binário não existir.
3. `ensure_config()` escreve `~/.config/vinegar/config.toml` com
   `webview = ""` e `renderer = "Vulkan"`.
4. `ensure_display()` sobe `Xvfb :99 1280x720x24`, remove lock/socket órfãos e
   espera `/tmp/.X11-unix/X99`.
5. `wait_for_ram()` exige `MemAvailable >= 1200 MB` e, quando `avant` existe,
   um plano viável para 2 núcleos / 2 GB.
6. `launch()` executa o binário do Vinegar direto com o loader e as libs do
   runtime Flatpak, sem sandbox. Aplica fuso e idioma via `TZ`, `LANG`,
   `LC_ALL` e `LANGUAGE`.
7. O supervisor espera o processo. Se ele viver mais de 10 minutos, o backoff
   zera; senão cresce em `10, 30, 60, 120, 300` segundos.

## Personalização

`stulua_settings.py` lê `~/.config/stulua/settings.json` e aceita
`STULUA_TIMEZONE` / `STULUA_LANGUAGE` como override. Os valores são validados:
o fuso precisa ser `system` ou uma zona IANA, e o idioma precisa estar na lista
suportada. `stulua.py status` e `stulua_sessions.py status` mostram fuso,
locale e horário atual do Studio.

## Diretórios de estado

Tudo fica em `~/.local/share/stulua/`:

| Caminho | Conteúdo |
|---|---|
| `stulua.log` | Log do supervisor (rotaciona em 5 MiB para `stulua.log.1`) |
| `vinegar.log` | Saída do Vinegar/Studio |
| `xvfb99.log` | Saída do Xvfb |
| `run/` | `XDG_RUNTIME_DIR` privado (0700) |
| `vncpass` / `web-password.txt` | Senha VNC (0600) |
| `projects/` | Arquivos `.rbxl`/`.rbxlx` (0700) |
| `sessions/` | Estado e HOMEs das sessões |
| `~/.config/stulua/settings.json` | Fuso e idioma |

## Orçamento de hardware

`avant/stulua.hardware.json` segue o contrato `avant.hardware/v1`:

- `cpu-studio`: 2 threads lógicas sobre o pool medido `cpu-ai`;
- `host-studio-memory`: 2 GiB sobre `host-ai-memory`;
- `gpu-studio-software` e `gpu-studio-memory`: GPU e memória **simuladas**.

O supervisor valida o contrato ao carregar e monta o plano que pede ao AvanT.
A imposição real vem de `MemoryMax=3G`, `MemoryHigh=2G`, `CPUQuota=200%` e
`Nice=10` no systemd, além da guarda de RAM antes de lançar. O contrato nunca
cria CPU, RAM, GPU ou VRAM.

## Falhas e recuperação

| Falha | Comportamento |
|---|---|
| Studio morre | Supervisor relança com backoff |
| Studio morre por OOM | Guarda de RAM impede relançar sem memória |
| VM reinicia | systemd sobe os serviços; supervisor reinstala o que faltar |
| apt ocupado | `apt_install` tenta até 40 vezes |
| Socket X órfão | `ensure_display` remove lock/socket órfão e sobe Xvfb; `stulua_web.sh` só aceita conexão X real |
| Flatpak sem D-Bus | `flatpak_env` sobe um barramento privado e exporta `DBUS_SYSTEM_BUS_ADDRESS` |
| Update quebra o Studio | `update --verify-seconds` volta ao commit anterior |

## Fronteiras de segurança

- Nenhum serviço escuta fora de `127.0.0.1`.
- A senha VNC é gerada localmente e nunca entra no repositório.
- O servidor de arquivos valida extensão, tamanho, caminho e symlinks.
- Acesso remoto exige túnel HTTPS com autenticação na frente; ver
  [browser-access.pt.md](browser-access.pt.md).
