# Changelog

**English** · [Português](CHANGELOG.pt.md)

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
semantic versioning.

## [2.0.0] — 2026-12-13

### Added

- Project renamed to **Stulua**; scripts, systemd units, Docker image/volume,
  state directories, environment variables and documentation use the new name.
- `stulua_settings.py`: validated timezone and language settings in
  `~/.config/stulua/settings.json`.
- `stulua.py config` to show or change settings, with `--list-languages` and
  `--list-timezones`.
- `status` and `status --json` now report the effective Studio time, timezone,
  locale and language.
- Timezone/language applied to Wine/Studio through `TZ`, `LANG`, `LC_ALL` and
  `LANGUAGE`.
- Per-session timezone/language overrides in `stulua_sessions.py create`.
- Docker `STULUA_TIMEZONE` and `STULUA_LANGUAGE` support in the entrypoint.
- 81 tests, including settings, real HTTP server, sessions and repository
  sanity.
- English README as the default, with Portuguese `README.pt.md`.
- English documentation for installation, files, sessions, updates, browser
  access, Docker, architecture, troubleshooting and status.

### Changed

- Supervisor, sessions, file server and shell scripts rewritten in English.
- `studio_*` modules renamed to `stulua.py`, `stulua_sessions.py`,
  `stulua_files.py` and `stulua_web.sh`.
- systemd services renamed to `stulua`, `stulua-web` and `stulua-files`.
- State moved to `~/.local/share/stulua/`; projects to
  `~/.local/share/stulua/projects/`; sessions to
  `~/.local/share/stulua/sessions/`.
- Environment variables use the `STULUA_*` prefix.
- Docker image, container and volume use the Stulua name; container user/home
  changed to `stulua` / `/home/stulua`.
- File server token header is now `X-Stulua-Token`; `X-Studio-Token` remains
  accepted for older clients.
- Session state schema is `stulua.sessions/v1`; old Portuguese keys are read
  and converted.
- Hardware contract path is `avant/stulua.hardware.json` (schema unchanged).

### Fixed

- Flatpak in a host/container without a system D-Bus failed with `Could not
  connect`; it now uses a private bus at `~/.local/share/stulua/dbus/`.
- Xvfb did not start in a container without `/tmp/.X11-unix` and failed after
  restart with an orphan socket/lock; the directory is created with mode 1777
  and leftovers are removed when no Xvfb is alive.
- `docker restart` could die because `stulua_web.sh` accepted a dead X socket;
  it now tests a real connection before starting x11vnc.
- `install.sh` now enables the renamed `stulua` services and reports the new
  password path.

## [1.0.0] — 2026-12-13

Initial public state before the Stulua rename: Roblox Studio supervisor,
per-user sessions, local file server, Docker packaging, update with rollback,
Portuguese/English README and systemd units.
