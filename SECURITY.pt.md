# Segurança

[English](SECURITY.md) · **Português**

## Versões suportadas

Apenas a `main` recebe correções. Não há releases versionadas deste projeto
além do histórico do repositório.

## Modelo de ameaça

O ativo principal é a **sessão Roblox logada**. Quem alcança a tela ou o
servidor de arquivos controla o Studio e os projetos da conta ativa.

| Ativo | Onde vive | Proteção |
|---|---|---|
| Senha VNC | `~/.local/share/stulua/vncpass` (0600) | Gerada localmente, nunca no repo |
| Sessão Roblox | Prefixo Wine do usuário | Login individual pelo navegador |
| Projetos `.rbxl` | `~/.local/share/stulua/projects` (0700) | Servidor local, extensões e limite |
| Token de arquivos | `STULUA_FILES_TOKEN` (opcional) | Comparação em tempo constante |

## Propriedades garantidas

- noVNC (6080), VNC (5999) e arquivos (6200) escutam **somente** em
  `127.0.0.1` no host. Dentro de um container bridge, `STULUA_WEB_BIND` /
  `STULUA_FILES_BIND` podem ser `0.0.0.0`, mas a porta do host continua
  publicada só em `127.0.0.1`.
- O servidor de arquivos rejeita caminhos com barra, `..`, symlinks e
  extensões fora de `.rbxl/.rbxlx/.rbxm/.rbxmx`.
- Uploads têm limite (`STULUA_FILES_MAX_BYTES`, padrão 256 MiB), são gravados
  em arquivo temporário e movidos atomicamente.
- O container usa `no-new-privileges`, limite de PIDs e teto de memória.
- O supervisor não aceita senha, token ou login por argumento.

## Não objetivos

- Não há autenticação forte no VNC além da senha; exposição externa exige
  túnel HTTPS + autenticação na frente (Cloudflare Access ou equivalente).
- Não há sandbox entre sessões além de HOME/display/portas separados; todas
  rodam com o mesmo usuário do sistema.
- Não há assinatura de artefatos nem SBOM.
- Não há proteção contra alguém com acesso local à máquina: quem é root lê a
  senha VNC e o prefixo Wine.

## Checklist do operador

1. Nunca publique 6080/5999/6200 em `0.0.0.0`.
2. Use túnel HTTPS com autenticação antes de qualquer acesso remoto.
3. Cada pessoa usa a própria conta Roblox e a própria sessão.
4. Se `STULUA_FILES_TOKEN` estiver definido, use o header `X-Stulua-Token`.
5. Revise `journalctl -u stulua` e o log local após atualizações.

## Relatar vulnerabilidade

Abra um **GitHub Security Advisory privado** em
<https://github.com/g3stavo73/roblox-studio-permanente/security/advisories/new>.
Não publique detalhes exploráveis em issue pública antes da correção.
