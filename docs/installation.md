# Installation, dependencies and updates

**English** · [Português](installation.pt.md)

Stulua has three installation and maintenance commands:

| Command | Who runs it | What it does |
|---|---|---|
| `sudo python3 stulua.py deps` | root | Installs Xvfb, x11vnc, websockify, noVNC, Flatpak, Mesa/Lavapipe, dbus, ffmpeg and procps via apt. |
| `python3 stulua.py install` | account owner | Adds Flathub, installs Vinegar, writes the Vulkan/WebView config and creates `~/.config/stulua/settings.json`. |
| `python3 stulua.py update [--verify-seconds N]` | account owner | Updates Vinegar, verifies Studio and rolls back to the previous commit if verification fails. |

The shortest path on a dedicated VM:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
sudo bash install.sh
python3 stulua.py status
```

`install.sh` runs `deps` as root, installs Vinegar as the real user and renders
the systemd units with `@USER@`, `@HOME@`, `@PROJECT@` and `@PYTHON@` already
substituted. It enables `stulua`, `stulua-web` and `stulua-files`.

## Manual installation

```bash
# 1. Host dependencies (root)
sudo python3 stulua.py deps

# 2. Vinegar + config (account owner, no sudo)
python3 stulua.py install

# 3. Foreground supervision, for testing
python3 stulua.py run
```

On the first run Vinegar downloads Wine (kombucha) and Roblox Studio. This can
take several minutes and uses about 1.5 GB in `~/.local/share/vinegar`. Studio
stops at the login screen: the account owner signs in through the browser with
"Login via Browser".

## Personalization

```bash
python3 stulua.py config --timezone America/Sao_Paulo --language pt-BR
python3 stulua.py config
python3 stulua.py status
```

The settings file is `~/.config/stulua/settings.json`. Supported languages:
`en`, `pt-BR`, `pt-PT`, `es`, `fr`, `de`, `it`, `ja`, `ko`, `zh-CN`, `zh-TW`,
`ru`. Any IANA timezone is accepted, plus `system` to inherit the host. The
environment variables `STULUA_TIMEZONE` and `STULUA_LANGUAGE` override the file
for one process.

Stulua exports `TZ`, `LANG`, `LC_ALL` and `LANGUAGE` to Wine/Studio. The Roblox
account language can still override the in-game UI; the process locale and
timezone are the part Stulua controls.

## Verification

```bash
python3 stulua.py status
python3 stulua.py screenshot /tmp/stulua.png
python3 stulua.py update --verify-seconds 40
```

`status --json` returns machine-readable state. `screenshot` uses
`ffmpeg`/`x11grab` on the virtual display.

## Without a system D-Bus

Containers and minimal hosts may not have `/run/dbus/system_bus_socket`.
`install` and `update` detect this and start a private bus at
`~/.local/share/stulua/dbus/system_bus_socket`, exported as
`DBUS_SYSTEM_BUS_ADDRESS` only for Flatpak commands. You do not need to start
the system D-Bus by hand.

## systemd

```bash
sudo systemctl status stulua stulua-web stulua-files
sudo systemctl restart stulua stulua-web stulua-files
journalctl -u stulua -f
```

The `stulua` unit runs `deps` as root before starting, so a VM replacement that
wipes apt packages recovers on the next boot.

## Docker

To run without installing anything on the host beyond Docker, see
[docker.md](docker.md). The container installs Vinegar and downloads Studio on
first start, inside the `stulua-home` volume.

## Limits

- Studio uses ~1.6 GB idle; the supervisor requires at least 1.2 GB free before
  launching.
- Without a GPU, the renderer is Vulkan over Lavapipe (software).
- Vinegar is a community project, not an official Roblox product.
