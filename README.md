# Roblox Studio Permanente 🍇

[![CI](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml)
[![Docker build](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

**Português** · [English](README.en.md)

Mantém o **Roblox Studio** (Windows) rodando de forma permanente numa VM Linux
sem GPU, via [Vinegar](https://vinegarhq.org/) (Wine) com Vulkan por software
(Lavapipe). A tela fica disponível no navegador **somente em localhost**. Se o
Studio cair, o supervisor relança com backoff; se a VM reiniciar, o systemd
sobe tudo de novo.

> **Estado honesto:** o Studio abre e fica estável na tela de login
> (0.750.0.7502041). Login real, edição de projeto e build ainda **não** foram
> validados; o bloqueio atual é a RAM da VM. A lista completa, com critério de
> pronto e prova de cada item, está em
> [docs/o-que-falta.md](docs/o-que-falta.md).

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
  F[studio_arquivos.py :6200] -->|.rbxl / .rbxlx| U[Pasta de projetos]
  A[avant/studio.hardware.json] --> P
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
docker compose exec studio cat /home/studio/.local/share/studio-permanente/web-password.txt
```

A porta é publicada **somente em 127.0.0.1**. Detalhes em
[docs/docker-local.md](docs/docker-local.md).

### systemd (VM dedicada)

```bash
sudo bash install.sh
python3 studio_permanente.py status
journalctl -u roblox-studio -f
```

O instalador roda os serviços como o usuário que chamou o `sudo`, renderiza as
units com os caminhos reais e ativa `roblox-studio`, `studio-web` e
`studio-arquivos`.

## O que já está provado ✅

| Item | Prova |
|---|---|
| Studio abre no Linux sem GPU | Vinegar 1.9.4, renderer Vulkan sobre Lavapipe, tela de login estável |
| Permanência | Supervisor + systemd `Restart=always`, backoff, guarda de RAM |
| Tela no navegador | x11vnc + noVNC em localhost, HTTP 200 e handshake RFB com senha |
| Arquivos de projeto | Upload/download local de `.rbxl`/`.rbxlx` em 127.0.0.1:6200 |
| Orçamento de hardware | `avant/studio.hardware.json` validado e imposto por limites do sistema |
| Base de sessões | Ciclo de vida, fila por RAM e portas isoladas (testes unitários) |

## O que falta 🟠

| Item | Estado |
|---|---|
| RAM da VM liberar | Bloqueio imediato: ~140–250 MB livres, mínimo 1,2 GB |
| Login do dono e edição real | Aguarda RAM; nenhuma senha passa pelo repositório |
| Sessões completas com Studio real | Código pronto; falta teste de integração na VM |
| Áudio | Decisão registrada: fora do MVP ([ADR 0001](docs/adr/0001-audio.md)) |
| Update com rollback | Implementado; falta exercitar contra flatpak real |
| Binário do AvanT na VM | Instalar release ou compilar quando houver folga de RAM |

A ordem de resolução e o critério de pronto de cada item estão em
[docs/o-que-falta.md](docs/o-que-falta.md).

## Componentes

| Arquivo | Papel |
|---|---|
| `studio_permanente.py` | Supervisor: dependências, config, Xvfb, guarda de RAM, lançamento, backoff, status, screenshot, update/rollback |
| `studio_sessoes.py` | Sessões por pessoa: display, portas, HOME/prefixo Wine e fatia de hardware próprios |
| `studio_arquivos.py` | HTTP local para upload/download de projetos, com limite de tamanho e token opcional |
| `studio_web.sh` | x11vnc + noVNC/websockify, somente localhost |
| `install.sh` | Dependências, Vinegar e units systemd renderizadas para o usuário real |
| `systemd/*.service` | Serviços permanentes com teto de memória, CPU e `Nice` |
| `avant/studio.hardware.json` | Contrato `avant.hardware/v1`: fatias lógicas + GPU de software simulada |
| `tests/` | 64 testes: supervisor, sessões, servidor de arquivos e sanidade do repo |

## Sessões por pessoa

Cada sessão ganha display (`:100+`), portas VNC/web (`6000+`/`6100+`), HOME e
prefixo Wine próprios. A criação é recusada quando a RAM real não cabe outra
sessão — nada de capacidade inventada.

```bash
python3 studio_sessoes.py capacidade
python3 studio_sessoes.py criar ana
python3 studio_sessoes.py iniciar ana      # http://127.0.0.1:6100/vnc.html
python3 studio_sessoes.py parar ana
python3 studio_sessoes.py remover ana --dados
```

Guia completo em [docs/sessoes.md](docs/sessoes.md).

## Atualizações com rollback

```bash
python3 studio_permanente.py update --verify-seconds 90
```

O comando guarda o commit atual do Vinegar, atualiza, valida e volta para a
última versão boa se o Studio não permanecer vivo. Códigos de saída: `0`
atualizado e verificado, `2` revertido, `1` falha sem volta. Detalhes em
[docs/atualizacoes.md](docs/atualizacoes.md).

## Segurança

- Tudo escuta em `127.0.0.1`: noVNC (6080), VNC (5999) e arquivos (6200).
- Quem alcança a tela controla o Studio logado. Nunca exponha sem túnel HTTPS
  e autenticação na frente — ver [docs/acesso-navegador.md](docs/acesso-navegador.md).
- Senhas nunca ficam no repositório nem no chat; a senha VNC é gerada localmente
  com permissão `600`.
- O servidor de arquivos aceita só extensões de projeto, tem limite de tamanho,
  escrita atômica e recusa symlinks. `STUDIO_FILES_TOKEN` adiciona um token.
- Cada pessoa usa a própria conta Roblox e a própria sessão.

## Limites honestos

- Renderização por software: abre e edita scripts, mas 3D pesado é lento.
- Sem WebView, páginas internas (Toolbox etc.) podem não carregar.
- Sem áudio no MVP.
- Vinegar é projeto da comunidade, não oficial da Roblox.
- Hardware artificial é **orçamento sobre capacidade real**, nunca capacidade
  inventada.

## Desenvolvimento

```bash
python3 -m pip install pytest ruff shellcheck-py
make check          # ruff + shellcheck + pytest
make docker         # build da imagem
```

## Documentação

- [O que falta](docs/o-que-falta.md) — estado, bloqueios e critério de pronto
- [Arquitetura](docs/arquitetura.md) — fluxo, portas, diretórios de estado
- [Sessões](docs/sessoes.md) — uso, capacidade e isolamento
- [Atualizações](docs/atualizacoes.md) — update e rollback
- [Acesso pelo navegador](docs/acesso-navegador.md) — túnel e autenticação
- [Docker local](docs/docker-local.md) — uso e segurança
- [Solução de problemas](docs/troubleshooting.md) — falhas conhecidas
- [Segurança](SECURITY.md) — modelo de ameaça
- [Contribuição](CONTRIBUTING.md) — estilo e verificação
- [Changelog](CHANGELOG.md)

Feito para o ecossistema Luna. Licença MIT.
