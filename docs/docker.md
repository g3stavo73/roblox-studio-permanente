# Running everything locally with Docker

**English** · [Português](docker.pt.md)

To use Stulua on your own machine without installing anything beyond Docker:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Open in the local browser:

    http://127.0.0.1:6080/vnc.html

The VNC password is generated on first start inside the volume:

```bash
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

## Personalization

Set timezone and language in the environment or in `compose.yaml`:

```yaml
environment:
  STULUA_TIMEZONE: America/Sao_Paulo
  STULUA_LANGUAGE: pt-BR
```

The entrypoint saves them into the volume before launching. You can also change
them at runtime:

```bash
docker compose exec stulua python3 /app/stulua.py config \
  --timezone America/Sao_Paulo --language pt-BR
docker compose exec stulua python3 /app/stulua.py status
```

## What starts

| Service | Host port | Notes |
|---|---|---|
| noVNC | 127.0.0.1:6080 | Studio screen |
| Files | not published | 127.0.0.1:6200 **inside** the container |

The file server is reachable inside the container. To use it from the host on a
bridge network, publish the port on `127.0.0.1` (never `0.0.0.0`) and bind the
server to the container interface:

```yaml
services:
  stulua:
    environment:
      STULUA_FILES_BIND: 0.0.0.0
    ports:
      - "127.0.0.1:6200:6200"
```

With `--network=host`, keep `STULUA_FILES_BIND` at `127.0.0.1`.

## Container health

The Dockerfile has a `HEALTHCHECK` that queries `/vnc.html` on 6080. The first
start can stay `starting` for several minutes while Vinegar downloads Wine and
Studio.

```bash
docker compose ps
docker compose logs -f stulua
```

## Sessions inside the container

The session code is in the image (`stulua_sessions.py`), but each session uses
its own ports (6100+, 6000+). To reach them from the host, publish the matching
ports on `127.0.0.1`. For a single person, the main session on 6080 is the
recommended path.

## Validated in this revision

- `docker build --network=host -t stulua:local .` completed (303 MB compressed / 1.23 GB uncompressed image).
- A real container started with a persistent volume, installed Vinegar via
  Flatpak, downloaded Wine 11.22 and opened **Roblox Studio 0.750.0.7502041 on
  the login screen**.
- noVNC answered HTTP 200 on `127.0.0.1:6080`; the RFB handshake returned
  `RFB 003.008`.
- Upload and download of `.rbxl` worked on `127.0.0.1:6200`.
- `docker restart` returned `healthy`, with Xvfb and Studio running again and
  without downloading everything twice.

The test used `docker run --network=host` because this environment's daemon runs
with `--bridge=none`. The compose file published on `127.0.0.1:6080` is the
normal path on a daemon with bridge networking.

## Docker limits

- The image build and container runtime were validated here; `docker compose`
  on a bridge network was not exercised in this environment.
- Vinegar is installed via Flatpak inside the container. On hosts where
  flatpak/bubblewrap does not work in a container, the supervisor logs the
  failure and retries; use the systemd path on a dedicated VM instead.
- The first start downloads Wine + Studio and can take a while; the healthcheck
  stays `starting` until noVNC responds.
- Copy/paste uses x11vnc default polling; the framebuffer is fixed at 1280×720
  and the browser only scales it.

## Known container problems

### Flatpak: `Could not connect: No such file or directory`

Flatpak queries parental controls over the system D-Bus. In containers without
`/run/dbus/system_bus_socket`, the supervisor starts a private bus in
`~/.local/share/stulua/dbus/` and exports `DBUS_SYSTEM_BUS_ADDRESS` only for
Flatpak commands. If the message persists, confirm `dbus-daemon` is installed
(`dbus`).

### Xvfb: `_XSERVTransmkdir: euid != 0` or `server already running`

The image creates `/tmp/.X11-unix` with mode `1777`; the supervisor also removes
orphan socket/lock files when no Xvfb is alive. With `--network=host`, two Xvfb
servers on the same display collide on the abstract socket: use
`-e STULUA_DISPLAY=:101` in the container or stop the host Xvfb. The normal path
with published ports does not have this conflict.

### Port 6080 or 6200 is busy

With `--network=host`, the container competes for host ports. Stop the local
process or run the container with published ports on a bridge network.

## Security

- The port is published **only on 127.0.0.1**: only the local machine can reach
  it. Do not change it to `0.0.0.0` or forward it — whoever reaches the screen
  controls the logged-in Studio.
- Container limits follow the AvanT artificial hardware: at most 2 CPUs and
  3 GB RAM, no swap beyond the cap and `no-new-privileges`.
- The first start downloads Wine + Roblox Studio (large download, stored in the
  `stulua-home` volume for later starts).
- To require a token on the file server, set `STULUA_FILES_TOKEN` in the
  container environment.

## Stop / remove

```bash
docker compose down        # stop, keep data
docker compose down -v     # stop and delete data (Studio, login, password)
```
