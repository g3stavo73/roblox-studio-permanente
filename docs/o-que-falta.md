# O que falta — documento completo

Última atualização: 2026-12-13.

Documento vivo e completo do estado do **Stulua**:
o que está pronto e provado, o que falta, por que falta, quem destrava
cada item, o critério de pronto e a ordem de resolução. Item sem
prova fica pendente, mesmo que o código exista.

## 1. Resumo executivo

O projeto roda o Roblox Studio (Windows) em Linux via Vinegar/Wine,
renderer Vulkan por software, supervisionado de forma permanente, com
orçamento de hardware artificial do AvanT, tela no navegador somente
local e empacotamento Docker local.

Estado em uma frase: **o código está quase todo pronto; falta
validação real** (login, edição, build) e **ligar pontas** (binário
AvanT, sessões completas), com bloqueio imediato de RAM na VM.

## 2. Ambiente de referência

| Item | Valor |
|---|---|
| VM | Nuvem do Muse, Ubuntu 24.04.5 LTS, x86_64 |
| CPU / RAM | 4 núcleos / 7,8 GB disputada (~140–250 MB livres em 2026-12-13) |
| GPU / KVM | Nenhuma / ausente (renderização por software) |
| Persistência | Arquivos persistem; pacotes apt e processos somem na troca de VM |
| Studio provado | 0.750.0.7502041 na tela de login, estável |
| Vinegar | 1.9.4 Flatpak, binário direto sem sandbox |

## 3. Pronto e provado ✅

### 3.1 Studio abre no Linux
- [x] Vinegar via Flathub; `flatpak run` quebra no container
      (bubblewrap), binário roda direto com libs do runtime.
- [x] WebView desligado (`webview = ""`); login pelo navegador.
- [x] Renderer Vulkan sobre Lavapipe estável; DXVK crashava e não
      deve ser reativado.
- [x] Mesa/EGL do host via apt (Lavapipe do runtime exige glibc nova).

### 3.2 Permanência
- [x] Supervisor Python: reinstala dependências, escreve config,
      sobe Xvfb, guarda de RAM (≥1,2 GB), reinício com backoff.
- [x] systemd `roblox-studio`: Restart=always, MemoryMax=3G,
      MemoryHigh=2G, CPUQuota=200%, Nice=10. Ativo na VM.
- [x] Perfil leve: tela 1280×720, Lavapipe 2 threads, Wine sem log,
      malloc enxuto.

### 3.3 AvanT e hardware artificial
- [x] Supervisor consulta `avant plan` antes de lançar (quando o
      binário existe); sem ele, vale a guarda de RAM.
- [x] `avant/studio.hardware.json` (`avant.hardware/v1`): CPU e
      memória como fatias lógicas sobre capacidade medida; GPU de
      software explicitamente simulada.
- [x] Limite honesto: AvanT não cria nem substitui RAM/CPU/GPU/VRAM.

### 3.4 Navegador local
- [x] x11vnc + noVNC somente em localhost, senha VNC fora do repo;
      HTTP 200 e handshake RFB com senha verificados.
- [x] Clipboard e resize; upload/download local de `.rbxl`
      (`studio_arquivos.py`, 127.0.0.1:6200, testado).

### 3.5 Docker local
- [x] Dockerfile, compose (só 127.0.0.1, 2 CPUs/3 GB, volume),
      entrypoint, docs e workflow de CI que builda a imagem.

### 3.6 Sessões por usuário (base)
- [x] `studio_sessoes.py`: tela, portas e hardware artificial por
      pessoa, fila por capacidade real de RAM. Testado.

### 3.7 Repositório
- [x] Público, MIT, README, testes e docs.

## 4. Bloqueio imediato 🔴

### 4.1 RAM da VM
- Sintoma: ~140–250 MB livres; supervisor exige 1,2 GB (Studio usa
  ~1,6 GB parado e já morreu por OOM uma vez).
- Causa: máquina compartilhada; nossos processos somam ~500 MB.
- Quem destrava: outros trabalhos terminarem ou fechar frentes.
- Pronto quando: RAM ≥1,2 GB e Studio abrir sozinho com screenshot.
- Destrava: 5.1 e 5.2.
- Atualização 2026-12-13 ~14:36 UTC: a VM foi trocada (uptime ~1 min
  às 14:37 UTC) e a RAM liberou (~1,7 GB disponíveis, swap zerado),
  mas as units systemd em `/etc/systemd/system/` não sobrevivem à
  troca de VM — `roblox-studio.service` não existe nesta VM e nenhum
  processo do Studio está rodando. Falta rodar `install.sh` de novo
  (ele reinstala as units e o supervisor reinstala as dependências
  apt) enquanto a RAM está livre; só então o Studio abre sozinho.

## 5. Validação real pendente 🟠

### 5.1 Login do dono
- Gustavo entra pelo "Login via Browser"; nenhuma senha em chat.
- Pronto quando: Studio logado, screenshot pós-login. Depende de 4.1.

### 5.2 Edição de verdade
- Abrir projeto, editar script/cena, salvar e reabrir. Só a tela de
  login foi provada; Toolbox sem WebView pode falhar; 3D pesado será
  lento sem GPU.
- Pronto quando: projeto de teste editado/salvo com registro do que
  funcionou e do que falhou. Depende de 5.1.

### 5.3 CI do Docker verde ✅
- [x] Confirmado em 2026-12-13: run #3 do workflow "Docker build"
  (commit `3b3b7fe`, disparada 14:09 UTC) terminou **Success** em
  1m24s — imagem builda no GitHub. Restou 1 warning annotation,
  ainda não investigado.
  https://github.com/g3stavo73/stulua/actions/runs/49119635884

### 5.4 Uso local na máquina do Gustavo
- `docker compose up -d --build`, noVNC abrindo, senha funcionando.
- Pronto quando: relato dele com Studio visível ou erro para corrigir.

## 6. Pontas para ligar 🟡

### 6.1 Binário do AvanT nesta VM
- Instalar release ou compilar quando houver folga de RAM.
- Pronto quando: log do supervisor mostrar o veredito do AvanT.

### 6.2 Sessões completas
- Cada sessão subir Xvfb + Vinegar + prefixo Wine + noVNC próprios,
  com ciclo de vida e login individual. Capacidade honesta aqui:
  1 sessão ativa por vez.
- Pronto quando: duas sessões em sequência sem vazar estado, a
  segunda esperando na fila se não couber.

### 6.3 Áudio
- VM sem saída de áudio; Studio local fica mudo. Implementar ou
  registrar decisão de não suportar.

### 6.4 Atualizações com rollback
- Update do Studio/Vinegar com teste pós-update e volta para a
  última versão boa se quebrar renderer ou login.

## 7. Segurança 🔐

- Nunca expor a tela publicamente: quem alcança controla o Studio
  logado na conta ativa. Acesso local, com senha.
- Senhas nunca no repositório nem em chat.
- Portas 6080/5999/6200 sempre em 127.0.0.1; sem port-forwarding.
- Cada pessoa com a própria conta Roblox e a própria sessão.

## 8. Decisões tomadas (não reabrir sem motivo)

| Decisão | Motivo |
|---|---|
| Vulkan, nunca DXVK | DXVK crasha sobre Lavapipe |
| WebView desligado | Download falha; login pelo navegador |
| Vinegar direto, sem sandbox | Container bloqueia bubblewrap |
| Guarda de RAM 1,2 GB | Studio já morreu por OOM |
| Acesso só local | Controle remoto da conta logada |
| Hardware artificial = orçamento | Nada de capacidade inventada |
| Angius Linux não resolve | Wine dentro de VM, sem KVM |
| Futuro: Angius guest Windows | Studio oficial em host com KVM |

## 9. Ordem de resolução

1. RAM liberar (4.1) → Studio abre sozinho.
2. Login (5.1) → edição (5.2).
3. CI verde (5.3) e uso local (5.4) em paralelo.
4. Binário AvanT (6.1) com folga de RAM.
5. Sessões completas (6.2), áudio (6.3), updates (6.4).

## 10. Como atualizar

Ao fechar item: marcar `[x]`, anotar prova e data. Problema novo:
adicionar na seção certa com sintoma, causa e critério de pronto.
