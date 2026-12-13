#!/usr/bin/env python3
"""Upload/download local de projetos .rbxl/.rbxlx (somente localhost).

Servidor HTTP minimo, sem dependencias, escutando em 127.0.0.1:6200.
Nunca exponha esta porta: quem alcanca pode ler/escrever projetos.
"""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PASTA = Path.home() / ".local/share/studio-permanente/projetos"
EXTS = {".rbxl", ".rbxlx", ".rbxm", ".rbxmx"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        PASTA.mkdir(parents=True, exist_ok=True)
        nomes = sorted(p.name for p in PASTA.iterdir() if p.suffix in EXTS)
        corpo = "\n".join(nomes).encode() or b"(nenhum projeto)"
        self.send_response(200); self.end_headers(); self.wfile.write(corpo)

    def do_PUT(self):
        nome = Path(self.path).name
        if Path(nome).suffix not in EXTS:
            self.send_response(400); self.end_headers(); return
        dados = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / nome).write_bytes(dados)
        self.send_response(201); self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 6200), Handler).serve_forever()
