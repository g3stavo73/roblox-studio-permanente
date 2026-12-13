# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e versionamento semântico.

## [Não lançado] — 2026-12-13

### Adicionado

- Ciclo de vida completo de sessões por pessoa: `iniciar`, `parar`,
  `remover`, `status` e `capacidade`, com display, portas, HOME/prefixo Wine e
  senha VNC próprios.
- `studio_permanente.py update [--verify-seconds N]` com rollback para o commit
  anterior do Vinegar e códigos de saída documentados.
- `studio_permanente.py deps` (dependências do host como root) e
  `status --json`.
- Servidor de arquivos: download (`GET /<arquivo>`), `DELETE`, listagem JSON
  (`/?json=1`), `healthz`, limite de tamanho, escrita atômica, token opcional e
  recusa de symlink/caminho com barra.
- `systemd/studio-arquivos.service`.
- 64 testes de `pytest` (supervisor, sessões, servidor HTTP real e sanidade do
  repositório).
- `pyproject.toml` (pytest + ruff), `Makefile` e CI de Python/shell.
- README em inglês, `docs/arquitetura.md`, `docs/sessoes.md`,
  `docs/atualizacoes.md`, `docs/troubleshooting.md`, ADR de áudio,
  `SECURITY.md`, `CONTRIBUTING.md`, `AGENTS.md` e este changelog.

### Alterado

- Units systemd agora são templates (`@USER@`, `@HOME@`, `@PROJECT@`, `@PYTHON@`) e
  `install.sh` renderiza com o usuário real.
- Supervisor encerra Xvfb/Studio em SIGTERM/SIGINT, rotaciona o log em 5 MiB e
  valida o contrato de hardware com erros explícitos.
- `vinegar_env`, `launch`, `ensure_display` e `ensure_config` aceitam HOME e
  display, permitindo sessões isoladas.
- Dockerfile: novos módulos, `procps`, healthcheck, labels OCI.
- Compose: `init`, `no-new-privileges`, `pids_limit`, `shm_size`,
  `memswap_limit` e `stop_grace_period`.
- `studio_web.sh` valida binários, espera o socket com timeout e limpa os
  processos ao sair.
- Documentação de estado (`docs/o-que-falta.md`) reescrita com prova e
  pendências reais.

### Corrigido

- Caminho `/home/hatch` fixo nas units, que quebrava a instalação em qualquer
  outra máquina/usuário.
- Processos Xvfb/Studio órfãos quando o serviço recebia SIGTERM.
- Servidor de arquivos sem limite de tamanho, sem escrita atômica e sem defesa
  contra symlink.
- Servidor de arquivos existia mas nenhum serviço o iniciava.
