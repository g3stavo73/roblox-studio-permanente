# Stulua 🍇

[![CI](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml)
[![Docker build](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**English** · [Português](README.pt.md)

Stulua keeps **Roblox Studio** (Windows) running permanently on a headless
Linux VM without a GPU, using [Vinegar](https://vinegarhq.org/) (Wine) with
software Vulkan (Lavapipe). The screen is served to a browser on **localhost
only**. If Studio crashes, the supervisor relaunches it with backoff; if the VM
reboots, systemd starts everything again.

> **Honest status:** Studio opens and stays stable on the login screen
> (0.750.0.7502041). Real login, project editing and building are **not** yet
> validated; the current blocker is VM RAM. The full list, with acceptance
> criteria and proof for each item, is in
> [docs/whats-missing.md](docs/whats-missing.md).

## How it works

```mermaid
flowchart LR
  B[Local browser] -->|HTTP 127.0.0.1:6080| N[noVNC / websockify]
  N -->|RFB 127.0.0.1:5999| V[x11vnc]
  V --> X[Xvfb :99]
  X --> S[Roblox Studio]
  S --> W[Vinegar / Wine]
  W --> L[Lavapipe / Vulkan]
  P[Supervisor] -->|starts and watches| X
  P -->|RAM guard + avant plan| S
  D[systemd] -->|Restart=always| P
  F[stulua_files.py :6200] -->|.rbxl / .rbxlx| U[Project folder]
  A[avant/stulua.hardware.json] --> P
```

The supervisor is Python 3, standard library only. It checks dependencies,
writes the Vinegar config, starts the virtual display, asks AvanT whether the
hardware slice fits, and only then launches Studio. systemd units cap CPU and
memory so Studio cannot take the rest of the machine down.

## Quick start

### Docker (local use)

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Open <http://127.0.0.1:6080/vnc.html>. The VNC password is generated on first
start:

```bash
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

The port is published on **127.0.0.1 only**. See [docs/docker.md](docs/docker.md).

### GitHub Codespaces

When the local VM cannot spare the RAM, open the repository in a codespace:
**Code → Codespaces → Create codespace on main**. The devcontainer builds the
same image and forwards port 6080 privately. See
[docs/codespaces.md](docs/codespaces.md) for the password path and limits.

### systemd (dedicated VM)

```bash
sudo bash install.sh
python3 stulua.py status
journalctl -u stulua -f
```

The installer runs the services as the user who called `sudo`, renders the
units with real paths, and enables `stulua`, `stulua-web` and `stulua-files`.

### Install, dependencies and update

```bash
sudo python3 stulua.py deps      # host packages (root)
python3 stulua.py install       # Vinegar + config (owner)
python3 stulua.py update --verify-seconds 40
```

`deps` installs Xvfb, x11vnc, websockify, noVNC, Flatpak, Mesa/Lavapipe, dbus,
ffmpeg and procps. `install` adds Flathub, installs Vinegar and writes the
config with Vulkan and WebView disabled. On hosts without a system D-Bus, the
supervisor starts a private bus for Flatpak. Full guide in
[docs/installation.md](docs/installation.md).

## Personalization

Stulua has a small settings file at `~/.config/stulua/settings.json`:

```bash
python3 stulua.py config
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
python3 stulua.py config --list-languages
python3 stulua.py config --list-timezones
```

- **Timezone**: any IANA name (`America/Sao_Paulo`, `Europe/Lisbon`,
  `Asia/Tokyo`) or `system` to inherit the host. Stulua exports `TZ` to the
  Studio process, so its clock and timestamps follow that timezone.
- **Language**: `en`, `pt-BR`, `pt-PT`, `es`, `fr`, `de`, `it`, `ja`, `ko`,
  `zh-CN`, `zh-TW`, `ru`. Stulua exports `LANG`, `LC_ALL` and `LANGUAGE` to
  Wine/Studio. Roblox account language can still override the in-game UI.
- `python3 stulua.py status` prints the current Studio time, timezone and
  language. `status --json` includes the same data for scripts.

In Docker, set `STULUA_TIMEZONE` and `STULUA_LANGUAGE` in `compose.yaml` or the
environment; the entrypoint saves them into the volume before launching.

## Proven ✅

| Item | Evidence |
|---|---|
| Studio opens on Linux without GPU | Vinegar 1.9.4, Vulkan over Lavapipe, stable login screen |
| Permanence | Supervisor + systemd `Restart=always`, backoff, RAM guard |
| Browser screen | x11vnc + noVNC on localhost, HTTP 200 and password RFB handshake |
| Project files | Local upload/download of `.rbxl`/`.rbxlx` on 127.0.0.1:6200 |
| Hardware budget | `avant/stulua.hardware.json` validated and enforced by system limits |
| Per-user sessions | Two real sessions at once: `:100`/6000/6100 and `:101`/6001/6101, screenshots, clean stop |
| Session queue | `create --queue` + `start --wait-seconds`; no overcommit, states `queued`/`waiting` |
| Local Docker | 303 MB compressed / 1.23 GB uncompressed image, real Studio, noVNC 200, healthy restart |
| Docker compose on bridge | User-defined bridge network, healthy container, host `127.0.0.1:6080` HTTP 200 |
| Update with rollback | Forced verification failure returned `2` and the previous commit was restored |
| Personalization | Timezone/locale applied to the Studio environment; settings CLI tested |

## Missing 🟠

| Item | Status |
|---|---|
| Owner login and real editing | No password goes through the repo; login and a saved project still pending |
| Audio | Decided out of MVP scope ([ADR 0001](docs/adr/0001-audio.md)) |
| AvanT binary on the VM | The binary is not published here; the RAM/CPU guard remains the fallback |

Resolution order and acceptance criteria are in
[docs/whats-missing.md](docs/whats-missing.md).

## Components

| File | Role |
|---|---|
| `stulua.py` | Supervisor: dependencies, config, Xvfb, RAM guard, launch, backoff, status, screenshot, update/rollback, personalization |
| `stulua_sessions.py` | Per-user sessions: own display, ports, HOME/Wine prefix, hardware slice, timezone/language overrides |
| `stulua_files.py` | Local HTTP upload/download of projects, size cap and optional token |
| `stulua_settings.py` | Timezone/language settings, validation and child-process environment |
| `stulua_web.sh` | x11vnc + noVNC/websockify, localhost only |
| `install.sh` | Dependencies, Vinegar and systemd units rendered for the real user |
| `systemd/*.service` | Permanent services with memory, CPU and `Nice` caps |
| `avant/stulua.hardware.json` | `avant.hardware/v1` contract: logical slices + simulated software GPU |
| `tests/` | 89 tests: supervisor, settings, sessions, file server and repo sanity |

## Per-user sessions

Each session gets its own display (`:100+`), VNC/web ports (`6000+`/`6100+`),
HOME, Wine prefix and optional timezone/language. Creation is refused when
real RAM cannot fit another session — no invented capacity. Use `--queue` to
define a session before RAM is available and `start --wait-seconds N` to wait
in the queue instead of failing.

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

Full guide in [docs/sessions.md](docs/sessions.md).

## Project files

The local server on `127.0.0.1:6200` runs through systemd (`stulua-files`) or
the container. It accepts `.rbxl`, `.rbxlx`, `.rbxm` and `.rbxmx`:

```bash
curl -X PUT --data-binary @game.rbxl http://127.0.0.1:6200/game.rbxl
curl -O http://127.0.0.1:6200/game.rbxl
curl 'http://127.0.0.1:6200/?json=1'
```

Default limit 256 MiB, atomic writes, symlink/path rejection and an optional
token (`STULUA_FILES_TOKEN`, header `X-Stulua-Token`). Details in
[docs/files.md](docs/files.md).

## Updates with rollback

```bash
python3 stulua.py update --verify-seconds 90
```

The command records the current Vinegar commit, updates, verifies, and returns
to the last good version if Studio does not stay alive. Exit codes: `0` updated
and verified, `2` rolled back, `1` unrecoverable failure. See
[docs/updates.md](docs/updates.md).

## Security

- Everything listens on `127.0.0.1`: noVNC (6080), VNC (5999) and files (6200).
- Whoever reaches the screen controls the logged-in Studio. Never expose it
  without an HTTPS tunnel and authentication in front — see
  [docs/browser-access.md](docs/browser-access.md).
- Passwords never live in the repository or in chat; the VNC password is
  generated locally with mode `600`.
- The file server accepts project extensions only, has a size cap, atomic
  writes and rejects symlinks. `STULUA_FILES_TOKEN` adds a token.
- Each person uses their own Roblox account and their own session.

## Honest limits

- Software rendering: scripts and light scenes work, heavy 3D is slow.
- Without WebView, internal pages (Toolbox etc.) may not load.
- Copy/paste relies on x11vnc default polling; the framebuffer is fixed and
  noVNC only scales the image.
- Roblox UI language can follow the account, not only `LANG`; Stulua sets the
  process locale and timezone, which is the best a Wine wrapper can do.
- No audio in the MVP.
- Vinegar is a community project, not an official Roblox product.
- Artificial hardware is a **budget over real capacity**, never invented
  capacity.
- The GitHub repository slug is still `roblox-studio-permanente`; the project
  name is Stulua.

## Development

```bash
python3 -m pip install pytest ruff shellcheck-py
make check          # ruff + shellcheck + pytest
make docker         # image build
```

## Documentation

- [What is missing](docs/whats-missing.md) — state, blockers, acceptance criteria
- [Architecture](docs/architecture.md) — flow, ports, state directories
- [Install](docs/installation.md) — deps, install, update and systemd
- [Sessions](docs/sessions.md) — usage, capacity, isolation
- [Files](docs/files.md) — local upload/download and limits
- [Updates](docs/updates.md) — update and rollback
- [Browser access](docs/browser-access.md) — tunnel and authentication
- [Docker](docs/docker.md) — usage and security
- [Codespaces](docs/codespaces.md) — free 8 GB fallback, private port 6080
- [Troubleshooting](docs/troubleshooting.md) — known failures
- [Security](SECURITY.md) — threat model
- [Contributing](CONTRIBUTING.md) — style and verification
- [Changelog](CHANGELOG.md)

Built for the Luna ecosystem. MIT license.
