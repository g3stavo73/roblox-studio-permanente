# Stulua 🍇

[![CI](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml)
[![Docker build](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

[English](README.md) · **Português**

O Stulua mantém o **Roblox Studio** (Windows) rodando de forma permanente numa
VM Linux sem GPU, via [Vinegar](https://vinegarhq.org/) (Wine) com Vulkan por
software (Lavapipe). A tela fica disponível no navegador **somente em
localhost**. Se o Studio cair, o supervisor relança com backoff; se a VM
reiniciar, o systemd sobe tudo de novo.

> **Estado honesto:** o Studio abre e fica estável na tela de login
> (0.750.0.7502041). Login real, edição de projeto e build ainda **não** foram
> validados; o bloqueio atual é a RAM da VM. A lista completa, com critério de
> pronto e prova de cada item, está em
> [docs/whats-missing.pt.md](docs/whats-missing.pt.md).

## Como funciona

```mermaid
flowchart LR
  B[Navegador local] -->|HTTP 127.0.0.1:6080| N[noVNC / websockify]
  N -->|RFB 127.0.0.1:5999| V[x11vnc]
  V --> X[Xvfb :99]
  X --> S[Roblox Studio]
  S --> W[Vinegar / Wine]
  W --> L[Lavapipe / Vulkan]
  P[Supervisor] -->|sobe e monitora| X
  P -->|guarda de RAM + avant plan| S
  D[systemd] -->|Restart=always| P
  F[stulua_files.py :6200] -->|.rbxl / .rbxlx| U[Pasta de projetos]
  A[avant/stulua.hardware.json] --> P
```

O supervisor é Python 3, só biblioteca padrão. Ele verifica dependências,
escreve a config do Vinegar, sobe a tela virtual, pergunta ao AvanT se a fatia
de hardware cabe e só então lança o Studio. Os serviços systemd limitam CPU e
memória para o Studio nunca derrubar o resto da máquina.

## Começo rápido

### Docker (uso local)

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Abra <http://127.0.0.1:6080/vnc.html>. A senha VNC é gerada na primeira subida:

```bash
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

A porta é publicada **somente em 127.0.0.1**. Detalhes em
[docs/docker.pt.md](docs/docker.pt.md).

### GitHub Codespaces

Quando a VM local não tem RAM sobrando, abra o repositório num codespace:
**Code → Codespaces → Create codespace on main**. O devcontainer constrói a
mesma imagem e encaminha a porta 6080 em modo privado. Veja
[docs/codespaces.pt.md](docs/codespaces.pt.md) para o caminho da senha e os
limites.

### systemd (VM dedicada)

```bash
sudo bash install.sh
python3 stulua.py status
journalctl -u stulua -f
```

O instalador roda os serviços como o usuário que chamou o `sudo`, renderiza as
units com os caminhos reais e ativa `stulua`, `stulua-web` e `stulua-files`.

### Instalação, dependências e atualização

```bash
sudo python3 stulua.py deps      # pacotes do host (root)
python3 stulua.py install       # Vinegar + config (dono)
python3 stulua.py update --verify-seconds 40
```

`deps` instala Xvfb, x11vnc, websockify, noVNC, Flatpak, Mesa/Lavapipe, dbus,
ffmpeg e procps. `install` adiciona o Flathub, instala o Vinegar e escreve a
config com Vulkan e WebView desligado. Em hosts sem D-Bus de sistema, o
supervisor sobe um barramento privado para o Flatpak. Guia completo em
[docs/installation.pt.md](docs/installation.pt.md).

## Personalização

O Stulua tem um arquivo de configuração em `~/.config/stulua/settings.json`:

```bash
python3 stulua.py config
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
python3 stulua.py config --list-languages
python3 stulua.py config --list-timezones
```

- **Horário**: qualquer nome IANA (`America/Sao_Paulo`, `Europe/Lisbon`,
  `Asia/Tokyo`) ou `system` para herdar o host. O Stulua exporta `TZ` para o
  processo do Studio, então o relógio e os timestamps seguem esse fuso.
- **Idioma**: `en`, `pt-BR`, `pt-PT`, `es`, `fr`, `de`, `it`, `ja`, `ko`,
  `zh-CN`, `zh-TW`, `ru`. O Stulua exporta `LANG`, `LC_ALL` e `LANGUAGE` para
  o Wine/Studio. O idioma da conta Roblox ainda pode prevalecer na interface.
- `python3 stulua.py status` mostra o horário atual do Studio, o fuso e o
  idioma. `status --json` traz os mesmos dados para scripts.

No Docker, defina `STULUA_TIMEZONE` e `STULUA_LANGUAGE` no `compose.yaml` ou no
ambiente; o entrypoint salva os valores no volume antes de lançar.

## O que já está provado ✅

| Item | Prova |
|---|---|
| Studio abre no Linux sem GPU | Vinegar 1.9.4, Vulkan sobre Lavapipe, tela de login estável |
| Permanência | Supervisor + systemd `Restart=always`, backoff, guarda de RAM |
| Tela no navegador | x11vnc + noVNC em localhost, HTTP 200 e handshake RFB com senha |
| Arquivos de projeto | Upload/download local de `.rbxl`/`.rbxlx` em 127.0.0.1:6200 |
| Orçamento de hardware | `avant/stulua.hardware.json` validado e imposto por limites do sistema |
| Sessões por pessoa | Duas sessões reais ao mesmo tempo: `:100`/6000/6100 e `:101`/6001/6101, screenshots e parada limpa |
| Fila de sessões | `create --queue` + `start --wait-seconds`; sem overcommit, estados `queued`/`waiting` |
| Docker local | Imagem de 303 MB comprimida / 1,23 GB descomprimida, Studio real, noVNC 200 e restart saudável |
| Docker compose em bridge | Rede bridge criada pelo usuário, container saudável, host `127.0.0.1:6080` HTTP 200 |
| Update com rollback | Falha de verificação forçada retornou `2` e restaurou o commit anterior |
| Personalização | Fuso/locale aplicados ao ambiente do Studio; CLI de settings testada |

## O que falta 🟠

| Item | Estado |
|---|---|
| Login do dono e edição real | Nenhuma senha passa pelo repositório; falta o login e um projeto salvo |
| Áudio | Decisão registrada: fora do MVP ([ADR 0001](docs/adr/0001-audio.pt.md)) |
| Binário do AvanT na VM | O binário não é publicado aqui; a guarda de RAM/CPU continua como fallback |

A ordem de resolução e o critério de pronto de cada item estão em
[docs/whats-missing.pt.md](docs/whats-missing.pt.md).

## Componentes

| Arquivo | Papel |
|---|---|
| `stulua.py` | Supervisor: dependências, config, Xvfb, guarda de RAM, lançamento, backoff, status, screenshot, update/rollback, personalização |
| `stulua_sessions.py` | Sessões por pessoa: display, portas, HOME/prefixo Wine, fatia de hardware e fuso/idioma próprios |
| `stulua_files.py` | HTTP local para upload/download de projetos, com limite de tamanho e token opcional |
| `stulua_settings.py` | Configuração de fuso/idioma, validação e ambiente dos processos filhos |
| `stulua_web.sh` | x11vnc + noVNC/websockify, somente localhost |
| `install.sh` | Dependências, Vinegar e units systemd renderizadas para o usuário real |
| `systemd/*.service` | Serviços permanentes com teto de memória, CPU e `Nice` |
| `avant/stulua.hardware.json` | Contrato `avant.hardware/v1`: fatias lógicas + GPU de software simulada |
| `tests/` | 89 testes: supervisor, settings, sessões, servidor de arquivos e sanidade do repo |

## Sessões por pessoa

Cada sessão ganha display (`:100+`), portas VNC/web (`6000+`/`6100+`), HOME,
prefixo Wine e fuso/idioma opcionais. A criação é recusada quando a RAM real
não cabe outra sessão — nada de capacidade inventada. Use `--queue` para
definir antes de haver RAM e `start --wait-seconds N` para esperar na fila.

```bash
python3 stulua_sessions.py capacity
python3 stulua_sessions.py create ana --timezone America/Sao_Paulo --language pt-BR
python3 stulua_sessions.py start ana      # http://127.0.0.1:6100/vnc.html
python3 stulua_sessions.py create bia --queue
python3 stulua_sessions.py start bia --wait-seconds 300
python3 stulua_sessions.py status
python3 stulua_sessions.py stop ana
python3 stulua_sessions.py remove ana --data
```

Guia completo em [docs/sessions.pt.md](docs/sessions.pt.md).

## Arquivos de projeto

O servidor local em `127.0.0.1:6200` sobe com o systemd (`stulua-files`) ou com
o container. Ele aceita `.rbxl`, `.rbxlx`, `.rbxm` e `.rbxmx`:

```bash
curl -X PUT --data-binary @jogo.rbxl http://127.0.0.1:6200/jogo.rbxl
curl -O http://127.0.0.1:6200/jogo.rbxl
curl 'http://127.0.0.1:6200/?json=1'
```

Limite padrão de 256 MiB, escrita atômica, recusa de symlink/caminho e token
opcional (`STULUA_FILES_TOKEN`, header `X-Stulua-Token`). Detalhes em
[docs/files.pt.md](docs/files.pt.md).

## Atualizações com rollback

```bash
python3 stulua.py update --verify-seconds 90
```

O comando guarda o commit atual do Vinegar, atualiza, valida e volta para a
última versão boa se o Studio não permanecer vivo. Códigos de saída: `0`
atualizado e verificado, `2` revertido, `1` falha sem volta. Detalhes em
[docs/updates.pt.md](docs/updates.pt.md).

## Segurança

- Tudo escuta em `127.0.0.1`: noVNC (6080), VNC (5999) e arquivos (6200).
- Quem alcança a tela controla o Studio logado. Nunca exponha sem túnel HTTPS
  e autenticação na frente — ver [docs/browser-access.pt.md](docs/browser-access.pt.md).
- Senhas nunca ficam no repositório nem no chat; a senha VNC é gerada localmente
  com permissão `600`.
- O servidor de arquivos aceita só extensões de projeto, tem limite de tamanho,
  escrita atômica e recusa symlinks. `STULUA_FILES_TOKEN` adiciona um token.
- Cada pessoa usa a própria conta Roblox e a própria sessão.

## Limites honestos

- Renderização por software: abre e edita scripts, mas 3D pesado é lento.
- Sem WebView, páginas internas (Toolbox etc.) podem não carregar.
- Copiar/colar depende do polling padrão do x11vnc; o framebuffer é fixo e o
  noVNC apenas escala a imagem.
- O idioma da interface Roblox pode seguir a conta, não só o `LANG`; o Stulua
  configura o locale e o fuso do processo, o máximo que um wrapper Wine faz.
- Sem áudio no MVP.
- Vinegar é projeto da comunidade, não oficial da Roblox.
- Hardware artificial é **orçamento sobre capacidade real**, nunca capacidade
  inventada.
- O slug do repositório GitHub ainda é `roblox-studio-permanente`; o projeto
  se chama Stulua.

## Desenvolvimento

```bash
python3 -m pip install pytest ruff shellcheck-py
make check          # ruff + shellcheck + pytest
make docker         # build da imagem
```

## Documentação

- [O que falta](docs/whats-missing.pt.md) — estado, bloqueios e critério de pronto
- [Arquitetura](docs/architecture.pt.md) — fluxo, portas, diretórios de estado
- [Instalação](docs/installation.pt.md) — deps, install, update e systemd
- [Sessões](docs/sessions.pt.md) — uso, capacidade e isolamento
- [Arquivos](docs/files.pt.md) — upload/download local e limites
- [Atualizações](docs/updates.pt.md) — update e rollback
- [Acesso pelo navegador](docs/browser-access.pt.md) — túnel e autenticação
- [Docker](docs/docker.pt.md) — uso e segurança
- [Codespaces](docs/codespaces.pt.md) — fallback grátis de 8 GB, porta 6080 privada
- [Solução de problemas](docs/troubleshooting.pt.md) — falhas conhecidas
- [Segurança](SECURITY.pt.md) — modelo de ameaça
- [Contribuição](CONTRIBUTING.pt.md) — estilo e verificação
- [Changelog](CHANGELOG.pt.md)

Feito para o ecossistema Luna. Licença MIT.
