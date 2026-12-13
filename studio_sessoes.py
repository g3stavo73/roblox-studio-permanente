#!/usr/bin/env python3
"""Sessoes por usuario: uma instancia isolada do Studio por pessoa.

Cada sessao ganha tela virtual (Xvfb), portas VNC/noVNC, prefixo Wine
(HOME proprio) e fatia de hardware artificial proprias. A fila respeita
a capacidade real: se a RAM disponivel nao couber outra sessao
(RAM_POR_SESSAO_MB por sessao), a criacao e recusada em vez de prometer
capacidade inexistente.

Uso:
    studio_sessoes.py criar <nome>
    studio_sessoes.py iniciar <nome>
    studio_sessoes.py parar <nome>
    studio_sessoes.py remover <nome> [--dados]
    studio_sessoes.py listar
    studio_sessoes.py status
    studio_sessoes.py capacidade
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import studio_permanente as sp

BASE = Path.home() / ".local" / "share" / "studio-permanente" / "sessoes"
STATE_FILE = BASE / "sessoes.json"
SCHEMA = "studio.sessions/v1"
RAM_POR_SESSAO_MB = int(os.environ.get("STUDIO_SESSION_RAM_MB", "1200"))
DISPLAY_BASE = 100
VNC_BASE = 6000
WEB_BASE = 6100
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


class CapacityError(RuntimeError):
    """Nao ha RAM real suficiente para mais uma sessao."""


class SessionError(RuntimeError):
    """Operacao invalida sobre uma sessao."""


# --------------------------------------------------------------------------
# Estado
# --------------------------------------------------------------------------
def load(path: Path = STATE_FILE) -> dict[str, dict]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if isinstance(data, dict) and "sessions" in data:
        return data["sessions"]
    return data  # formato antigo: {nome: sessao}


def save(sessions: dict[str, dict], path: Path = STATE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"schema": SCHEMA, "sessions": sessions}, indent=2))
    tmp.replace(path)


def used_indexes(sessions: dict[str, dict]) -> set[int]:
    used = set()
    for sessao in sessions.values():
        if isinstance(sessao.get("index"), int):
            used.add(sessao["index"])
            continue
        display = sessao.get("display", "")
        match = re.fullmatch(r":(\d+)", str(display))
        if match:
            used.add(int(match.group(1)) - DISPLAY_BASE)
    return used


def next_index(sessions: dict[str, dict]) -> int:
    used = used_indexes(sessions)
    index = 0
    while index in used:
        index += 1
    return index


def cabe_mais_uma(available_mb: int, ativas: int) -> bool:
    return available_mb >= RAM_POR_SESSAO_MB * (ativas + 1)


def port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


# --------------------------------------------------------------------------
# Ciclo de vida
# --------------------------------------------------------------------------
def session_dir(nome: str, base: Path = BASE) -> Path:
    return base / nome


def pids_path(nome: str, base: Path = BASE) -> Path:
    return session_dir(nome, base) / "pids.json"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    return True


def running_pids(nome: str, base: Path = BASE) -> dict[str, int]:
    path = pids_path(nome, base)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return {key: pid for key, pid in data.items() if _pid_alive(int(pid))}


def is_running(nome: str, base: Path = BASE) -> bool:
    return bool(running_pids(nome, base))


def ativas(sessions: dict[str, dict], base: Path = BASE) -> int:
    return sum(1 for nome in sessions if is_running(nome, base))


def _terminate(pid: int, timeout_s: float = 8.0) -> None:
    if not _pid_alive(pid):
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return
        time.sleep(0.2)
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return


def _xvfb_pids(display: str) -> list[int]:
    if shutil.which("pgrep") is None:
        return []
    result = subprocess.run(["pgrep", "-f", f"Xvfb {display} "],
                            capture_output=True, text=True)
    return [int(p) for p in result.stdout.split() if p.isdigit()]


def _password_file(sessao_dir: Path) -> Path:
    sessao_dir.mkdir(parents=True, exist_ok=True)
    pass_file = sessao_dir / "vncpass"
    if not pass_file.exists():
        password = "".join(
            ch for ch in base64.b64encode(os.urandom(18)).decode()
            if ch.isalnum()
        )[:16]
        subprocess.run(["x11vnc", "-storepasswd", password, str(pass_file)],
                       check=True, capture_output=True, text=True)
        (sessao_dir / "web-password.txt").write_text(password)
        for path in (pass_file, sessao_dir / "web-password.txt"):
            path.chmod(0o600)
    return pass_file


def _require(binary: str) -> str:
    path = shutil.which(binary)
    if path is None:
        raise SessionError(f"binario ausente: {binary} (rode 'install' antes)")
    return path


def criar(nome: str, path: Path = STATE_FILE, base: Path = BASE,
          available_mb: int | None = None, ativas_agora: int | None = None,
          hardware: dict | None = None) -> dict:
    if not NAME_RE.fullmatch(nome):
        raise SessionError(
            "nome invalido: use 1-32 caracteres [a-z0-9_-], comecando por letra/numero")
    sessions = load(path)
    if nome in sessions:
        return sessions[nome]
    free_mb = sp.available_kb() // 1024 if available_mb is None else available_mb
    running = ativas(sessions, base) if ativas_agora is None else ativas_agora
    if not cabe_mais_uma(free_mb, running):
        raise CapacityError(
            f"RAM disponivel {free_mb} MB nao cabe outra sessao "
            f"({RAM_POR_SESSAO_MB} MB x {running + 1}); aguarde ou pare uma sessao")
    index = next_index(sessions)
    hw = hardware or sp.artificial_hardware()
    home = session_dir(nome, base)
    home.mkdir(parents=True, exist_ok=True)
    sessao = {
        "nome": nome,
        "index": index,
        "display": f":{DISPLAY_BASE + index}",
        "vnc_port": VNC_BASE + index,
        "web_port": WEB_BASE + index,
        "hardware": {"cpu_units": hw["cpu_units"], "ram_gb": hw["ram_gb"],
                     "gpu": "simulated"},
        "home": str(home),
        "state": "definida",
    }
    sessions[nome] = sessao
    save(sessions, path)
    return sessao


def iniciar(nome: str, path: Path = STATE_FILE, base: Path = BASE,
            screen: str = sp.SCREEN) -> dict:
    sessions = load(path)
    if nome not in sessions:
        raise SessionError(f"sessao inexistente: {nome}")
    sessao = sessions[nome]
    if is_running(nome, base):
        return sessao
    free_mb = sp.available_kb() // 1024
    running = ativas(sessions, base)
    if not cabe_mais_uma(free_mb, running):
        raise CapacityError(
            f"RAM disponivel {free_mb} MB nao cabe a sessao {nome} agora")
    display = sessao["display"]
    for porta in (sessao["vnc_port"], sessao["web_port"]):
        if not port_free(porta):
            raise SessionError(f"porta {porta} ocupada; pare o processo que a usa")

    home = Path(sessao["home"])
    if not sp.vinegar_binary().exists():
        raise SessionError("Vinegar ausente; rode 'install' antes de iniciar a sessao")
    x11vnc = _require("x11vnc")
    websockify = _require("websockify")
    _require("dbus-run-session")
    sp.ensure_config(home)
    if not sp.ensure_display(display, screen):
        raise SessionError(f"nao foi possivel subir Xvfb em {display}")

    sessao_dir = session_dir(nome, base)
    pass_file = _password_file(sessao_dir)
    log_file = sessao_dir / "session.log"
    pids: dict[str, int] = {}
    started: list[subprocess.Popen] = []

    try:
        with log_file.open("ab") as fh:
            vnc = subprocess.Popen(
                [x11vnc, "-display", display, "-localhost",
                 "-rfbport", str(sessao["vnc_port"]), "-rfbauth", str(pass_file),
                 "-forever", "-shared", "-noxdamage", "-clipboard"],
                stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
        started.append(vnc)
        pids["x11vnc"] = vnc.pid

        with log_file.open("ab") as fh:
            web = subprocess.Popen(
                [websockify, "--web=/usr/share/novnc",
                 f"127.0.0.1:{sessao['web_port']}",
                 f"127.0.0.1:{sessao['vnc_port']}"],
                stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
        started.append(web)
        pids["websockify"] = web.pid

        studio = sp.launch(home=home, display=display,
                           log_file=sessao_dir / "studio.log",
                           flatpak_home=sp.HOME)
        started.append(studio)
        pids["studio"] = studio.pid
    except Exception:
        for proc in started:
            _terminate(proc.pid)
        raise
    for pid in _xvfb_pids(display):
        pids["xvfb"] = pid

    pids_path(nome, base).write_text(json.dumps(pids, indent=2))
    sessao["state"] = "ativa"
    save(sessions, path)
    return sessao


def parar(nome: str, path: Path = STATE_FILE, base: Path = BASE) -> bool:
    sessions = load(path)
    if nome not in sessions:
        raise SessionError(f"sessao inexistente: {nome}")
    pids = running_pids(nome, base)
    for pid in pids.values():
        _terminate(int(pid))
    display = sessions[nome].get("display")
    if display:
        for pid in _xvfb_pids(display):
            _terminate(pid)
    pids_path(nome, base).unlink(missing_ok=True)
    sessions[nome]["state"] = "definida"
    save(sessions, path)
    return True


def remover(nome: str, path: Path = STATE_FILE, base: Path = BASE,
            dados: bool = False) -> bool:
    sessions = load(path)
    if nome not in sessions:
        return False
    parar(nome, path, base)
    sessions = load(path)
    sessions.pop(nome, None)
    save(sessions, path)
    if dados:
        shutil.rmtree(session_dir(nome, base), ignore_errors=True)
    return True


def capacidade(available_mb: int | None = None,
               sessions: dict | None = None) -> dict:
    free_mb = sp.available_kb() // 1024 if available_mb is None else available_mb
    running = ativas(sessions or {})
    return {"available_mb": free_mb, "ram_per_session_mb": RAM_POR_SESSAO_MB,
            "running": running, "can_start_one_more": cabe_mais_uma(free_mb, running)}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _print(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("criar", "cria a definicao de uma sessao"),
                            ("iniciar", "sobe Xvfb + x11vnc + noVNC + Studio"),
                            ("parar", "encerra os processos da sessao"),
                            ("remover", "remove a sessao")):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("nome")
        if name == "remover":
            cmd.add_argument("--dados", action="store_true",
                             help="apaga tambem o HOME/prefixo Wine da sessao")
    sub.add_parser("listar", help="lista as sessoes definidas")
    sub.add_parser("status", help="mostra sessoes e processos vivos")
    sub.add_parser("capacidade", help="mostra quantas sessoes cabem agora")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "criar":
            _print(criar(args.nome))
        elif args.command == "iniciar":
            _print(iniciar(args.nome))
        elif args.command == "parar":
            parar(args.nome)
            print(f"sessao {args.nome} parada")
        elif args.command == "remover":
            print("removida" if remover(args.nome, dados=args.dados)
                  else "sessao inexistente")
        elif args.command == "capacidade":
            _print(capacidade())
        elif args.command == "status":
            sessions = load()
            _print({nome: {"state": s.get("state"),
                           "pids": running_pids(nome)}
                    for nome, s in sessions.items()})
        else:
            _print(load())
    except (SessionError, CapacityError, subprocess.CalledProcessError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
