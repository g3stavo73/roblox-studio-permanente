# AGENTS.md

[English](AGENTS.md) · **Português**

Instruções para agentes (humanos ou IA) que trabalham neste repositório.

## Comandos

```bash
python3 -m pip install pytest ruff shellcheck-py
make check                     # ruff + shellcheck + pytest
python3 -m pytest -q           # suíte rápida
python3 -m compileall -q stulua.py stulua_sessions.py stulua_files.py stulua_settings.py
bash -n install.sh stulua_web.sh docker-entrypoint.sh
```

Não há dependências Python externas em tempo de execução.

## Invariantes

1. **Localhost apenas.** noVNC 6080, VNC 5999 e arquivos 6200 escutam em
   `127.0.0.1`. Nunca publique em `0.0.0.0`.
2. **Nada de capacidade inventada.** `avant/stulua.hardware.json` é orçamento
   sobre capacidade medida; não crie CPU/RAM/GPU/VRAM fictícias.
3. **Sem segredos no repositório.** Senha VNC é gerada em runtime com modo
   0600; login Roblox é do dono da conta.
4. **Vulkan, não DXVK.** DXVK crasha sobre Lavapipe.
5. **WebView desligado.** O login cai para "Login via Browser".
6. **Vinegar direto, sem sandbox.** O container bloqueia bubblewrap.
7. **Guarda de RAM.** Não lance o Studio sem `MemAvailable` suficiente.
8. **Personalização validada.** Fuso precisa ser IANA ou `system`; idioma
   precisa estar na lista suportada.

## Honestidade de estado

- `docs/whats-missing.md` é a fonte da verdade. Item sem prova fica pendente.
- Não afirme que Docker, login, edição, sessões, update ou personalização foram
  validados sem executar e registrar a prova.
- Ao fechar um item, marque `[x]` e anote comando/run/data.

## Onde mexer

| Mudança | Arquivo |
|---|---|
| Lançamento, guarda de RAM, update, CLI de settings | `stulua.py` |
| Fuso/idioma | `stulua_settings.py` |
| Sessões por pessoa | `stulua_sessions.py` |
| Upload/download local | `stulua_files.py` |
| Tela no navegador | `stulua_web.sh` |
| Instalação e units | `install.sh`, `systemd/*.service` |
| Container | `Dockerfile`, `compose.yaml`, `docker-entrypoint.sh` |
| Testes | `tests/` |
| Estado e decisões | `docs/whats-missing.md`, `docs/adr/` |

## Antes de concluir

- `make check` limpo.
- `docs/whats-missing.md` atualizado se o estado mudou.
- Nenhuma porta nova fora de loopback.
- Nenhum arquivo de estado, log, senha ou prefixo Wine adicionado ao git.
