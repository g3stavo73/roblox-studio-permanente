# Changelog

[English](CHANGELOG.md) · **Português**

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e
versionamento semântico.

## [2.0.0] — 2026-12-13

### Adicionado

- Projeto renomeado para **Stulua**; scripts, units systemd, imagem/volume
  Docker, diretórios de estado, variáveis de ambiente e documentação usam o novo
  nome.
- `stulua_settings.py`: fuso e idioma validados em
  `~/.config/stulua/settings.json`.
- `stulua.py config` para ver/alterar settings, com `--list-languages` e
  `--list-timezones`.
- `status` e `status --json` mostram horário do Studio, fuso, locale e idioma.
- Fuso/idioma aplicados ao Wine/Studio via `TZ`, `LANG`, `LC_ALL` e `LANGUAGE`.
- Override de fuso/idioma por sessão em `stulua_sessions.py create`.
- Suporte a `STULUA_TIMEZONE` e `STULUA_LANGUAGE` no entrypoint Docker.
- 81 testes, incluindo settings, servidor HTTP real, sessões e sanidade do
  repositório.
- README em inglês como padrão, com `README.pt.md`.
- Documentação em inglês e português para instalação, arquivos, sessões,
  updates, acesso pelo navegador, Docker, arquitetura, troubleshooting e status.

### Alterado

- Supervisor, sessões, servidor de arquivos e scripts shell reescritos em
  inglês.
- Módulos `studio_*` renomeados para `stulua.py`, `stulua_sessions.py`,
  `stulua_files.py` e `stulua_web.sh`.
- Serviços systemd renomeados para `stulua`, `stulua-web` e `stulua-files`.
- Estado movido para `~/.local/share/stulua/`; projetos para
  `~/.local/share/stulua/projects/`; sessões para
  `~/.local/share/stulua/sessions/`.
- Variáveis de ambiente usam o prefixo `STULUA_*`.
- Imagem, container e volume Docker usam o nome Stulua; usuário/home do
  container passaram para `stulua` / `/home/stulua`.
- Header de token do servidor de arquivos agora é `X-Stulua-Token`;
  `X-Studio-Token` continua aceito para clientes antigos.
- Schema de estado de sessão é `stulua.sessions/v1`; chaves antigas em
  português são lidas e convertidas.
- Caminho do contrato de hardware é `avant/stulua.hardware.json` (schema
  inalterado).

### Corrigido

- Flatpak em host/container sem D-Bus de sistema falhava com `Could not
  connect`; agora usa um barramento privado em `~/.local/share/stulua/dbus/`.
- Xvfb não subia em container sem `/tmp/.X11-unix` e falhava após restart com
  socket/lock órfão; o diretório é criado com modo 1777 e restos são removidos
  quando não há Xvfb vivo.
- `docker restart` podia morrer porque `stulua_web.sh` aceitava socket X morto;
  agora testa uma conexão real antes de subir o x11vnc.
- `install.sh` agora ativa os serviços renomeados `stulua` e informa o novo
  caminho da senha.

## [1.0.0] — 2026-12-13

Estado público inicial antes do rename para Stulua: supervisor do Roblox
Studio, sessões por pessoa, servidor local de arquivos, empacotamento Docker,
update com rollback, README em português/inglês e units systemd.
