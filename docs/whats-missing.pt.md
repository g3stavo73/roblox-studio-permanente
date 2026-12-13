# O que falta — estado completo

[English](whats-missing.md) · **Português**

Última atualização: 2026-12-13.

Documento vivo do **Stulua**: o que está pronto e provado, o que falta, por que
falta, o que desbloqueia cada item, o critério de pronto e a ordem de resolução.
Item sem prova fica pendente, mesmo que o código exista.

## 1. Resumo executivo

O Stulua roda Roblox Studio (Windows) no Linux via Vinegar/Wine, com Vulkan por
software, supervisão permanente, orçamento de hardware artificial do AvanT,
tela no navegador somente em localhost e empacotamento Docker local. A
personalização adiciona fuso horário e idioma.

Em uma frase: **o código está pronto e testado; login/edição reais e alguns
caminhos de integração ainda precisam de prova**.

## 2. Ambiente de referência

| Item | Valor |
|---|---|
| VM | Muse cloud, Ubuntu 24.04.5 LTS, x86_64 |
| CPU / RAM | 4 núcleos / 7,8 GB compartilhados |
| GPU / KVM | Nenhuma / ausente (renderização por software) |
| Persistência | Arquivos persistem; pacotes apt e processos somem quando a VM é substituída |
| Studio provado | 0.750.0.7502041 na tela de login, estável |
| Vinegar | 1.9.4 Flatpak, binário direto sem sandbox |
| Personalização | `~/.config/stulua/settings.json`, `STULUA_TIMEZONE`, `STULUA_LANGUAGE` |

## 3. Pronto e provado ✅

### 3.1 Studio abre no Linux
- [x] Vinegar via Flathub; `flatpak run` quebra no container (bubblewrap); o
      binário roda direto com as libs do runtime.
- [x] WebView desligado (`webview = ""`); login pelo navegador.
- [x] Renderer Vulkan sobre Lavapipe estável; DXVK crashava e não deve ser
      reativado.
- [x] Mesa/EGL do host via apt (o Lavapipe do runtime exige glibc mais nova).

### 3.2 Permanência
- [x] Supervisor Python: reinstala dependências, escreve config, sobe Xvfb,
      guarda de RAM (>=1,2 GB), restart com backoff.
- [x] systemd `stulua`: `Restart=always`, `MemoryMax=3G`, `MemoryHigh=2G`,
      `CPUQuota=200%`, `Nice=10`.
- [x] Perfil leve: tela 1280×720, Lavapipe 2 threads, Wine sem log, malloc
      enxuto.
- [x] Desligamento limpo: SIGTERM/SIGINT encerram Xvfb/Studio sem órfãos.
- [x] Rotação do log do supervisor em 5 MiB (`stulua.log.1`).

### 3.3 AvanT e hardware artificial
- [x] Supervisor pergunta `avant plan` antes de lançar (quando o binário
      existe); sem ele, vale a guarda de RAM.
- [x] `avant/stulua.hardware.json` (`avant.hardware/v1`): CPU e memória como
      fatias lógicas sobre capacidade medida; GPU de software explicitamente
      simulada.
- [x] Contrato validado ao carregar, com erro explícito (sem `assert` que
      desaparece com `python -O`).
- [x] Limite honesto: o AvanT não cria nem substitui RAM/CPU/GPU/VRAM.

### 3.4 Navegador local
- [x] x11vnc + noVNC somente em localhost, senha VNC fora do repo; HTTP 200 e
      handshake RFB com senha verificados.
- [x] Copiar/colar pelo noVNC com polling padrão de CLIPBOARD do x11vnc 0.9.17
      (a flag `-clipboard` não existe nessa versão e foi removida).
- [x] Escala no navegador; o framebuffer fica fixo em 1280×720 até reiniciar
      com outro `STULUA_SCREEN`.
- [x] Upload/download local de `.rbxl` (`stulua_files.py`, 127.0.0.1:6200,
      testado).
- [x] Servidor de arquivos com limite de tamanho, escrita atômica, recusa de
      symlink/caminho e token opcional (`X-Stulua-Token`).

### 3.5 Docker local
- [x] Dockerfile, compose (somente 127.0.0.1, 2 CPUs/3 GB, volume),
      entrypoint, docs e workflow de CI que constrói a imagem.
- [x] CI Docker verde na `main` antes desta revisão: run `49119635884`.
- [x] Build local executado nesta revisão: imagem `stulua:local`, 303 MB comprimida / 1,23 GB descomprimida,
      `docker build --network=host` concluído.
- [x] Container real: Vinegar/Flatpak instalado, Wine 11.22 baixado, Studio
      0.750.0.7502041 na tela de login, noVNC HTTP 200, RFB 003.008,
      upload/download `.rbxl` e `docker restart` saudável.
- [x] Correções do container: D-Bus de sistema privado quando `/run/dbus` falta,
      `/tmp/.X11-unix` modo 1777, remoção de socket/lock órfão do Xvfb e espera
      por um servidor X vivo antes do x11vnc.
- [x] `docker compose` em rede bridge criada pelo usuário: container saudável e
      host `127.0.0.1:6080` retornando HTTP 200. O noVNC escuta `0.0.0.0`
      apenas dentro do container (`STULUA_WEB_BIND`); o host continua
      publicando somente em loopback.
- [x] No mesmo teste de bridge, `STULUA_FILES_BIND=0.0.0.0` com publicação
      `127.0.0.1:6200`: `/healthz`, PUT/GET e DELETE de `.rbxl` funcionaram.

### 3.6 Sessões por pessoa
- [x] `stulua_sessions.py`: definição por pessoa com display, portas,
      HOME/prefixo Wine, fatia de hardware e fuso/idioma opcionais.
- [x] Guarda de RAM real; `create --queue` define a sessão antes de haver RAM
      e `start --wait-seconds` espera nos estados `queued`/`waiting`, sem
      overcommit.
- [x] Ciclo `create`/`start`/`stop`/`remove` com limpeza em falha.
- [x] Duas sessões reais ao mesmo tempo: `ana` em `:100`/6000/6100 e `bia` em
      `:101`/6001/6101, ambas com janelas reais do Studio e screenshots,
      parada limpa. Uma janela mostrou o fallback "Launch Failed / Login via
      Browser" enquanto a outra chegou ao QR de login; os dois processos do
      Studio e os displays estavam vivos.
- [x] `kombucha` e `versions` compartilhados por symlink; `prefixes` e
      `appdata` isolados por sessão.
- [x] Identidade de PID (`/proc/<pid>/stat` starttime) antes de sinalizar,
      para um PID reutilizado não matar processo alheio.
- [x] Lock `fcntl` no ciclo ler-modificar-salvar; `create`/`stop` concorrentes
      não se sobrescrevem nem duplicam índice.
- [x] Testes unitários de estado, índices, portas, capacidade, fila e reuso de
      PID.

### 3.7 Personalização
- [x] `stulua_settings.py` com fuso/idioma validados.
- [x] `stulua.py config` para ver/alterar; `--list-languages` e
      `--list-timezones`.
- [x] `status` e `status --json` mostram horário atual do Studio, fuso, locale
      e idioma.
- [x] `TZ`, `LANG`, `LC_ALL` e `LANGUAGE` exportados para Wine/Studio.
- [x] Fuso/idioma por sessão.
- [x] `STULUA_TIMEZONE` / `STULUA_LANGUAGE` no Docker salvos pelo entrypoint.
- [x] Testes de padrões, validação, save/load, override de ambiente e mapa de
      locale.

### 3.8 Qualidade e repositório
- [x] 89 testes (`pytest`) cobrindo supervisor, settings, sessões, servidor de
      arquivos e sanidade do repositório.
- [x] `ruff check .` e `shellcheck` limpos; `bash -n` nos scripts.
- [x] CI Python (3.11/3.13), shell e Docker.
- [x] README em inglês (padrão) + `README.pt.md`; docs em inglês e português,
      arquitetura, instalação, sessões, arquivos, updates, troubleshooting, ADR
      de áudio, SECURITY, CONTRIBUTING, CHANGELOG e AGENTS.
- [x] Units systemd renderizadas pelo `install.sh` para o usuário real.
- [x] Serviço `stulua-files` (o servidor existia, mas nada o iniciava).

## 4. Validação real ainda pendente 🟠

### 4.1 Login do dono
- Gustavo entra por "Login via Browser"; nenhuma senha no chat.
- Pronto quando: Studio logado, screenshot pós-login. Depende de RAM.

### 4.2 Edição real
- Abrir projeto, editar script/cena, salvar e reabrir. Só a tela de login foi
  provada; Toolbox sem WebView pode falhar; 3D pesado é lento sem GPU.
- Pronto quando: projeto de teste editado/salvo com registro do que funcionou e
  do que falhou. Depende de 4.1.

### 4.3 Binário do AvanT nesta VM
- Tentado neste passe: `g3stavo73/AvanT` retorna 404 e a busca de repositórios
  no GitHub não achou release/fonte correspondente; não há binário para
  instalar a partir deste workspace.
- Instalar a release ou compilar quando houver fonte disponível.
- Pronto quando: o log do supervisor mostrar o veredito do AvanT.
- O caminho `avant plan --cpu-cores 2 --ram-gb 2` já está ligado e testado com
  binários reais (`/bin/true` e `/bin/false`).

### 4.4 Áudio
- [x] Decisão registrada: fora do MVP — [ADR 0001](adr/0001-audio.pt.md).
- Motivo: RFB/noVNC não transportam áudio; exigiria uma segunda pilha
  (PulseAudio + WebRTC) sem GPU e sem caso de uso bloqueante.
- Revisitar se houver host com GPU/WebRTC ou necessidade concreta.

## 5. Segurança 🔐

- Nunca exponha a tela publicamente: quem alcança controla o Studio logado.
  Acesso local, com senha.
- Senhas nunca no repositório nem no chat.
- Portas 6080/5999/6200 sempre em 127.0.0.1; sem forward.
- Cada pessoa usa a própria conta Roblox e a própria sessão.
- Servidor de arquivos: extensões permitidas, limite de tamanho, escrita
  atômica, recusa de symlink/caminho e token opcional via
  `STULUA_FILES_TOKEN`.
- Container: `no-new-privileges`, `pids_limit`, teto de memória sem swap além
  do limite e porta publicada só em loopback.

## 6. Decisões (não reabrir sem motivo)

| Decisão | Motivo |
|---|---|
| Vulkan, nunca DXVK | DXVK crasha sobre Lavapipe |
| WebView desligado | Download falha; login pelo navegador |
| Vinegar direto, sem sandbox | Container bloqueia bubblewrap |
| Guarda de 1,2 GB de RAM | Studio já foi morto por OOM |
| Acesso somente local | Controle remoto da conta logada |
| Hardware artificial = orçamento | Nada de capacidade inventada |
| Sem áudio no MVP | RFB/noVNC não levam áudio; ver ADR 0001 |
| Sessão com HOME/prefixo Wine próprio | Isolar estado e login por pessoa |
| Update manual com rollback | Update silencioso em VM apertada derruba o Studio |
| Fuso/idioma por ambiente do processo | Wine/Studio herdam `TZ`, `LANG`, `LC_ALL`, `LANGUAGE`; a conta pode sobrepor a UI |
| Angius Linux não resolve | Wine dentro de VM, sem KVM |
| Futuro: guest Windows com Angius | Studio oficial em host com KVM |

## 7. Ordem de resolução

1. Liberar RAM → Studio abre sozinho.
2. Login (4.1) → edição (4.2).
3. Binário do AvanT (4.3) quando houver release ou código-fonte.
4. Áudio (4.4) só com necessidade concreta e host WebRTC/PulseAudio.

## 8. Registro da revisão (2026-12-13)

O que mudou nesta passada:

| Área | Mudança |
|---|---|
| Marca | Projeto renomeado para **Stulua**; arquivos, serviços, Docker, diretórios de estado e docs renomeados |
| Personalização | Settings de fuso/idioma, CLI, saída de status, override por sessão e env do Docker |
| Supervisor | Desligamento limpo, rotação de log, validação explícita, `deps`, `status --json`, `update` com rollback, display parametrizado |
| Sessões | Ciclo completo, fila (`--queue`/`--wait-seconds`), lock de estado, identidade de PID, índices/portas reutilizáveis, capacidade honesta, limpeza em falha, downloads Vinegar compartilhados |
| Docker | Compose bridge validado; `STULUA_WEB_BIND` interno com publicação loopback no host |
| Arquivos | Limite, escrita atômica, GET/DELETE, token opcional, recusa de symlink/caminho |
| systemd/install | Units `stulua`, `stulua-web`, `stulua-files` com `@USER@`/`@HOME@`/`@PROJECT@`/`@PYTHON@` |
| Docker | Novos módulos, `procps`, healthcheck, labels, `init`, `no-new-privileges`, limite de PIDs; D-Bus privado, X11 robusto e bind interno para bridge |
| Qualidade | 89 testes, `pyproject.toml`, `Makefile`, CI de testes/lint |
| Docs | README inglês (padrão) + português, docs EN/PT, ADR, SECURITY, CONTRIBUTING, CHANGELOG, AGENTS |

Prova desta revisão (Linux x86_64, com daemon Docker, Flatpak/Vinegar e Studio
real):

```
python3 -m pytest          -> 89 passed
ruff check .               -> All checks passed!
shellcheck install.sh stulua_web.sh docker-entrypoint.sh -> no warnings
bash -n install.sh stulua_web.sh docker-entrypoint.sh    -> ok
docker build               -> imagem stulua:local (303 MB comprimida / 1,23 GB descomprimida)
docker run                 -> Studio 0.750.0.7502041 na tela de login
curl 127.0.0.1:6080        -> HTTP 200; RFB 003.008
PUT/GET 127.0.0.1:6200     -> upload/download .rbxl ok
docker restart             -> container healthy; Xvfb e Studio voltaram
flatpak update + verify    -> Studio relançado e verificado
session ana + bia          -> :100/6000/6100 e :101/6001/6101; duas janelas do Studio
compose bridge             -> rede criada pelo usuário; 127.0.0.1:6080 HTTP 200
update --force-rollback    -> saída 2; commit addf1c36 restaurado e verificado
config                     -> America/Sao_Paulo / pt-BR -> TZ e pt_BR.UTF-8 no env
```

A CI anterior está registrada em `5a5b87c`: runs `49124004256` (CI) e
`49124004268` (Docker build). O commit desta revisão ainda precisa de CI após o
push.

O que **não** foi executado aqui: login real do dono, edição/salvamento de
projeto e o binário do AvanT. Nada disso é declarado como provado.

## 9. Como atualizar

Ao fechar um item: marque `[x]`, registre prova e data. Novo problema: adicione
na seção certa com sintoma, causa e critério de pronto.
