# Browser access

**English** · [Português](browser-access.pt.md)

Status: **local MVP applied**. `stulua_web.sh` starts x11vnc on
`127.0.0.1:5999` and noVNC/websockify on `127.0.0.1:6080`, with a VNC password
generated outside the repository. Per-user sessions and project files are also
implemented. External exposure is **not** implemented yet: it needs an HTTPS
tunnel with authentication in front.

## Architecture

```mermaid
flowchart LR
  B[Person's browser] -->|HTTPS + authentication| T[Tunnel]
  T -->|local HTTP| N[noVNC / websockify]
  N -->|RFB + password| V[x11vnc]
  V --> X[Xvfb :99]
  X --> S[Roblox Studio]
  S --> W[Vinegar/Wine]
  W --> L[Vulkan / Lavapipe]
  P[Supervisor] --> X
  P --> S
```

## What is missing, in order

### 1. Reachable address

The VM has no public port. Use an HTTPS tunnel (for example Cloudflare Tunnel)
with your own domain. Never expose VNC or websockify directly.

### 2. Authentication (mandatory before exposure)

Whoever opens the page controls the logged-in Roblox account. Minimum: a strong
password in front (noVNC + proxy) or Cloudflare Access. Without authentication,
the link is equivalent to handing over the account's mouse.

### 3. Per-user sessions

The code creates an isolated session per person (display, ports, HOME/Wine
prefix, hardware slice and optional timezone/language), with a real-RAM queue.
Two real Studios at the same time still need an integration test on the VM. See
[sessions.md](sessions.md).

### 4. Comfort features

| Item | State |
|---|---|
| Copy/paste (clipboard) | x11vnc 0.9.17 polls CLIPBOARD by default; the `-clipboard` flag does not exist in this version. Use the noVNC clipboard panel. |
| Screen resize | The framebuffer is fixed (1280×720 by default); noVNC scales it in the browser. For another resolution, restart with `STULUA_SCREEN=WIDTHxHEIGHTx24`. |
| Upload/download `.rbxl` | Done (`stulua_files.py`, 127.0.0.1:6200). See [files.md](files.md). |
| Audio | Out of MVP scope — [ADR 0001](adr/0001-audio.md) |

## Project files

The file server listens only on `127.0.0.1:6200` and accepts `.rbxl`,
`.rbxlx`, `.rbxm` and `.rbxmx`:

```bash
curl -X PUT --data-binary @game.rbxl http://127.0.0.1:6200/game.rbxl
curl -O http://127.0.0.1:6200/game.rbxl
curl 'http://127.0.0.1:6200/?json=1'
```

With `STULUA_FILES_TOKEN` set, send `X-Stulua-Token`. Default limit is 256 MiB
per file; atomic writes, no symlinks and no path separators. Details in
[files.md](files.md).

## External MVP acceptance criteria

An authorized person opens the HTTPS address, authenticates, sees the Studio
screen, clicks "Login via Browser", signs into their own account and edits a
project — while nobody without authentication can see the screen.

## Honest limits

- VNC over software rendering is fine for scripts and light scenes, not heavy
  3D editing.
- Vinegar is a community project, not an official Roblox product.
- Sharing one Roblox account between people violates the platform rules; each
  person must use their own account and session.
