# Per-user sessions

**English** · [Português](sessions.pt.md)

Each person can have their own session: separate virtual display, ports,
HOME/Wine prefix, artificial-hardware slice and optional timezone/language. The
goal is state isolation and an honest queue — if real RAM cannot fit another
session, creation is refused.

## Usage

```bash
python3 stulua_sessions.py capacity
python3 stulua_sessions.py create ana --timezone America/Sao_Paulo --language pt-BR
python3 stulua_sessions.py start ana
# open http://127.0.0.1:6100/vnc.html
python3 stulua_sessions.py status
python3 stulua_sessions.py stop ana
python3 stulua_sessions.py remove ana --data
```

`list` shows definitions; `status` shows live processes and effective settings;
`capacity` shows how many sessions fit right now.

## What each session gets

| Resource | First session | Second session |
|---|---|---|
| X display | `:100` | `:101` |
| VNC | 127.0.0.1:6000 | 127.0.0.1:6001 |
| noVNC | 127.0.0.1:6100 | 127.0.0.1:6101 |
| HOME / Wine prefix | `.../sessions/ana` | `.../sessions/bia` |
| Hardware | 2 threads / 2 GiB (budget) | same |
| Timezone/language | global or per-session | global or per-session |

The main system session stays on `:99` / 5999 / 6080. Indexes are reused when a
session is removed.

Vinegar is installed once in the owner's real HOME. Each session reuses that
Flatpak installation but has its own `HOME`, Vinegar config and Wine prefix.
`kombucha` and `versions` are symlinked from the global HOME to avoid
downloading Wine/Studio again; `prefixes` and `appdata` stay inside the session.

## Personalization per session

`create` accepts `--timezone` and `--language`; when omitted, the session
inherits the global settings from `~/.config/stulua/settings.json`. At start
time, the session builds an effective `Settings` object and passes it to
`stulua.launch()`, which exports `TZ`, `LANG`, `LC_ALL` and `LANGUAGE` to Studio.

## Capacity

`RAM_PER_SESSION_MB` (default 1200, adjustable with `STULUA_SESSION_RAM_MB`)
defines the minimum per session. The rule is:

```
MemAvailable >= RAM_PER_SESSION_MB * (active_sessions + 1)
```

If the condition fails, `create` and `start` return an error with the explicit
calculation. There is no overcommit: the number of active sessions is never
higher than real RAM allows.

## State

`~/.local/share/stulua/sessions/sessions.json`:

```json
{
  "schema": "stulua.sessions/v1",
  "sessions": {
    "ana": {
      "name": "ana",
      "index": 0,
      "display": ":100",
      "vnc_port": 6000,
      "web_port": 6100,
      "hardware": {"cpu_units": 2, "ram_gb": 2, "gpu": "simulated"},
      "home": "/home/ana/.local/share/stulua/sessions/ana",
      "state": "active",
      "timezone": "America/Sao_Paulo",
      "language": "pt-BR"
    }
  }
}
```

Old files (without `schema`, or with Portuguese keys such as `sessoes`, `nome`,
`definida`/`ativa`) are read and converted. `pids.json` inside the session HOME
tracks live processes for `stop`.

## Lifecycle

`start` does, in order:

1. checks RAM and ports;
2. writes the Vinegar config in the session HOME;
3. starts Xvfb for the session display;
4. generates the session VNC password (0600);
5. starts `x11vnc` and `websockify` bound to `127.0.0.1`;
6. launches Studio via Vinegar with that HOME, display and effective settings.

If any step fails, processes already started are terminated.

`stop` sends `SIGTERM` to each process group, waits 8 s and uses `SIGKILL` if
needed. `remove --data` also deletes the HOME/Wine prefix.

## Validated live

The `ana` session was created and started with display `:100`, VNC `6000`, web
`6100` and hardware `{cpu_units: 2, ram_gb: 2, gpu: simulated}`. Real Studio
opened, the session was stopped and restarted without orphan processes, and
`kombucha`/`versions` symlinks pointed to the global HOME while
`appdata`/`prefixes` stayed inside the session.

A test with **two** sessions at the same time or in the queue is still pending;
this VM's capacity is one active session at a time.

## Honest limits

- This VM capacity is **1 active session at a time** with real Studio; the code
  allows more only when measured RAM permits.
- Each session has its own Roblox login; sharing an account violates the
  platform rules.
- The two-real-Studio integration test has not been executed on this VM (see
  [whats-missing.md](whats-missing.md), item 6.2).
