# Acesso pelo navegador

[English](browser-access.md) · **Português**

Status: **MVP local aplicado**. O `stulua_web.sh` sobe x11vnc em
`127.0.0.1:5999` e noVNC/websockify em `127.0.0.1:6080`, com senha VNC gerada
fora do repositório. Sessões por pessoa e arquivos de projeto também estão
implementados. Exposição externa **não** está pronta: exige túnel HTTPS com
autenticação na frente.

## Arquitetura

```mermaid
flowchart LR
  B[Navegador da pessoa] -->|HTTPS + autenticação| T[Túnel]
  T -->|HTTP local| N[noVNC / websockify]
  N -->|RFB + senha| V[x11vnc]
  V --> X[Xvfb :99]
  X --> S[Roblox Studio]
  S --> W[Vinegar/Wine]
  W --> L[Vulkan / Lavapipe]
  P[Supervisor] --> X
  P --> S
```

## O que falta, em ordem

### 1. Endereço alcançável
A VM não tem porta pública. Use um túnel HTTPS (por exemplo Cloudflare Tunnel)
com domínio próprio. Nunca exponha VNC ou websockify direto.

### 2. Autenticação (obrigatória antes de expor)
Quem abre a página controla a conta Roblox logada. Mínimo: senha forte na
frente (noVNC + proxy) ou Cloudflare Access. Sem autenticação, o link equivale
a entregar o mouse da conta.

### 3. Sessões por pessoa
O código cria uma sessão isolada por pessoa (display, portas, HOME/prefixo
Wine, fatia de hardware e fuso/idioma opcionais), com fila baseada em RAM real.
Dois Studios reais ao mesmo tempo ainda precisam de teste de integração na VM.
Ver [sessions.pt.md](sessions.pt.md).

### 4. Conforto

| Item | Estado |
|---|---|
| Copiar/colar | x11vnc 0.9.17 faz polling do CLIPBOARD por padrão; a flag `-clipboard` não existe nessa versão. Use o painel de clipboard do noVNC. |
| Redimensionar tela | O framebuffer é fixo (1280×720 por padrão); o noVNC escala no navegador. Para outra resolução, reinicie com `STULUA_SCREEN=LARGURAxALTURAx24`. |
| Upload/download `.rbxl` | Pronto (`stulua_files.py`, 127.0.0.1:6200). Ver [files.pt.md](files.pt.md). |
| Áudio | Fora do MVP — [ADR 0001](adr/0001-audio.pt.md) |

## Arquivos de projeto

O servidor local em `127.0.0.1:6200` aceita `.rbxl`, `.rbxlx`, `.rbxm` e
`.rbxmx`:

```bash
curl -X PUT --data-binary @jogo.rbxl http://127.0.0.1:6200/jogo.rbxl
curl -O http://127.0.0.1:6200/jogo.rbxl
curl 'http://127.0.0.1:6200/?json=1'
```

Com `STULUA_FILES_TOKEN`, envie `X-Stulua-Token`. Limite padrão de 256 MiB por
arquivo; escrita atômica, sem symlinks e sem separadores de caminho. Detalhes
em [files.pt.md](files.pt.md).

## Critério de pronto do MVP externo

Uma pessoa autorizada abre o endereço HTTPS, autentica, vê a tela do Studio,
clica em "Login via Browser", entra na própria conta e edita um projeto —
enquanto ninguém sem autenticação consegue ver a tela.

## Limites honestos

- VNC sobre renderização por software serve para scripts e cenas leves, não
  para edição 3D pesada.
- Vinegar é projeto da comunidade, não oficial da Roblox.
- Compartilhar uma conta Roblox entre pessoas viola as regras da plataforma;
  cada pessoa usa a própria conta e sessão.
