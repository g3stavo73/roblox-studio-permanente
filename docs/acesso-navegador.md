# Plano: Roblox Studio acessível pelo navegador

Estado atual: MVP aplicado — `studio_web.sh` + `studio-web.service`
(x11vnc em localhost:5999, noVNC em localhost:6080, senha VNC gerada
fora do repo). Ainda NÃO exposto: falta o túnel HTTPS com
autenticação na frente para alguém de fora acessar.
Este documento descreve o que falta para uma pessoa abrir uma página
no navegador, ver o Studio e usar mouse/teclado de verdade.

## Arquitetura alvo

```
Navegador da pessoa
  -> HTTPS (túnel, ex.: Cloudflare Tunnel) + autenticação
  -> noVNC / websockify (VNC -> WebSocket)
  -> x11vnc grudado na tela virtual Xvfb :99
  -> Roblox Studio (Vinegar/Wine, Vulkan por software)
  -> orçamento de hardware artificial AvanT (avant/studio.hardware.json)
```

## O que falta, em ordem

### 1. Transmitir a tela (MVP)
- Instalar `x11vnc`, `websockify` e `novnc` (apt; lembrar que pacotes
  apt somem quando a VM é substituída — o supervisor deve reinstalar).
- Serviço systemd próprio (`studio-web.service`) subindo o x11vnc em
  `localhost` apenas, e o websockify servindo o noVNC.
- Evolução futura: WebRTC para menor latência; noVNC é o MVP.

### 2. Endereço acessível
- A VM não tem porta pública: usar túnel HTTPS (ex.: Cloudflare
  Tunnel) com domínio próprio. Nunca expor VNC/websockify direto.

### 3. Autenticação (obrigatório antes de expor)
- Quem abre a página controla o Studio logado na conta Roblox ativa.
- Mínimo: senha forte na frente (noVNC + proxy) ou Cloudflare Access.
- Sem autenticação, o link é equivalente a entregar o mouse da conta.

### 4. Sessões por usuário (para "o pessoal" usar)
- Hoje: 1 instância, 1 tela, 1 conta Roblox, 1 mouse.
- Para várias pessoas: uma instância por pessoa (Xvfb, prefixo Wine
  e fatia de hardware artificial AvanT próprios), fila de espera
  quando a capacidade real não couber, e login Roblox individual
  pelo botão "Login via Browser".
- Capacidade honesta nesta VM: 1 usuário por vez (Studio parado usa
  ~1,6 GB; renderização é por software, sem GPU).

### 5. Confortos
- Área de transferência (colar código no editor).
- Upload/download de arquivos de projeto (`.rbxl`/`.rbxlx`).
- Redimensionar a tela virtual para o tamanho do navegador.
- Áudio (opcional; hoje a VM não tem saída de áudio).

## Limites honestos
- Latência e fluidez de VNC sobre renderização por software: serve
  para editar scripts e montar cenas leves, não para edição 3D pesada.
- Vinegar é projeto da comunidade, não oficial da Roblox.
- Compartilhar uma conta Roblox entre pessoas viola as regras da
  plataforma; cada pessoa deve usar a própria conta e sessão.

## Critério de pronto do MVP
Uma pessoa autorizada abre o endereço HTTPS, autentica, vê a tela do
Studio, clica em "Login via Browser", entra na própria conta e edita
um projeto — sem que ninguém sem autenticação consiga ver a tela.
