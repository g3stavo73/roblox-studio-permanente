# Project files (upload and download)

**English** · [Português](files.pt.md)

`stulua_files.py` is a local HTTP server for moving Studio projects without
opening the folder in a file manager. It listens **only** on `127.0.0.1:6200`.

## Start it

```bash
python3 stulua_files.py \
  --dir ~/.local/share/stulua/projects \
  --port 6200 \
  --max-bytes 268435456 \
  --token "$STULUA_FILES_TOKEN"
```

`--host` defaults to `127.0.0.1`; `STULUA_FILES_BIND` sets the same value. Only
change it to `0.0.0.0` inside a container whose port is published on the host
loopback.

systemd starts it as `stulua-files`; Docker starts it from the entrypoint. The
default directory is `~/.local/share/stulua/projects`.

## Endpoints

| Method | Path | Response |
|---|---|---|
| `GET` | `/` | Names, one per line |
| `GET` | `/?json=1` | JSON with name, size and modification time |
| `GET` | `/<file>` | Download with `Content-Disposition` |
| `PUT` | `/<file>` | Save the request body (201) |
| `DELETE` | `/<file>` | Delete the file (200) |
| `GET` | `/healthz` | `{"status":"ok","files":N}` |

Allowed extensions: `.rbxl`, `.rbxlx`, `.rbxm`, `.rbxmx`. Names cannot contain
slashes, `..` or point to a symlink.

## Examples

```bash
# upload
curl -X PUT --data-binary @game.rbxl http://127.0.0.1:6200/game.rbxl

# download
curl -O http://127.0.0.1:6200/game.rbxl

# list
curl 'http://127.0.0.1:6200/?json=1'

# delete
curl -X DELETE http://127.0.0.1:6200/game.rbxl
```

With a token configured, every request needs the header:

```bash
curl -H "X-Stulua-Token: $STULUA_FILES_TOKEN" \
  -X PUT --data-binary @game.rbxl http://127.0.0.1:6200/game.rbxl
```

`X-Studio-Token` is still accepted for older clients.

## Limits and security

- Default maximum size: 256 MiB (`STULUA_FILES_MAX_BYTES`).
- Atomic writes: write to a unique `.part`, `fsync`, then rename.
- No symlinks (`O_NOFOLLOW` on download), no path separators, no directories.
- Error responses close the connection so an unread body cannot desync the next
  request on a keep-alive connection.
- Optional token (`STULUA_FILES_TOKEN` or `--token`), compared in constant time.
- Listens only on loopback. To use it from another machine, go through an
  authenticated tunnel; never publish port 6200 directly.

In Docker, port 6200 is not published by default. On a bridge network, publish
it on loopback and bind the server to the container interface:

```yaml
services:
  stulua:
    environment:
      STULUA_FILES_BIND: 0.0.0.0
    ports:
      - "127.0.0.1:6200:6200"
```

With `--network=host`, leave `STULUA_FILES_BIND` at `127.0.0.1`.
