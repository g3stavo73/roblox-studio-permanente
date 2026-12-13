#!/usr/bin/env python3
"""Per-user sessions: one isolated Studio instance per person.

Each session gets its own virtual display (Xvfb), VNC/noVNC ports, Wine
prefix (private HOME) and artificial-hardware slice. The queue respects real
capacity: if available RAM cannot fit another session, creation is refused
unless `--queue` is used, and `start --wait-seconds` waits instead of promising
capacity that does not exist.

Usage:
    stulua_sessions.py create <name> [--queue] [--timezone TZ] [--language LANG]
    stulua_sessions.py start <name> [--wait-seconds N]
    stulua_sessions.py stop <name>
    stulua_sessions.py remove <name> [--data]
    stulua_sessions.py list
    stulua_sessions.py status
    stulua_sessions.py capacity
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import fcntl
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import stulua as sp
import stulua_settings as settings_mod

BASE = Path.home() / ".local" / "share" / "stulua" / "sessions"
STATE_FILE = BASE / "sessions.json"
SCHEMA = "stulua.sessions/v1"
RAM_PER_SESSION_MB = int(os.environ.get("STULUA_SESSION_RAM_MB", "1200"))
DISPLAY_BASE = 100
VNC_BASE = 6000
WEB_BASE = 6100
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


class CapacityError(RuntimeError):
    """There is not enough real RAM for another session."""


class SessionError(RuntimeError):
    """Invalid operation on a session."""


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
def _normalise_session(name: str, data: dict) -> dict:
    """Accept the old Portuguese field names from earlier releases."""
    if "nome" in data:
        data.setdefault("name", data.pop("nome"))
    data.setdefault("name", name)
    if data.get("state") == "definida":
        data["state"] = "defined"
    elif data.get("state") == "ativa":
        data["state"] = "active"
    return data


def load(path: Path = STATE_FILE) -> dict[str, dict]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if isinstance(data, dict) and ("sessions" in data or "sessoes" in data):
        raw = data.get("sessions", data.get("sessoes", {}))
    else:
        raw = data
    return {name: _normalise_session(name, session)
            for name, session in raw.items()}


def save(sessions: dict[str, dict], path: Path = STATE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".",
                                    suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as tmp:
            tmp.write(json.dumps({"schema": SCHEMA, "sessions": sessions},
                                 indent=2))
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_name, path)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def used_indexes(sessions: dict[str, dict]) -> set[int]:
    used = set()
    for session in sessions.values():
        if isinstance(session.get("index"), int):
            used.add(session["index"])
            continue
        display = session.get("display", "")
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


def can_fit_one(available_mb: int, active: int) -> bool:
    return available_mb >= RAM_PER_SESSION_MB * (active + 1)


def port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


# --------------------------------------------------------------------------
# Lifecycle
# --------------------------------------------------------------------------
def session_dir(name: str, base: Path = BASE) -> Path:
    return base / name


def pids_path(name: str, base: Path = BASE) -> Path:
    return session_dir(name, base) / "pids.json"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    return True


def _proc_start(pid: int) -> str | None:
    """Linux starttime of a process, used to detect PID reuse."""
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        fields = raw.rsplit(")", 1)[1].split()
        return fields[19]
    except (OSError, IndexError):
        return None


def _pid_record(pid: int) -> dict:
    return {"pid": pid, "start": _proc_start(pid)}


def _entry_alive(entry) -> bool:
    if isinstance(entry, int):
        return _pid_alive(entry)
    try:
        pid = int(entry["pid"])
    except (KeyError, TypeError, ValueError):
        return False
    if not _pid_alive(pid):
        return False
    expected = entry.get("start")
    return expected is None or _proc_start(pid) == str(expected)


def _read_pid_entries(name: str, base: Path = BASE) -> dict[str, dict]:
    path = pids_path(name, base)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def running_pids(name: str, base: Path = BASE) -> dict[str, int]:
    """Live PIDs whose process identity still matches the recorded one."""
    result = {}
    for key, entry in _read_pid_entries(name, base).items():
        if not _entry_alive(entry):
            continue
        pid = entry if isinstance(entry, int) else entry["pid"]
        result[key] = int(pid)
    return result


def is_running(name: str, base: Path = BASE) -> bool:
    return bool(running_pids(name, base))


def active_count(sessions: dict[str, dict], base: Path = BASE) -> int:
    return sum(1 for name in sessions if is_running(name, base))


def _same_process(pid: int, start: str | None = None) -> bool:
    if not _pid_alive(pid):
        return False
    return start is None or _proc_start(pid) == str(start)


def _terminate(pid: int, start: str | None = None,
               timeout_s: float = 8.0) -> None:
    if not _same_process(pid, start):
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
        if not _same_process(pid, start):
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


@contextlib.contextmanager
def state_lock(path: Path = STATE_FILE):
    """Serialize read-modify-write of the session state across processes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    with lock.open("a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def wait_for_capacity(available_mb: Callable[[], int] | int, active: int,
                      timeout_s: float = 0.0, poll_s: float = 5.0,
                      sleep: Callable[[float], None] = time.sleep,
                      clock: Callable[[], float] = time.monotonic) -> bool:
    """Wait until one more session fits, or return False on timeout."""
    read = available_mb if callable(available_mb) else lambda: available_mb
    deadline = clock() + max(0.0, timeout_s)
    while True:
        if can_fit_one(read(), active):
            return True
        remaining = deadline - clock()
        if remaining <= 0:
            return False
        sleep(min(poll_s, remaining))


def _password_file(session_path: Path) -> Path:
    session_path.mkdir(parents=True, exist_ok=True)
    pass_file = session_path / "vncpass"
    if not pass_file.exists():
        password = "".join(
            ch for ch in base64.b64encode(os.urandom(18)).decode()
            if ch.isalnum()
        )[:16]
        subprocess.run(["x11vnc", "-storepasswd", password, str(pass_file)],
                       check=True, capture_output=True, text=True)
        (session_path / "web-password.txt").write_text(password)
        for path in (pass_file, session_path / "web-password.txt"):
            path.chmod(0o600)
    return pass_file


def _link_shared_vinegar(home: Path, global_home: Path = sp.HOME) -> None:
    """Share Wine and Studio versions between sessions.

    The Wine prefix and appdata stay in the session HOME; only the
    read-only, expensive downloads (kombucha/versions) come from the
    global HOME.
    """
    src_root = sp.vinegar_data(global_home)
    dst_root = sp.vinegar_data(home)
    dst_root.mkdir(parents=True, exist_ok=True)
    for name in ("kombucha", "versions"):
        src = src_root / name
        dst = dst_root / name
        if src.is_dir() and not (dst.is_symlink() or dst.exists()):
            dst.symlink_to(src, target_is_directory=True)


def _require(binary: str) -> str:
    path = shutil.which(binary)
    if path is None:
        raise SessionError(f"missing binary: {binary} (run 'install' first)")
    return path


def session_settings(session: dict) -> settings_mod.Settings:
    """Global settings with optional per-session overrides."""
    base = settings_mod.load()
    return settings_mod.Settings(
        timezone=session.get("timezone") or base.timezone,
        language=session.get("language") or base.language,
    ).validated()


def create(name: str, path: Path = STATE_FILE, base: Path = BASE,
           available_mb: int | None = None, active_now: int | None = None,
           hardware: dict | None = None, timezone: str | None = None,
           language: str | None = None, queue: bool = False) -> dict:
    if not NAME_RE.fullmatch(name):
        raise SessionError(
            "invalid name: use 1-32 characters [a-z0-9_-], starting with a letter/number")
    with state_lock(path):
        sessions = load(path)
        if name in sessions:
            return sessions[name]
        free_mb = sp.available_kb() // 1024 if available_mb is None else available_mb
        running = active_count(sessions, base) if active_now is None else active_now
        fits = can_fit_one(free_mb, running)
        if not fits and not queue:
            raise CapacityError(
                f"available RAM {free_mb} MB cannot fit another session "
                f"({RAM_PER_SESSION_MB} MB x {running + 1}); wait or stop a session")
        index = next_index(sessions)
        hw = hardware or sp.artificial_hardware()
        home = session_dir(name, base)
        home.mkdir(parents=True, exist_ok=True)
        session = {
            "name": name,
            "index": index,
            "display": f":{DISPLAY_BASE + index}",
            "vnc_port": VNC_BASE + index,
            "web_port": WEB_BASE + index,
            "hardware": {"cpu_units": hw["cpu_units"], "ram_gb": hw["ram_gb"],
                         "gpu": "simulated"},
            "home": str(home),
            "state": "defined" if fits else "queued",
        }
        if timezone:
            session["timezone"] = settings_mod.validate_timezone(timezone)
        if language:
            session["language"] = settings_mod.normalize_language(language)
        sessions[name] = session
        save(sessions, path)
        return session


def start(name: str, path: Path = STATE_FILE, base: Path = BASE,
          screen: str = sp.SCREEN, wait_seconds: float = 0.0) -> dict:
    deadline = time.monotonic() + wait_seconds if wait_seconds > 0 else None
    while True:
        sessions = load(path)
        if name not in sessions:
            raise SessionError(f"unknown session: {name}")
        session = sessions[name]
        if is_running(name, base):
            return session
        free_mb = sp.available_kb() // 1024
        running = active_count(sessions, base)
        if can_fit_one(free_mb, running):
            break
        if deadline is None:
            raise CapacityError(
                f"available RAM {free_mb} MB cannot fit session {name} now")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            session["state"] = "queued"
            save(sessions, path)
            raise CapacityError(
                f"session {name} still does not fit after {wait_seconds:.0f}s")
        session["state"] = "waiting"
        save(sessions, path)
        time.sleep(min(5.0, remaining))

    with state_lock(path):
        sessions = load(path)
        session = sessions[name]
        if is_running(name, base):
            return session
        free_mb = sp.available_kb() // 1024
        running = active_count(sessions, base)
        if not can_fit_one(free_mb, running):
            raise CapacityError(
                f"available RAM {free_mb} MB cannot fit session {name} now")
        display = session["display"]
        for port in (session["vnc_port"], session["web_port"]):
            if not port_free(port):
                raise SessionError(f"port {port} is busy; stop the process using it")

        home = Path(session["home"])
        if not sp.vinegar_binary().exists():
            raise SessionError("Vinegar missing; run 'install' before starting a session")
        x11vnc = _require("x11vnc")
        websockify = _require("websockify")
        _require("dbus-run-session")
        sp.ensure_config(home)
        _link_shared_vinegar(home)
        xvfb_before = set(_xvfb_pids(display))
        if not sp.ensure_display(display, screen):
            raise SessionError(f"could not start Xvfb on {display}")

        session_path = session_dir(name, base)
        pass_file = _password_file(session_path)
        log_file = session_path / "session.log"
        pids: dict[str, dict] = {}
        started: list[subprocess.Popen] = []

        try:
            with log_file.open("ab") as fh:
                vnc = subprocess.Popen(
                    [x11vnc, "-display", display, "-localhost",
                     "-rfbport", str(session["vnc_port"]), "-rfbauth", str(pass_file),
                     "-forever", "-shared", "-noxdamage"],
                    stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
            started.append(vnc)
            pids["x11vnc"] = _pid_record(vnc.pid)

            with log_file.open("ab") as fh:
                web = subprocess.Popen(
                    [websockify, "--web=/usr/share/novnc",
                     f"127.0.0.1:{session['web_port']}",
                     f"127.0.0.1:{session['vnc_port']}"],
                    stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
            started.append(web)
            pids["websockify"] = _pid_record(web.pid)

            studio = sp.launch(home=home, display=display,
                               log_file=session_path / "studio.log",
                               flatpak_home=sp.HOME,
                               settings=session_settings(session))
            started.append(studio)
            pids["studio"] = _pid_record(studio.pid)
        except Exception:
            for proc in started:
                _terminate(proc.pid)
            for pid in set(_xvfb_pids(display)) - xvfb_before:
                _terminate(pid)
            raise
        for pid in set(_xvfb_pids(display)) - xvfb_before:
            pids["xvfb"] = _pid_record(pid)

        pids_path(name, base).write_text(json.dumps(pids, indent=2))
        session["state"] = "active"
        save(sessions, path)
        return session


def _stop_processes(session: dict, base: Path = BASE) -> None:
    name = session["name"]
    for entry in _read_pid_entries(name, base).values():
        if not _entry_alive(entry):
            continue
        if isinstance(entry, int):
            _terminate(entry)
        else:
            _terminate(int(entry["pid"]), entry.get("start"))
    display = session.get("display")
    if display:
        for pid in _xvfb_pids(display):
            _terminate(pid)
    pids_path(name, base).unlink(missing_ok=True)


def stop(name: str, path: Path = STATE_FILE, base: Path = BASE) -> bool:
    with state_lock(path):
        sessions = load(path)
        if name not in sessions:
            raise SessionError(f"unknown session: {name}")
        _stop_processes(sessions[name], base)
        sessions[name]["state"] = "defined"
        save(sessions, path)
    return True


def remove(name: str, path: Path = STATE_FILE, base: Path = BASE,
           data: bool = False) -> bool:
    with state_lock(path):
        sessions = load(path)
        if name not in sessions:
            return False
        _stop_processes(sessions[name], base)
        sessions.pop(name, None)
        save(sessions, path)
    if data:
        shutil.rmtree(session_dir(name, base), ignore_errors=True)
    return True



def capacity(available_mb: int | None = None,
             sessions: dict | None = None) -> dict:
    free_mb = sp.available_kb() // 1024 if available_mb is None else available_mb
    running = active_count(sessions or {})
    return {"available_mb": free_mb, "ram_per_session_mb": RAM_PER_SESSION_MB,
            "running": running, "can_start_one_more": can_fit_one(free_mb, running)}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _print(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    create_p = sub.add_parser("create", help="define a session")
    create_p.add_argument("name")
    create_p.add_argument("--timezone", help="IANA timezone or 'system'")
    create_p.add_argument("--language", help="language code, e.g. en or pt-BR")
    create_p.add_argument("--queue", action="store_true",
                          help="define even when RAM does not fit yet")
    start_p = sub.add_parser("start", help="start Xvfb + x11vnc + noVNC + Studio")
    start_p.add_argument("name")
    start_p.add_argument("--wait-seconds", type=float, default=0,
                         help="wait up to N seconds for RAM instead of failing")
    stop_p = sub.add_parser("stop", help="stop the session processes")
    stop_p.add_argument("name")
    remove_p = sub.add_parser("remove", help="remove the session")
    remove_p.add_argument("name")
    remove_p.add_argument("--data", action="store_true",
                          help="also delete the session HOME/Wine prefix")
    sub.add_parser("list", help="list defined sessions")
    sub.add_parser("status", help="show sessions and live processes")
    sub.add_parser("capacity", help="show how many sessions fit now")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "create":
            _print(create(args.name, timezone=args.timezone,
                          language=args.language, queue=args.queue))
        elif args.command == "start":
            _print(start(args.name, wait_seconds=args.wait_seconds))
        elif args.command == "stop":
            stop(args.name)
            print(f"session {args.name} stopped")
        elif args.command == "remove":
            print("removed" if remove(args.name, data=args.data)
                  else "unknown session")
        elif args.command == "capacity":
            _print(capacity())
        elif args.command == "status":
            sessions = load()
            _print({name: {"state": session.get("state"),
                           "pids": running_pids(name),
                           "settings": settings_mod.describe(
                               session_settings(session))}
                    for name, session in sessions.items()})
        else:
            _print(load())
    except (SessionError, CapacityError, ValueError,
            subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
