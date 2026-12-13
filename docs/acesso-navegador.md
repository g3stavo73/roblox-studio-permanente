# Roblox Studio acessível pelo navegador

Estado: **MVP local aplicado**. `studio_web.sh` sobe x11vnc em
`127.0.0.1:5999` e noVNC/websockify em `127.0.0.1:6080`, com senha VNC gerada
fora do repositório. Sessões por pessoa e arquivos de projeto também estão
implementados. Ainda **não** existe exposição externa: falta o túnel HTTPS com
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

### 1. Endereço acessível

A VM não tem porta pública. Use um túnel HTTPS (por exemplo, Cloudflare Tunnel)
com domínio próprio. Nunca exponha VNC ou websockify direto.

### 2. Autenticação (obrigatório antes de expor)

Quem abre a página controla o Studio logado na conta Roblox ativa. Mínimo:
senha forte na frente (noVNC + proxy) ou Cloudflare Access. Sem autenticação, o
link equivale a entregar o mouse da conta.

### 3. Sessões por usuário

Hoje o código cria uma sessão isolada por pessoa (display, portas, HOME/prefixo
Wine e fatia de hardware), com fila por RAM real. Falta o teste de integração
com dois Studios reais na VM. Ver [sessoes.md](sessoes.md).

### 4. Confortos

| Item | Estado |
|---|---|
| Copiar/colar (clipboard) | Feito (`-clipboard` no x11vnc) |
| Redimensionar a tela | Feito (`-resize` no x11vnc) |
| Upload/download de `.rbxl` | Feito (`studio_arquivos.py`, 127.0.0.1:6200) |
| Áudio | Fora do MVP — [ADR 0001](adr/0001-audio.md) |

## Critério de pronto do MVP externo

Uma pessoa autorizada abre o endereço HTTPS, autentica, vê a tela do Studio,
clica em "Login via Browser", entra na própria conta e edita um projeto — sem
que ninguém sem autenticação consiga ver a tela.

## Limites honestos

- VNC sobre renderização por software serve para scripts e cenas leves, não
  para edição 3D pesada.
- Vinegar é projeto da comunidade, não oficial da Roblox.
- Compartilhar uma conta Roblox entre pessoas viola as regras da plataforma;
  cada pessoa deve usar a própria conta e sessão.
