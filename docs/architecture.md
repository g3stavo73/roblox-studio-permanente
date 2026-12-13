# Architecture

**English** · [Português](architecture.pt.md)

## Overview

Stulua has three long-running processes plus a supervisor:

| Process | Port/file | Role |
|---|---|---|
| `stulua.py run` | `~/.local/share/stulua/` | Installs dependencies, starts Xvfb/Vinegar and monitors Studio |
| `stulua_web.sh` | 127.0.0.1:5999 (VNC), 127.0.0.1:6080 (noVNC) | Publishes the screen to the browser |
| `stulua_files.py` | 127.0.0.1:6200 | Project upload/download |
| `stulua_sessions.py` | `.../sessions/sessions.json` | Defines and operates isolated sessions |

```mermaid
flowchart TB
  subgraph Host
    D[systemd: stulua] --> P[Supervisor]
    D2[systemd: stulua-web] --> W[stulua_web.sh]
    D3[systemd: stulua-files] --> F[stulua_files.py]
    P --> X[Xvfb :99]
    P --> V[Vinegar + Studio]
    W --> VNC[x11vnc :5999]
    W --> WS[websockify :6080]
    VNC --> X
    V --> X
  end
  Browser[Local browser] -->|http://127.0.0.1:6080| WS
  Client[curl / editor] -->|http://127.0.0.1:6200| F
```

## Launch flow

1. `ensure_host_packages()` checks markers (`lvp_icd.json`, `libEGL.so.1`) and
   binaries (`flatpak`, `Xvfb`). If missing and running as root, it reinstalls
   through apt.
2. `ensure_vinegar()` installs the Vinegar Flatpak if the binary is missing.
3. `ensure_config()` writes `~/.config/vinegar/config.toml` with
   `webview = ""` and `renderer = "Vulkan"`.
4. `ensure_display()` starts `Xvfb :99 1280x720x24`, removes orphan
   lock/socket files and waits for `/tmp/.X11-unix/X99`.
5. `wait_for_ram()` requires `MemAvailable >= 1200 MB` and, when `avant`
   exists, a viable plan for 2 cores / 2 GB.
6. `launch()` runs the Vinegar binary directly with the Flatpak runtime loader
   and libraries, without the sandbox. It applies the configured timezone and
   language through `TZ`, `LANG`, `LC_ALL` and `LANGUAGE`.
7. The supervisor waits for the process. If it lives longer than 10 minutes,
   backoff resets; otherwise it grows through `10, 30, 60, 120, 300` seconds.

## Personalization

`stulua_settings.py` reads `~/.config/stulua/settings.json` and supports
`STULUA_TIMEZONE` / `STULUA_LANGUAGE` overrides. Settings are validated
before use: the timezone must be `system` or an IANA zone, and the language
must be one of the supported tags. `stulua.py status` and
`stulua_sessions.py status` report the effective timezone, locale and current
Studio time.

## State directories

Everything lives under `~/.local/share/stulua/`:

| Path | Content |
|---|---|
| `stulua.log` | Supervisor log (rotates at 5 MiB to `stulua.log.1`) |
| `vinegar.log` | Vinegar/Studio output |
| `xvfb99.log` | Xvfb output |
| `run/` | Private `XDG_RUNTIME_DIR` (0700) |
| `vncpass` / `web-password.txt` | VNC password (0600) |
| `projects/` | `.rbxl`/`.rbxlx` files (0700) |
| `sessions/` | Per-user session state and HOMEs |
| `~/.config/stulua/settings.json` | Timezone and language |

## Hardware budget

`avant/stulua.hardware.json` follows the `avant.hardware/v1` contract:

- `cpu-studio`: 2 logical threads over the measured `cpu-ai` pool;
- `host-studio-memory`: 2 GiB over `host-ai-memory`;
- `gpu-studio-software` and `gpu-studio-memory`: **simulated** GPU and memory.

The supervisor validates the contract at load time and derives the plan it
asks AvanT for. Real enforcement comes from `MemoryMax=3G`, `MemoryHigh=2G`,
`CPUQuota=200%` and `Nice=10` in systemd, plus the RAM guard before launch.
The contract never creates CPU, RAM, GPU or VRAM.

## Failures and recovery

| Failure | Behavior |
|---|---|
| Studio dies | Supervisor relaunches with backoff |
| Studio dies from OOM | RAM guard prevents relaunch without memory |
| VM reboots | systemd starts the services; supervisor reinstalls what is missing |
| apt is busy | `apt_install` retries up to 40 times |
| Stale X socket | `ensure_display` removes orphan lock/socket and starts Xvfb; `stulua_web.sh` only accepts a real X connection |
| Flatpak without D-Bus | `flatpak_env` starts a private bus and exports `DBUS_SYSTEM_BUS_ADDRESS` |
| Update breaks Studio | `update --verify-seconds` rolls back to the previous commit |

## Security boundaries

- No service listens outside `127.0.0.1`.
- The VNC password is generated locally and never enters the repository.
- The file server validates extension, size, path and symlinks.
- Remote access requires an HTTPS tunnel with authentication in front; see
  [browser-access.md](browser-access.md).
