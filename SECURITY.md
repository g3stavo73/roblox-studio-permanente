# Security

**English** · [Português](SECURITY.pt.md)

## Supported versions

Only `main` receives fixes. There are no versioned releases of this project
beyond the repository history.

## Threat model

The main asset is the **logged-in Roblox session**. Whoever reaches the screen
or the file server controls Studio and the active account's projects.

| Asset | Where it lives | Protection |
|---|---|---|
| VNC password | `~/.local/share/stulua/vncpass` (0600) | Generated locally, never in the repo |
| Roblox session | User's Wine prefix | Individual login through the browser |
| `.rbxl` projects | `~/.local/share/stulua/projects` (0700) | Local server, extensions and size limit |
| File token | `STULUA_FILES_TOKEN` (optional) | Constant-time comparison |

## Guaranteed properties

- noVNC (6080), VNC (5999) and files (6200) listen **only** on `127.0.0.1` on
  the host. Inside a bridge container, `STULUA_WEB_BIND` /
  `STULUA_FILES_BIND` may be `0.0.0.0`, but the host port is still published
  on `127.0.0.1` only.
- The file server rejects paths with slashes, `..`, symlinks and extensions
  outside `.rbxl/.rbxlx/.rbxm/.rbxmx`.
- Uploads have a limit (`STULUA_FILES_MAX_BYTES`, default 256 MiB), are written
  to a temporary file and moved atomically.
- The container uses `no-new-privileges`, a PID limit and a memory cap.
- The supervisor never accepts a password, token or login as an argument.

## Non-goals

- There is no strong VNC authentication beyond the password; external exposure
  requires an HTTPS tunnel + authentication in front (Cloudflare Access or
  equivalent).
- There is no sandbox between sessions beyond separate HOME/display/ports; all
  run as the same system user.
- There is no artifact signing or SBOM.
- There is no protection against someone with local machine access: root can
  read the VNC password and the Wine prefix.

## Operator checklist

1. Never publish 6080/5999/6200 on `0.0.0.0`.
2. Use an HTTPS tunnel with authentication before any remote access.
3. Each person uses their own Roblox account and session.
4. If `STULUA_FILES_TOKEN` is set, use the `X-Stulua-Token` header.
5. Review `journalctl -u stulua` and the local log after updates.

## Reporting a vulnerability

Open a **private GitHub Security Advisory** at
<https://github.com/g3stavo73/roblox-studio-permanente/security/advisories/new>.
Do not publish exploitable details in a public issue before the fix.
