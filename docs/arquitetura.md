# Arquitetura

## Visão geral

O projeto tem três processos de longa duração e um supervisor:

| Processo | Porta/arquivo | Papel |
|---|---|---|
| `studio_permanente.py run` | `~/.local/share/studio-permanente/` | Sobe dependências, Xvfb, Vinegar e monitora |
| `studio_web.sh` | 127.0.0.1:5999 (VNC), 127.0.0.1:6080 (noVNC) | Publica a tela no navegador |
| `studio_arquivos.py` | 127.0.0.1:6200 | Upload/download de projetos |
| `studio_sessoes.py` | estado em `.../sessoes/sessoes.json` | Define e opera sessões isoladas |

```mermaid
flowchart TB
  subgraph Host
    D[systemd: roblox-studio] --> P[Supervisor]
    D2[systemd: studio-web] --> W[studio_web.sh]
    D3[systemd: studio-arquivos] --> F[studio_arquivos.py]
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

1. `ensure_host_packages()` confere marcadores (`lvp_icd.json`, `libEGL.so.1`) e
   binários (`flatpak`, `Xvfb`). Faltando e com root, reinstala via apt.
2. `ensure_vinegar()` instala o app Flatpak do Vinegar se o binário não existir.
3. `ensure_config()` escreve `~/.config/vinegar/config.toml` com
   `webview = ""` e `renderer = "Vulkan"`.
4. `ensure_display()` sobe `Xvfb :99 1280x720x24` e espera o socket
   `/tmp/.X11-unix/X99`.
5. `wait_for_ram()` exige `MemAvailable >= 1200 MB` e, se o binário `avant`
   existir, um plano viável para 2 núcleos / 2 GB.
6. `launch()` roda o binário do Vinegar direto, com loader e libs do runtime
   Flatpak, sem sandbox.
7. O supervisor espera o processo. Se ele viver mais de 10 minutos, o backoff
   zera; senão cresce em `10, 30, 60, 120, 300` segundos.

## Diretórios de estado

Tudo fica em `~/.local/share/studio-permanente/`:

| Caminho | Conteúdo |
|---|---|
| `studio.log` | Log do supervisor (rotaciona em 5 MiB para `studio.log.1`) |
| `vinegar.log` | Saída do Vinegar/Studio |
| `xvfb99.log` | Saída do Xvfb |
| `run/` | `XDG_RUNTIME_DIR` privado (0700) |
| `vncpass` / `web-password.txt` | Senha VNC (0600) |
| `projetos/` | Arquivos `.rbxl`/`.rbxlx` (0700) |
| `sessoes/` | Estado e HOMEs das sessões por pessoa |

## Orçamento de hardware

`avant/studio.hardware.json` segue o contrato `avant.hardware/v1`:

- `cpu-studio`: 2 threads lógicas sobre o pool medido `cpu-ai`;
- `host-studio-memory`: 2 GiB sobre `host-ai-memory`;
- `gpu-studio-software` e `gpu-studio-memory`: GPU e memória **simuladas**.

O supervisor valida o contrato na carga e deriva dele o plano pedido ao AvanT.
A imposição real vem de `MemoryMax=3G`, `MemoryHigh=2G`, `CPUQuota=200%` e
`Nice=10` no systemd, mais a guarda de RAM antes do lançamento. O contrato não
cria CPU, RAM, GPU nem VRAM.

## Falhas e recuperação

| Falha | Comportamento |
|---|---|
| Studio morre | Supervisor relança com backoff |
| Studio morre por OOM | Guarda de RAM impede relançar sem memória |
| VM reinicia | systemd sobe os serviços; supervisor reinstala o que faltar |
| apt ocupado | `apt_install` tenta por até 40 ciclos |
| Socket X antigo | `ensure_display` só considera pronto se o socket existir; Xvfb novo falha rápido |
| Update quebra o Studio | `update --verify-seconds` reverte para o commit anterior |

## Fronteiras de segurança

- Nenhum serviço escuta fora de `127.0.0.1`.
- A senha VNC é gerada localmente e nunca entra no repositório.
- O servidor de arquivos valida extensão, tamanho, caminho e symlink.
- Acesso remoto exige túnel HTTPS com autenticação na frente; ver
  [acesso-navegador.md](acesso-navegador.md).
