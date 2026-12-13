# O que falta — documento completo

Última atualização: 2026-12-13.

Documento vivo e completo do estado do **Roblox Studio Permanente**:
o que está pronto e provado, o que falta, por que falta, quem destrava
cada item, o critério de pronto e a ordem de resolução. Item sem
prova fica pendente, mesmo que o código exista.

## 1. Resumo executivo

O projeto roda o Roblox Studio (Windows) em Linux via Vinegar/Wine,
renderer Vulkan por software, supervisionado de forma permanente, com
orçamento de hardware artificial do AvanT, tela no navegador somente
local e empacotamento Docker local.

Estado em uma frase: **o código está pronto e testado unitariamente;
falta validação real** (login, edição, build) e **exercitar na VM** as
pontas que agora têm código (sessões completas, update/rollback, Docker
reescrito), com bloqueio imediato de RAM.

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
- [x] Encerramento limpo: SIGTERM/SIGINT param os processos filhos
      (Xvfb/Studio) em vez de deixá-los órfãos.
- [x] Rotação do log do supervisor em 5 MiB (`studio.log.1`).

### 3.3 AvanT e hardware artificial
- [x] Supervisor consulta `avant plan` antes de lançar (quando o
      binário existe); sem ele, vale a guarda de RAM.
- [x] `avant/studio.hardware.json` (`avant.hardware/v1`): CPU e
      memória como fatias lógicas sobre capacidade medida; GPU de
      software explicitamente simulada.
- [x] Contrato validado na carga com erro explícito (sem `assert` que
      desaparece com `python -O`).
- [x] Limite honesto: AvanT não cria nem substitui RAM/CPU/GPU/VRAM.

### 3.4 Navegador local
- [x] x11vnc + noVNC somente em localhost, senha VNC fora do repo;
      HTTP 200 e handshake RFB com senha verificados.
- [x] Clipboard e resize; upload/download local de `.rbxl`
      (`studio_arquivos.py`, 127.0.0.1:6200, testado).
- [x] Servidor de arquivos com limite de tamanho, escrita atômica,
      recusa de symlink/caminho e token opcional.

### 3.5 Docker local
- [x] Dockerfile, compose (só 127.0.0.1, 2 CPUs/3 GB, volume),
      entrypoint, docs e workflow de CI que builda a imagem.
- [x] CI Docker verde na `main` antes desta revisão: run
      `49119635884` (2026-12-13T14:09Z, `success`).
- [x] Dockerfile reescrito nesta revisão: módulos novos, `procps`,
      healthcheck e labels OCI. A CI buildou a imagem com sucesso no
      run `49124004268` (2026-12-13T14:53Z). Build local continua não
      executado (sem daemon Docker neste ambiente).

### 3.6 Sessões por usuário
- [x] `studio_sessoes.py`: definição por pessoa com display, portas,
      HOME/prefixo Wine e fatia de hardware próprios.
- [x] Fila por capacidade real de RAM; criação recusada quando não
      cabe (sem overcommit).
- [x] Ciclo de vida `iniciar`/`parar`/`remover`, com limpeza dos
      processos se um passo falhar.
- [x] Testes unitários de estado, índices, portas e capacidade.

### 3.7 Qualidade e repositório
- [x] 64 testes (`pytest`) cobrindo supervisor, sessões, servidor de
      arquivos e sanidade do repositório.
- [x] `ruff check .` e `shellcheck` limpos; `bash -n` nos scripts.
- [x] CI de Python (3.11/3.13), shell e Docker build.
- [x] README em português e inglês, arquitetura, sessões,
      atualizações, troubleshooting, ADR de áudio, SECURITY,
      CONTRIBUTING, CHANGELOG e AGENTS.
- [x] Units systemd renderizadas por `install.sh` para o usuário real
      (sem `/home/hatch` fixo).
- [x] Serviço `studio-arquivos` (o servidor existia, mas nada o subia).

## 4. Bloqueio imediato 🔴

### 4.1 RAM da VM
- Sintoma: ~140–250 MB livres; supervisor exige 1,2 GB (Studio usa
  ~1,6 GB parado e já morreu por OOM uma vez).
- Causa: máquina compartilhada; nossos processos somam ~500 MB.
- Quem destrava: outros trabalhos terminarem ou fechar frentes.
- Pronto quando: RAM ≥1,2 GB e Studio abrir sozinho com screenshot.
- Destrava: 5.1, 5.2, 6.1, 6.2 e 6.4.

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

### 5.3 CI verde depois desta revisão
- [x] Workflow Docker existia e estava verde na `main`
      (run `49119635884`).
- [x] CI nova verde no commit `5a5b87c`: run `49124004256` (python
      3.11, python 3.13, shell e systemd) e Docker run `49124004268`,
      ambos `success` em 2026-12-13.
- Pronto quando: `CI` e `Docker build` verdes no commit desta revisão.

### 5.4 Uso local na máquina do Gustavo
- `docker compose up -d --build`, noVNC abrindo, senha funcionando.
- Pronto quando: relato dele com Studio visível ou erro para corrigir.

## 6. Pontas para ligar 🟡

### 6.1 Binário do AvanT nesta VM
- Instalar release ou compilar quando houver folga de RAM.
- Pronto quando: log do supervisor mostrar o veredito do AvanT.
- O caminho `avant plan --cpu-cores 2 --ram-gb 2` já está ligado e
  testado com binários reais (`/bin/true` e `/bin/false`).

### 6.2 Sessões completas (código pronto, runtime pendente)
- [x] Cada sessão sobe Xvfb + x11vnc + websockify + Vinegar com HOME e
      display próprios, ciclo de vida e senha individual.
- [x] Capacidade honesta: 1 sessão ativa por vez nesta VM.
- [ ] Prova real: duas sessões em sequência sem vazar estado, a
      segunda esperando na fila se não couber.
- Pronto quando: teste de integração na VM com dois logins/duas telas
  e registro dos PIDs/portas de cada uma.

### 6.3 Áudio
- [x] Decisão registrada: fora do MVP — [ADR 0001](adr/0001-audio.md).
- Motivo: RFB/noVNC não transportam áudio; exigiria segunda pilha
  (PulseAudio + WebRTC) sem GPU e sem caso de uso bloqueante.
- Revisitar se houver host com GPU/WebRTC ou necessidade concreta.

### 6.4 Atualizações com rollback (código pronto, runtime pendente)
- [x] `studio_permanente.py update [--verify-seconds N]`: guarda o
      commit atual, atualiza, verifica e volta para a última versão
      boa se o Studio não permanecer vivo.
- [x] Códigos de saída documentados: 0 atualizado, 2 revertido,
      1 sem volta.
- [x] Lógica de rollback testada com runner injetado.
- [ ] Exercitar contra `flatpak` real na VM (precisa de RAM e rede).
- Pronto quando: um update real for revertido (ou confirmado) com log.

## 7. Segurança 🔐

- Nunca expor a tela publicamente: quem alcança controla o Studio
  logado na conta ativa. Acesso local, com senha.
- Senhas nunca no repositório nem em chat.
- Portas 6080/5999/6200 sempre em 127.0.0.1; sem port-forwarding.
- Cada pessoa com a própria conta Roblox e a própria sessão.
- Servidor de arquivos: extensões permitidas, limite de tamanho,
  escrita atômica, recusa de symlink e caminho com barra; token
  opcional via `STUDIO_FILES_TOKEN`.
- Container: `no-new-privileges`, `pids_limit`, teto de memória sem
  swap além do limite e porta publicada só em loopback.

## 8. Decisões tomadas (não reabrir sem motivo)

| Decisão | Motivo |
|---|---|
| Vulkan, nunca DXVK | DXVK crasha sobre Lavapipe |
| WebView desligado | Download falha; login pelo navegador |
| Vinegar direto, sem sandbox | Container bloqueia bubblewrap |
| Guarda de RAM 1,2 GB | Studio já morreu por OOM |
| Acesso só local | Controle remoto da conta logada |
| Hardware artificial = orçamento | Nada de capacidade inventada |
| Sem áudio no MVP | RFB/noVNC não levam áudio; ver ADR 0001 |
| Sessão com HOME/prefixo Wine próprio | Isolar estado e login por pessoa |
| Update manual com rollback | Update silencioso em VM apertada derruba o Studio |
| Angius Linux não resolve | Wine dentro de VM, sem KVM |
| Futuro: Angius guest Windows | Studio oficial em host com KVM |

## 9. Ordem de resolução

1. RAM liberar (4.1) → Studio abre sozinho.
2. Login (5.1) → edição (5.2).
3. Confirmar CI nova (5.3) e uso local (5.4) em paralelo.
4. Binário AvanT (6.1) com folga de RAM.
5. Sessões completas (6.2), update real (6.4).

## 10. Registro desta revisão (2026-12-13)

O que mudou neste passe de aprimoramento:

| Área | Mudança |
|---|---|
| Supervisor | Encerramento limpo, rotação de log, validação explícita, `deps`, `status --json`, `update` com rollback, telas parametrizadas por HOME/display |
| Sessões | Ciclo de vida completo, índices/portas reutilizáveis, capacidade honesta, limpeza em falha |
| Arquivos | Limite de tamanho, escrita atômica, GET/DELETE, token opcional, recusa de symlink/caminho |
| systemd/install | Units com `@USER@`/`@HOME@`/`@PROJECT@`/`@PYTHON@`, serviço de arquivos, `ExecStartPre` de dependências como root |
| Docker | Módulos novos, `procps`, healthcheck, labels, `init`, `no-new-privileges`, limite de PIDs |
| Qualidade | 64 testes, `pyproject.toml`, `Makefile`, CI de testes/lint |
| Docs | README PT/EN, arquitetura, sessões, atualizações, troubleshooting, ADR de áudio, SECURITY, CONTRIBUTING, CHANGELOG, AGENTS |

Prova desta revisão (executada no ambiente de trabalho, Linux x86_64,
sem Xvfb/Vinegar/Studio e sem daemon Docker):

```
python3 -m pytest          -> 64 passed
ruff check .               -> All checks passed!
shellcheck install.sh studio_web.sh docker-entrypoint.sh -> sem avisos
bash -n install.sh studio_web.sh docker-entrypoint.sh    -> ok
```

Depois do push, a CI confirmou: `CI` run `49124004256` (4 jobs) e
`Docker build` run `49124004268`, ambos verdes em `5a5b87c`.

O que **não** foi executado aqui: build local da imagem Docker (sem
daemon; a CI buildou), abertura do Studio, login, edição, sessões com
Studio real e update contra flatpak real. Nada disso é declarado como
provado.

## 11. Como atualizar

Ao fechar item: marcar `[x]`, anotar prova e data. Problema novo:
adicionar na seção certa com sintoma, causa e critério de pronto.
