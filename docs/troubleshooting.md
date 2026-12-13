# Troubleshooting

**English** · [Português](troubleshooting.pt.md)

## Studio does not open and the log shows insufficient RAM

```
Available RAM 180 MB (minimum 1200 MB); waiting...
```

The supervisor is correct: Studio uses ~1.6 GB idle and has been OOM-killed
before. Free RAM or wait for other jobs. To adjust the minimum:

```bash
STULUA_MIN_AVAILABLE_MB=1500 python3 stulua.py status
```

Do not lower the minimum to "force" it without knowing the cause: the kernel can
kill Studio in the middle of an edit.

## Wrong time or language in Studio

Check the effective settings:

```bash
python3 stulua.py config
python3 stulua.py status
```

Change them with:

```bash
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
```

Stulua exports `TZ`, `LANG`, `LC_ALL` and `LANGUAGE` to Wine/Studio. If the
Roblox UI still uses another language, the account language may be overriding
the process locale; change it in the Roblox account settings. For sessions, use
`stulua_sessions.py create <name> --timezone ... --language ...` or update the
global settings before starting.

## `flatpak run` breaks with `bwrap: loopback`

The container blocks bubblewrap loopback. Stulua does not use `flatpak run`: it
executes the Vinegar binary directly with the runtime loader. If you changed the
command, return to `launch()` in the supervisor.

## Studio crashes with DXVK

DXVK does not work over Lavapipe on this VM. Keep:

```toml
renderer = "Vulkan"
```

Do not re-enable DXVK.

## Toolbox or internal pages do not load

WebView is disabled (`webview = ""`) because the WebView2 download fails. Login
works through the browser; internal pages that depend on WebView may not open.
This is a known limit, not a supervisor bug.

## Xvfb does not start / stale socket

The supervisor now removes `/tmp/.X99-lock` and the socket when no Xvfb is
alive, and creates `/tmp/.X11-unix` with mode 1777 if missing. If it still fails:

```bash
ls -l /tmp/.X11-unix/
tail -50 ~/.local/share/stulua/xvfb99.log
pgrep -a Xvfb
```

Do not remove the socket by hand if `pgrep -a Xvfb` shows a live server.

## Flatpak: `Could not connect: No such file or directory`

Flatpak looks for parental controls on the system D-Bus. On hosts/containers
without `/run/dbus/system_bus_socket`, `install` and `update` start a private bus
at `~/.local/share/stulua/dbus/` automatically. If the message persists, install
the `dbus` package:

```bash
sudo python3 stulua.py deps
```

## Docker: Xvfb with `_XSERVTransmkdir` or `server already running`

- `_XSERVTransmkdir: euid != 0`: create `/tmp/.X11-unix` with mode 1777 (the
  image does this; the supervisor also tries).
- `server already running` with `--network=host`: the host Xvfb on the same
  display uses the same abstract socket. Stop the host Xvfb or run the container
  with `-e STULUA_DISPLAY=:101`. With published ports on a bridge network this
  does not happen.

## Docker: port 6080 or 6200 is busy

With `--network=host`, the container competes for host ports. Stop the local
process or use compose with published ports on a bridge network.

## Port already in use

```
error: port 6000 is busy; stop the process using it
```

Find the owner:

```bash
ss -ltnp | grep -E ':(5999|6080|6200|6000|6100)'
```

Stop the matching session or restart the service.

## I forgot the noVNC password

```bash
cat ~/.local/share/stulua/web-password.txt
# or, in Docker:
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

To generate a new one, stop `stulua-web`, delete `vncpass` and
`web-password.txt`, then start it again.

## Upload rejected

| Response | Cause |
|---|---|
| `400` | Extension outside `.rbxl/.rbxlx/.rbxm/.rbxmx`, path with a slash or symlink |
| `411` | Missing `Content-Length` |
| `413` | File larger than the limit (`STULUA_FILES_MAX_BYTES`, default 256 MiB) |
| `401` | `STULUA_FILES_TOKEN` configured and `X-Stulua-Token` missing/wrong |

## Service does not start after a VM replacement

apt packages disappear when the VM is replaced. Run:

```bash
sudo python3 stulua.py deps
sudo systemctl restart stulua stulua-web stulua-files
```

The `stulua` unit also runs `deps` as root before starting.

## Logs

```bash
journalctl -u stulua -f
journalctl -u stulua-web -f
journalctl -u stulua-files -f
tail -f ~/.local/share/stulua/stulua.log
```
