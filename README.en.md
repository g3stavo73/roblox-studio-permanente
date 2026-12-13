# Roblox Studio Permanente 🍇

[![CI](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/ci.yml)
[![Docker build](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml/badge.svg)](https://github.com/g3stavo73/roblox-studio-permanente/actions/workflows/docker.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Português](README.md) · **English**

Keeps **Roblox Studio** (Windows) running permanently on a Linux VM without a
GPU, using [Vinegar](https://vinegarhq.org/) (Wine) with software Vulkan
(Lavapipe). The screen is served to a browser on **localhost only**. If Studio
crashes, the supervisor relaunches it with backoff; if the VM reboots, systemd
starts everything again.

> **Honest status:** Studio opens and stays stable on the login screen
> (0.750.0.7502041). Real login, project editing and building are **not** yet
> validated; the current blocker is VM RAM. The full list, with acceptance
> criteria and proof for each item, is in
> [docs/o-que-falta.md](docs/o-que-falta.md) (Portuguese).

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
  F[studio_arquivos.py :6200] -->|.rbxl / .rbxlx| U[Project folder]
  A[avant/studio.hardware.json] --> P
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
docker compose exec studio cat /home/studio/.local/share/studio-permanente/web-password.txt
```

The port is published on **127.0.0.1 only**. See
[docs/docker-local.md](docs/docker-local.md).

### systemd (dedicated VM)

```bash
sudo bash install.sh
python3 studio_permanente.py status
journalctl -u roblox-studio -f
```

The installer runs services as the user who called `sudo`, renders the units
with real paths, and enables `roblox-studio`, `studio-web` and
`studio-arquivos`.

## Proven ✅

| Item | Evidence |
|---|---|
| Studio opens on Linux without GPU | Vinegar 1.9.4, Vulkan renderer over Lavapipe, stable login screen |
| Permanence | Supervisor + systemd `Restart=always`, backoff, RAM guard |
| Browser screen | x11vnc + noVNC on localhost, HTTP 200 and password RFB handshake |
| Project files | Local upload/download of `.rbxl`/`.rbxlx` on 127.0.0.1:6200 |
| Hardware budget | `avant/studio.hardware.json` validated and enforced by system limits |
| Session base | Lifecycle, RAM queue and isolated ports (unit tests) |

## Missing 🟠

| Item | Status |
|---|---|
| Free VM RAM | Immediate blocker: ~140–250 MB free, 1.2 GB minimum |
| Owner login and real editing | Waits for RAM; no password ever goes through the repo |
| Complete sessions with real Studio | Code ready; integration test on the VM pending |
| Audio | Decided out of MVP scope ([ADR 0001](docs/adr/0001-audio.md)) |
| Update with rollback | Implemented; not yet exercised against real flatpak |
| AvanT binary on the VM | Install the release or build when RAM allows |

Resolution order and acceptance criteria are in
[docs/o-que-falta.md](docs/o-que-falta.md).

## Components

| File | Role |
|---|---|
| `studio_permanente.py` | Supervisor: dependencies, config, Xvfb, RAM guard, launch, backoff, status, screenshot, update/rollback |
| `studio_sessoes.py` | Per-user sessions: own display, ports, HOME/Wine prefix and hardware slice |
| `studio_arquivos.py` | Local HTTP upload/download of projects, size cap and optional token |
| `studio_web.sh` | x11vnc + noVNC/websockify, localhost only |
| `install.sh` | Dependencies, Vinegar and systemd units rendered for the real user |
| `systemd/*.service` | Permanent services with memory, CPU and `Nice` caps |
| `avant/studio.hardware.json` | `avant.hardware/v1` contract: logical slices + simulated software GPU |
| `tests/` | 64 tests: supervisor, sessions, file server and repo sanity |

## Per-user sessions

Each session gets its own display (`:100+`), VNC/web ports (`6000+`/`6100+`),
HOME and Wine prefix. Creation is refused when real RAM cannot fit another
session — no invented capacity.

```bash
python3 studio_sessoes.py capacidade
python3 studio_sessoes.py criar ana
python3 studio_sessoes.py iniciar ana      # http://127.0.0.1:6100/vnc.html
python3 studio_sessoes.py parar ana
python3 studio_sessoes.py remover ana --dados
```

Full guide in [docs/sessoes.md](docs/sessoes.md).

## Updates with rollback

```bash
python3 studio_permanente.py update --verify-seconds 90
```

The command records the current Vinegar commit, updates, verifies, and returns
to the last good version if Studio does not stay alive. Exit codes: `0` updated
and verified, `2` rolled back, `1` unrecoverable failure. See
[docs/atualizacoes.md](docs/atualizacoes.md).

## Security

- Everything listens on `127.0.0.1`: noVNC (6080), VNC (5999) and files (6200).
- Whoever reaches the screen controls the logged-in Studio. Never expose it
  without an HTTPS tunnel and authentication in front — see
  [docs/acesso-navegador.md](docs/acesso-navegador.md).
- Passwords never live in the repository or in chat; the VNC password is
  generated locally with mode `600`.
- The file server accepts project extensions only, has a size cap, atomic
  writes and rejects symlinks. `STUDIO_FILES_TOKEN` adds a token.
- Each person uses their own Roblox account and their own session.

## Honest limits

- Software rendering: scripts and light scenes work, heavy 3D is slow.
- Without WebView, internal pages (Toolbox etc.) may not load.
- No audio in the MVP.
- Vinegar is a community project, not an official Roblox product.
- Artificial hardware is a **budget over real capacity**, never invented
  capacity.

## Development

```bash
python3 -m pip install pytest ruff shellcheck-py
make check          # ruff + shellcheck + pytest
make docker         # image build
```

## Documentation

- [What is missing](docs/o-que-falta.md) — state, blockers, acceptance criteria
- [Architecture](docs/arquitetura.md) — flow, ports, state directories
- [Sessions](docs/sessoes.md) — usage, capacity, isolation
- [Updates](docs/atualizacoes.md) — update and rollback
- [Browser access](docs/acesso-navegador.md) — tunnel and authentication
- [Local Docker](docs/docker-local.md) — usage and security
- [Troubleshooting](docs/troubleshooting.md) — known failures
- [Security](SECURITY.md) — threat model
- [Contributing](CONTRIBUTING.md) — style and verification
- [Changelog](CHANGELOG.md)

Built for the Luna ecosystem. MIT license.
