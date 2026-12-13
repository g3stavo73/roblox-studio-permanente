# O que falta

Estado do projeto em 2026-12-13. Este documento é a lista viva do que
já está pronto e do que ainda falta, para ninguém precisar adivinhar.

## Pronto ✅

- [x] Roblox Studio abre e fica estável na tela de login via Vinegar/Wine
      (renderer Vulkan por software, WebView desligado)
- [x] Supervisor Python (`studio_permanente.py`): reinstala dependências
      que somem quando a VM reinicia, escreve a config, sobe a tela
      virtual, guarda de RAM, reinício com backoff
- [x] Serviço systemd permanente (`roblox-studio.service`,
      Restart=always, MemoryMax=3G, CPUQuota=200%, Nice=10)
- [x] Hardware artificial AvanT declarado (`avant/studio.hardware.json`,
      contrato `avant.hardware/v1`): CPU e memória como fatias lógicas
      sobre capacidade medida, GPU de software explicitamente simulada
- [x] Integração AvanT no supervisor: consulta `avant plan` antes de
      lançar, quando o binário existe
- [x] Tela no navegador local: x11vnc + noVNC/websockify em localhost,
      com senha VNC gerada fora do repositório (`studio-web.service`)
- [x] Docker local: `Dockerfile` + `compose.yaml` (porta só em
      127.0.0.1, limites 2 CPUs / 3 GB)
- [x] Repositório público com README, licença MIT e testes

## Falta ⏳

- [ ] **RAM liberar nesta VM** — o Studio só lança com ≥1,2 GB
      disponíveis (guarda anti-OOM). Em 2026-12-13 a VM estava com
      ~179 MB disponíveis; o supervisor espera e abre sozinho quando
      liberar. Este item destrava os dois próximos.
- [ ] **Login do dono no Roblox** — pelo botão "Login via Browser".
      Nenhuma senha deve passar por chat ou ficar no repositório.
- [ ] **Testar edição de verdade** — até aqui só a tela de login foi
      provada estável. Abrir um projeto, editar script/cena e salvar
      ainda não foi testado nesta VM (renderização por software).
- [ ] **Build real da imagem Docker** — o Dockerfile foi escrito e os
      scripts validados, mas a imagem nunca foi buildada (a VM de
      desenvolvimento não tem Docker). Primeiro build é o teste.
- [ ] **Binário do AvanT instalado nesta VM** — sem ele, quem decide
      o lançamento é só a guarda de RAM local.
- [ ] **Sessões por usuário** — hoje é 1 instância, 1 tela, 1 conta.
      Para várias pessoas: instância, tela, prefixo Wine e fatia de
      hardware artificial próprios por pessoa, com fila de capacidade.
      Ver [acesso-navegador.md](acesso-navegador.md).
- [ ] **Confortos do navegador** — área de transferência, upload/
      download de `.rbxl`, tela redimensionável, áudio.

## Não será feito aqui 🚫

- Expor a tela do Studio publicamente na internet. Quem alcança a
  tela controla o Studio logado na conta ativa; o acesso é local
  (localhost/Docker local), com senha.
