# AGENTS.md

Instruções para agentes (humanos ou IA) que trabalham neste repositório.

## Comandos

```bash
python3 -m pip install pytest ruff shellcheck-py
make check                     # ruff + shellcheck + pytest
python3 -m pytest -q           # suíte rápida
python3 -m compileall -q studio_permanente.py studio_sessoes.py studio_arquivos.py
bash -n install.sh studio_web.sh docker-entrypoint.sh
```

Não há dependências Python externas em tempo de execução.

## Invariantes

1. **Localhost apenas.** noVNC 6080, VNC 5999 e arquivos 6200 escutam em
   `127.0.0.1`. Nunca publique em `0.0.0.0`.
2. **Nada de capacidade inventada.** `avant/studio.hardware.json` é orçamento
   sobre capacidade medida; não crie CPU/RAM/GPU/VRAM fictícias.
3. **Sem segredos no repositório.** Senha VNC é gerada em runtime com modo
   0600; login Roblox é do dono da conta.
4. **Vulkan, não DXVK.** DXVK crasha sobre Lavapipe.
5. **WebView desligado.** O login cai para "Login via Browser".
6. **Vinegar direto, sem sandbox.** O container bloqueia bubblewrap.
7. **Guarda de RAM.** Não lance o Studio sem `MemAvailable` suficiente.

## Honestidade de estado

- `docs/o-que-falta.md` é a fonte da verdade. Item sem prova fica pendente.
- Não afirme que Docker, login, edição, sessões ou update foram validados sem
  executar e registrar a prova.
- Ao fechar um item, marque `[x]` e anote comando/run/data.

## Onde mexer

| Mudança | Arquivo |
|---|---|
| Lançamento, guarda de RAM, update | `studio_permanente.py` |
| Sessões por pessoa | `studio_sessoes.py` |
| Upload/download local | `studio_arquivos.py` |
| Tela no navegador | `studio_web.sh` |
| Instalação e units | `install.sh`, `systemd/*.service` |
| Container | `Dockerfile`, `compose.yaml`, `docker-entrypoint.sh` |
| Testes | `tests/` |
| Estado e decisões | `docs/o-que-falta.md`, `docs/adr/` |

## Antes de concluir

- `make check` limpo.
- `docs/o-que-falta.md` atualizado se o estado mudou.
- Nenhuma porta nova fora de loopback.
- Nenhum arquivo de estado, log, senha ou prefixo Wine adicionado ao git.
