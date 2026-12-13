# What is missing — complete status

**English** · [Português](whats-missing.pt.md)

Last updated: 2026-12-13.

Living document of the **Stulua** project: what is ready and proven, what is
missing, why it is missing, what unblocks each item, the acceptance criterion and
the order of resolution. An item without proof stays pending, even if the code
exists.

## 1. Executive summary

Stulua runs Roblox Studio (Windows) on Linux via Vinegar/Wine, with software
Vulkan, permanent supervision, an AvanT artificial-hardware budget, a
localhost-only browser screen and local Docker packaging. Personalization adds
timezone and language settings.

State in one sentence: **the code is ready and tested; real login/editing and a
few integration paths still need proof**.

## 2. Reference environment

| Item | Value |
|---|---|
| VM | Muse cloud, Ubuntu 24.04.5 LTS, x86_64 |
| CPU / RAM | 4 cores / 7.8 GB shared |
| GPU / KVM | None / absent (software rendering) |
| Persistence | Files persist; apt packages and processes disappear when the VM is replaced |
| Studio proven | 0.750.0.7502041 on the login screen, stable |
| Vinegar | 1.9.4 Flatpak, direct binary without sandbox |
| Personalization | `~/.config/stulua/settings.json`, `STULUA_TIMEZONE`, `STULUA_LANGUAGE` |

## 3. Ready and proven ✅

### 3.1 Studio opens on Linux
- [x] Vinegar via Flathub; `flatpak run` breaks in the container (bubblewrap);
      the binary runs directly with the runtime libs.
- [x] WebView disabled (`webview = ""`); login through the browser.
- [x] Vulkan renderer over Lavapipe stable; DXVK crashed and must not be
      re-enabled.
- [x] Host Mesa/EGL via apt (the runtime Lavapipe requires a newer glibc).

### 3.2 Permanence
- [x] Python supervisor: reinstalls dependencies, writes config, starts Xvfb,
      RAM guard (>=1.2 GB), restart with backoff.
- [x] systemd `stulua`: `Restart=always`, `MemoryMax=3G`, `MemoryHigh=2G`,
      `CPUQuota=200%`, `Nice=10`.
- [x] Light profile: 1280×720 screen, Lavapipe 2 threads, Wine without logs,
      lean malloc.
- [x] Clean shutdown: SIGTERM/SIGINT stop child processes (Xvfb/Studio) instead
      of leaving orphans.
- [x] Supervisor log rotation at 5 MiB (`stulua.log.1`).

### 3.3 AvanT and artificial hardware
- [x] Supervisor asks `avant plan` before launching (when the binary exists);
      without it, the RAM guard applies.
- [x] `avant/stulua.hardware.json` (`avant.hardware/v1`): CPU and memory as
      logical slices over measured capacity; software GPU explicitly simulated.
- [x] Contract validated at load time with an explicit error (no `assert` that
      disappears with `python -O`).
- [x] Honest limit: AvanT does not create or replace RAM/CPU/GPU/VRAM.

### 3.4 Local browser
- [x] x11vnc + noVNC only on localhost, VNC password outside the repo; HTTP 200
      and RFB handshake with password verified.
- [x] Copy/paste through noVNC with x11vnc 0.9.17 default CLIPBOARD polling
      (the `-clipboard` flag does not exist in this version and was removed).
- [x] Browser scaling for resize; the framebuffer stays fixed at 1280×720 until
      restarting with another `STULUA_SCREEN`.
- [x] Local `.rbxl` upload/download (`stulua_files.py`, 127.0.0.1:6200, tested).
- [x] File server with size limit, atomic writes, symlink/path rejection and
      optional token (`X-Stulua-Token`).

### 3.5 Local Docker
- [x] Dockerfile, compose (127.0.0.1 only, 2 CPUs/3 GB, volume), entrypoint,
      docs and CI workflow that builds the image.
- [x] CI Docker green on `main` before this revision: run `49119635884`.
- [x] Local build executed in this revision: `stulua:local` image, 303 MB compressed / 1.23 GB uncompressed,
      `docker build --network=host` completed.
- [x] Real container: Vinegar/Flatpak installed, Wine 11.22 downloaded, Studio
      0.750.0.7502041 on the login screen, noVNC HTTP 200, RFB 003.008,
      `.rbxl` upload/download and healthy `docker restart`.
- [x] Container fixes: private system D-Bus when `/run/dbus` is missing,
      `/tmp/.X11-unix` mode 1777, orphan Xvfb socket/lock removal and waiting for
      a live X server before x11vnc.
- [x] `docker compose` on a user-defined bridge network: healthy container and
      host `127.0.0.1:6080` returning HTTP 200. noVNC binds `0.0.0.0` only
      inside the container (`STULUA_WEB_BIND`); the host still publishes
      loopback only.
- [x] On the same bridge test, `STULUA_FILES_BIND=0.0.0.0` plus a
      `127.0.0.1:6200` publish: `/healthz`, `.rbxl` PUT/GET and DELETE worked.

### 3.6 Per-user sessions
- [x] `stulua_sessions.py`: per-person definition with display, ports,
      HOME/Wine prefix, hardware slice and optional timezone/language.
- [x] Real-RAM capacity guard; `create --queue` defines a session before RAM
      is available and `start --wait-seconds` waits in `queued`/`waiting`
      state without overcommit.
- [x] `create`/`start`/`stop`/`remove` lifecycle with cleanup on failure.
- [x] Two real sessions at once: `ana` on `:100`/6000/6100 and `bia` on
      `:101`/6001/6101, both with real Studio windows and screenshots, clean
      stop. One window showed the "Launch Failed / Login via Browser" fallback
      while the other reached the sign-in QR screen; both Studio processes and
      displays were live.
- [x] `kombucha` and `versions` shared by symlink; `prefixes` and `appdata`
      isolated per session.
- [x] PID identity (`/proc/<pid>/stat` starttime) before signaling, so a
      reused PID cannot kill an unrelated process.
- [x] `fcntl` state lock around read-modify-write; concurrent `create`/`stop`
      cannot overwrite each other or duplicate an index.
- [x] Unit tests for state, indexes, ports, capacity, queue and PID reuse.

### 3.7 Personalization
- [x] `stulua_settings.py` with validated timezone/language.
- [x] `stulua.py config` to show/change settings; `--list-languages` and
      `--list-timezones`.
- [x] `status` and `status --json` show the current Studio time, timezone,
      locale and language.
- [x] `TZ`, `LANG`, `LC_ALL` and `LANGUAGE` exported to Wine/Studio.
- [x] Per-session timezone/language overrides.
- [x] Docker `STULUA_TIMEZONE` / `STULUA_LANGUAGE` saved by the entrypoint.
- [x] Tests for defaults, validation, save/load, environment override and
      locale mapping.

### 3.8 Quality and repository
- [x] 89 tests (`pytest`) covering supervisor, settings, sessions, file server
      and repository sanity.
- [x] `ruff check .` and `shellcheck` clean; `bash -n` on scripts.
- [x] Python (3.11/3.13), shell and Docker CI.
- [x] English README (default) plus Portuguese `README.pt.md`; English docs,
      architecture, installation, sessions, files, updates, troubleshooting,
      audio ADR, SECURITY, CONTRIBUTING, CHANGELOG and AGENTS.
- [x] systemd units rendered by `install.sh` for the real user.
- [x] `stulua-files` service (the server existed but nothing started it).

## 4. Real validation still pending 🟠

### 4.1 Owner login
- Gustavo signs in through "Login via Browser"; no password in chat.
- Done when: Studio logged in, post-login screenshot. Depends on enough RAM.

### 4.2 Real editing
- Open a project, edit a script/scene, save and reopen. Only the login screen has
  been proven; Toolbox without WebView may fail; heavy 3D is slow without a GPU.
- Done when: a test project is edited/saved with a record of what worked and
  what failed. Depends on 4.1.

### 4.3 AvanT binary on this VM
- Attempted in this pass: `g3stavo73/AvanT` returns 404 and a GitHub repository
  search found no matching AvanT release/source; there is no binary to install
  from this workspace.
- Install the release or build when a source becomes available.
- Done when: the supervisor log shows the AvanT verdict.
- The `avant plan --cpu-cores 2 --ram-gb 2` path is already wired and tested
  with real binaries (`/bin/true` and `/bin/false`).

### 4.4 Audio
- [x] Decision recorded: out of MVP — [ADR 0001](adr/0001-audio.md).
- Reason: RFB/noVNC do not transport audio; it would need a second stack
  (PulseAudio + WebRTC) without a GPU and without a blocking use case.
- Revisit if there is a GPU/WebRTC host or a concrete need.

## 5. Security 🔐

- Never expose the screen publicly: whoever reaches it controls the logged-in
  Studio. Local access, with password.
- Passwords never in the repository or chat.
- Ports 6080/5999/6200 always on 127.0.0.1; no port forwarding.
- Each person uses their own Roblox account and session.
- File server: allowed extensions, size limit, atomic writes, symlink/path
  rejection and optional token via `STULUA_FILES_TOKEN`.
- Container: `no-new-privileges`, `pids_limit`, memory cap without swap beyond
  the limit and a loopback-only published port.

## 6. Decisions (do not reopen without reason)

| Decision | Reason |
|---|---|
| Vulkan, never DXVK | DXVK crashes over Lavapipe |
| WebView disabled | Download fails; login through the browser |
| Direct Vinegar, no sandbox | Container blocks bubblewrap |
| 1.2 GB RAM guard | Studio has been OOM-killed |
| Local-only access | Remote control of the logged-in account |
| Artificial hardware = budget | No invented capacity |
| No audio in the MVP | RFB/noVNC do not carry audio; see ADR 0001 |
| Session with own HOME/Wine prefix | Isolate state and login per person |
| Manual update with rollback | Silent update on a tight VM takes Studio down |
| Timezone/language via process env | Wine/Studio inherit `TZ`, `LANG`, `LC_ALL`, `LANGUAGE`; account language may still override the UI |
| Angius Linux does not solve it | Wine inside a VM, without KVM |
| Future: Angius Windows guest | Official Studio on a KVM host |

## 7. Resolution order

1. Free RAM → Studio opens by itself.
2. Login (4.1) → editing (4.2).
3. AvanT binary (4.3) when a release or source is available.
4. Audio (4.4) only with a concrete need and a WebRTC/PulseAudio host.

## 8. Revision record (2026-12-13)

What changed in this pass:

| Area | Change |
|---|---|
| Branding | Project renamed to **Stulua**; files, services, Docker, state dirs and docs renamed |
| Personalization | Timezone/language settings, CLI, status output, per-session overrides and Docker env |
| Supervisor | Clean shutdown, log rotation, explicit validation, `deps`, `status --json`, `update` with rollback, display parameterization |
| Sessions | Full lifecycle, queue (`--queue`/`--wait-seconds`), state lock, PID identity, reusable indexes/ports, honest capacity, failure cleanup, shared Vinegar downloads |
| Docker | Compose bridge validated; internal `STULUA_WEB_BIND` with loopback-only host publish; `procps`, healthcheck, labels, `init`, `no-new-privileges`, PID limit; private D-Bus and robust X11 |
| Files | Size limit, atomic writes, GET/DELETE, optional token, symlink/path rejection |
| systemd/install | `stulua`, `stulua-web`, `stulua-files` units with `@USER@`/`@HOME@`/`@PROJECT@`/`@PYTHON@` |
| Quality | 89 tests, `pyproject.toml`, `Makefile`, CI tests/lint |
| Docs | English README (default) + Portuguese README, English docs, ADR, SECURITY, CONTRIBUTING, CHANGELOG, AGENTS |

Proof of this revision (Linux x86_64, with Docker daemon, Flatpak/Vinegar and
real Studio):

```
python3 -m pytest          -> 89 passed
ruff check .               -> All checks passed!
shellcheck install.sh stulua_web.sh docker-entrypoint.sh -> no warnings
bash -n install.sh stulua_web.sh docker-entrypoint.sh    -> ok
docker build               -> stulua:local image (303 MB compressed / 1.23 GB uncompressed)
docker run                 -> Studio 0.750.0.7502041 on the login screen
curl 127.0.0.1:6080        -> HTTP 200; RFB 003.008
PUT/GET 127.0.0.1:6200     -> .rbxl upload/download ok
docker restart             -> healthy container; Xvfb and Studio returned
flatpak update + verify    -> Studio relaunched and verified
session ana + bia          -> :100/6000/6100 and :101/6001/6101; two Studio windows
compose bridge             -> user-defined network; 127.0.0.1:6080 HTTP 200
update --force-rollback    -> exit 2; commit addf1c36 restored and verified
config                     -> America/Sao_Paulo / pt-BR -> TZ and pt_BR.UTF-8 in env
```

The previous CI is recorded at `5a5b87c`: `CI` run `49124004256` and `Docker
build` run `49124004268`. The commit from this revision still needs CI after the
push.

What was **not** executed here: real owner login, project edit/save and the
AvanT binary. None of that is claimed as proven.

## 9. How to update

When closing an item: mark `[x]`, record proof and date. New problem: add it to
the right section with symptom, cause and acceptance criterion.
