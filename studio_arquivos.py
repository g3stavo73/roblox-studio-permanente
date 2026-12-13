#!/usr/bin/env python3
"""Upload/download local de projetos .rbxl/.rbxlx (somente localhost).

Servidor HTTP minimo, sem dependencias, escutando em 127.0.0.1:6200.
Nunca exponha esta porta: quem alcanca pode ler/escrever projetos.

Endpoints:
    GET  /                lista os nomes (texto); ?json=1 traz tamanho/data
    GET  /<arquivo>       baixa o projeto
    PUT  /<arquivo>       envia o projeto (Content-Length obrigatorio)
    DELETE /<arquivo>     apaga o projeto
    GET  /healthz         estado em JSON

Defesas: extensao permitida, limite de tamanho, escrita atomica, recusa
de caminhos com barra e de symlinks. Se STUDIO_FILES_TOKEN estiver
definido, exige o cabecalho X-Studio-Token.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

EXTS = {".rbxl", ".rbxlx", ".rbxm", ".rbxmx"}
DEFAULT_DIR = Path.home() / ".local" / "share" / "studio-permanente" / "projetos"
DEFAULT_MAX_BYTES = int(os.environ.get("STUDIO_FILES_MAX_BYTES",
                                       str(256 * 1024 * 1024)))
CHUNK = 1024 * 1024


class Store:
    def __init__(self, directory: Path = DEFAULT_DIR,
                 max_bytes: int = DEFAULT_MAX_BYTES, token: str | None = None):
        self.directory = Path(directory)
        self.max_bytes = max_bytes
        self.token = token or None
        self.directory.mkdir(parents=True, exist_ok=True)
        self.directory.chmod(0o700)

    def resolve(self, raw_name: str) -> Path:
        name = raw_name.lstrip("/")
        if (not name or name in {".", ".."} or "/" in name or "\\" in name
                or Path(name).name != name
                or any(ord(ch) < 32 or ch == '"' for ch in name)):
            raise ValueError("nome de arquivo invalido")
        path = self.directory / name
        if path.suffix.lower() not in EXTS:
            raise ValueError(f"extensao nao permitida: {path.suffix or '(vazia)'}")
        if path.is_symlink():
            raise ValueError("symlinks nao sao permitidos")
        return path

    def list(self) -> list[dict]:
        items = []
        for path in sorted(self.directory.iterdir()):
            if (path.is_symlink() or not path.is_file()
                    or path.suffix.lower() not in EXTS):
                continue
            stat = path.stat()
            items.append({"name": path.name, "size": stat.st_size,
                          "modified": int(stat.st_mtime)})
        return items

    def save(self, name: str, stream, length: int) -> Path:
        path = self.resolve(name)
        if length < 0:
            raise ValueError("Content-Length obrigatorio")
        if length > self.max_bytes:
            raise OverflowError(f"arquivo maior que {self.max_bytes} bytes")
        fd, tmp_name = tempfile.mkstemp(dir=self.directory, suffix=".part")
        try:
            remaining = length
            with os.fdopen(fd, "wb") as tmp:
                while remaining > 0:
                    chunk = stream.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ValueError("corpo menor que Content-Length")
                    tmp.write(chunk)
                    remaining -= len(chunk)
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, path)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        return path


class Handler(BaseHTTPRequestHandler):
    store: Store
    server_version = "StudioArquivos/1.0"

    def log_message(self, *args):
        pass

    def _authorized(self) -> bool:
        if self.store.token is None:
            return True
        given = self.headers.get("X-Studio-Token", "")
        return hmac.compare_digest(given, self.store.token)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def _route(self) -> tuple[str, dict]:
        parsed = urlparse(self.path)
        return unquote(parsed.path), parse_qs(parsed.query)

    def do_GET(self) -> None:
        if not self._authorized():
            self._error(401, "token invalido")
            return
        path, query = self._route()
        if path == "/healthz":
            self._json(200, {"status": "ok", "files": len(self.store.list())})
            return
        if path == "/":
            items = self.store.list()
            if query.get("json") == ["1"]:
                self._json(200, {"files": items})
                return
            body = ("\n".join(item["name"] for item in items)
                    or "(nenhum projeto)").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        try:
            target = self.store.resolve(path)
        except ValueError as exc:
            self._error(400, str(exc))
            return
        if not target.is_file():
            self._error(404, "arquivo nao encontrado")
            return
        size = target.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition",
                         f"attachment; filename*=UTF-8''{quote(target.name)}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with target.open("rb") as fh:
            while chunk := fh.read(CHUNK):
                self.wfile.write(chunk)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_PUT(self) -> None:
        if not self._authorized():
            self._error(401, "token invalido")
            return
        path, _ = self._route()
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if length < 0:
            self._error(411, "Content-Length obrigatorio")
            return
        if length > self.store.max_bytes:
            self._error(413, "arquivo grande demais")
            return
        try:
            saved = self.store.save(path, self.rfile, length)
        except OverflowError as exc:
            self._error(413, str(exc))
            return
        except ValueError as exc:
            self._error(400, str(exc))
            return
        except OSError as exc:
            self._error(500, f"falha ao gravar: {exc.strerror or exc}")
            return
        self._json(201, {"saved": saved.name, "size": saved.stat().st_size})

    def do_DELETE(self) -> None:
        if not self._authorized():
            self._error(401, "token invalido")
            return
        path, _ = self._route()
        try:
            target = self.store.resolve(path)
        except ValueError as exc:
            self._error(400, str(exc))
            return
        if not target.is_file():
            self._error(404, "arquivo nao encontrado")
            return
        try:
            target.unlink()
        except OSError as exc:
            self._error(500, f"falha ao apagar: {exc.strerror or exc}")
            return
        self._json(200, {"deleted": target.name})

    def do_POST(self) -> None:
        self._error(405, "metodo nao permitido")


def make_handler(store: Store) -> type[Handler]:
    return type("BoundHandler", (Handler,), {"store": store})


def create_server(directory: Path = DEFAULT_DIR, port: int = 6200,
                  host: str = "127.0.0.1", max_bytes: int = DEFAULT_MAX_BYTES,
                  token: str | None = None) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(
        Store(directory, max_bytes, token)))
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--port", type=int, default=6200)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--token", default=os.environ.get("STUDIO_FILES_TOKEN"))
    args = parser.parse_args(argv)
    server = create_server(args.dir, args.port, max_bytes=args.max_bytes,
                           token=args.token)
    print(f"Arquivos do Studio em http://127.0.0.1:{args.port} "
          f"(dir={args.dir}, limite={args.max_bytes} bytes)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
