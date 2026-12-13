# AGENTS.md

**English** · [Português](AGENTS.pt.md)

Instructions for agents (human or AI) working in this repository.

## Commands

```bash
python3 -m pip install pytest ruff shellcheck-py
make check                     # ruff + shellcheck + pytest
python3 -m pytest -q           # quick suite
python3 -m compileall -q stulua.py stulua_sessions.py stulua_files.py stulua_settings.py
bash -n install.sh stulua_web.sh docker-entrypoint.sh
```

There are no external Python runtime dependencies.

## Invariants

1. **Localhost only.** noVNC 6080, VNC 5999 and files 6200 listen on
   `127.0.0.1`. Never publish on `0.0.0.0`.
2. **No invented capacity.** `avant/stulua.hardware.json` is a budget over
   measured capacity; do not create fictional CPU/RAM/GPU/VRAM.
3. **No secrets in the repository.** The VNC password is generated at runtime
   with mode 0600; the Roblox login belongs to the account owner.
4. **Vulkan, not DXVK.** DXVK crashes over Lavapipe.
5. **WebView disabled.** Login falls back to "Login via Browser".
6. **Direct Vinegar, no sandbox.** The container blocks bubblewrap.
7. **RAM guard.** Do not launch Studio without enough `MemAvailable`.
8. **Personalization is validated.** Timezones must be IANA or `system`;
   languages must be in the supported list.

## State honesty

- `docs/whats-missing.md` is the source of truth. An item without proof stays
  pending.
- Do not claim Docker, login, editing, sessions, update or personalization were
  validated without executing and recording the proof.
- When closing an item, mark `[x]` and note command/run/date.

## Where to change

| Change | File |
|---|---|
| Launch, RAM guard, update, settings CLI | `stulua.py` |
| Timezone/language | `stulua_settings.py` |
| Per-user sessions | `stulua_sessions.py` |
| Local upload/download | `stulua_files.py` |
| Browser screen | `stulua_web.sh` |
| Installation and units | `install.sh`, `systemd/*.service` |
| Container | `Dockerfile`, `compose.yaml`, `docker-entrypoint.sh` |
| Tests | `tests/` |
| State and decisions | `docs/whats-missing.md`, `docs/adr/` |

## Before finishing

- `make check` clean.
- `docs/whats-missing.md` updated if the state changed.
- No new port outside loopback.
- No state, log, password or Wine prefix added to git.
