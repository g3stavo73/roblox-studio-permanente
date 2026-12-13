#!/usr/bin/env python3
"""Studio Permanente - supervisor do Roblox Studio (Vinegar/Wine) em Linux.

Resolve, de forma reproduzivel e permanente, os problemas encontrados ao
rodar o Roblox Studio numa VM Linux sem GPU (Ubuntu 24.04, container):

1. `flatpak run` quebra: o container bloqueia o loopback do bubblewrap
   (bwrap: loopback: Failed RTM_NEWADDR -> ldconfig failed).
   -> Rodamos o binario do Vinegar direto, com o loader/libs do runtime
      Flatpak, sem sandbox.
2. Download do WebView2 da Microsoft falha (conexao resetada).
   -> WebView desativado na config do Vinegar (webview = ""); o login do
      Studio cai para "Login via Browser".
3. DXVK crasha na inicializacao sobre renderizacao por software.
   -> renderer = "Vulkan" (Vulkan nativo do Studio sobre Lavapipe).
4. O Lavapipe do runtime Flatpak exige glibc mais nova que a do host.
   -> Mesa Vulkan/EGL do proprio host via apt (mesa-vulkan-drivers, libegl1).
5. Pacotes apt somem quando a VM e substituida.
   -> O supervisor verifica e reinstala o que faltar antes de lancar.
6. O Studio parado consome ~1,6 GB e ja foi morto por OOM.
   -> Guarda de RAM: so lanca com memoria disponivel suficiente e
      reinicia com backoff se cair/morrer.

Uso:
    studio_permanente.py run                  # supervisiona (uso do systemd)
    studio_permanente.py status [--json]      # mostra o estado atual
    studio_permanente.py screenshot [arq.png]
    studio_permanente.py install              # instala dependencias + config
    studio_permanente.py update [--verify-seconds N]
    studio_permanente.py --version

Somente biblioteca padrao do Python 3. Sem senha, sem login: o Studio
para na tela de login e quem loga e o dono da conta, pelo navegador.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

HOME = Path.home()
STATE_DIR = HOME / ".local" / "share" / "studio-permanente"
LOG_FILE = STATE_DIR / "studio.log"
DISPLAY = os.environ.get("STUDIO_DISPLAY", ":99")
SCREEN = os.environ.get("STUDIO_SCREEN", "1280x720x24")
MIN_AVAILABLE_KB = int(os.environ.get("STUDIO_MIN_AVAILABLE_MB", "1200")) * 1024
MAX_LOG_BYTES = int(os.environ.get("STUDIO_MAX_LOG_BYTES", str(5 * 1024 * 1024)))
RESTART_BACKOFF_S = (10, 30, 60, 120, 300)
VINEGAR_APP_ID = "org.vinegarhq.Vinegar"

VINEGAR_CONFIG = """\
[studio]
webview = ""
renderer = "Vulkan"
discord_rpc = false
gamemode = false
"""

HOST_PACKAGES = ["mesa-vulkan-drivers", "libegl1", "flatpak", "xvfb",
                 "ffmpeg", "x11vnc", "websockify", "novnc"]
HOST_MARKERS = [Path("/usr/share/vulkan/icd.d/lvp_icd.json"),
                Path("/usr/lib/x86_64-linux-gnu/libEGL.so.1")]

_STOP = threading.Event()
_CHILDREN: list[subprocess.Popen] = []


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def log(msg: str, log_file: Path | None = None) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    if os.environ.get("STUDIO_LOG_STDERR") == "1":
        return
    target = log_file or LOG_FILE
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.stat().st_size > MAX_LOG_BYTES:
            target.replace(target.with_name(target.name + ".1"))
        with target.open("a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def parse_screen(screen: str) -> tuple[int, int]:
    """Valida 'LARGURAxALTURAxPROF' e devolve (largura, altura)."""
    match = re.fullmatch(r"(\d+)x(\d+)(?:x\d+)?", screen.strip())
    if not match:
        raise ValueError(f"tela invalida: {screen!r} (esperado LARGURAxALTURAxPROF)")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 320 or height < 240:
        raise ValueError(f"tela pequena demais: {width}x{height}")
    return width, height


def display_number(display: str) -> int:
    match = re.fullmatch(r":(\d+)(?:\.\d+)?", display.strip())
    if not match:
        raise ValueError(f"display invalido: {display!r} (esperado :N)")
    return int(match.group(1))


def display_socket(display: str) -> Path:
    return Path("/tmp/.X11-unix") / f"X{display_number(display)}"


def available_kb(meminfo: Path = Path("/proc/meminfo")) -> int:
    for line in meminfo.read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return 0


def studio_pids(pattern: str = "RobloxStudioBeta.exe") -> list[int]:
    if shutil.which("pgrep") is None:
        return []
    out = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True)
    return [int(p) for p in out.stdout.split() if p.isdigit()]


def _run(cmd: Sequence[str], **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    return subprocess.run(cmd, **kwargs)


def apt_install(packages: Sequence[str], runner: Callable = subprocess.run,
                sleep: Callable[[float], None] = time.sleep) -> None:
    """Instala pacotes do host, esperando o lock do apt se necessario."""
    update_cmd = ["apt-get", "update", "-qq"]
    for attempt in range(1, 41):
        result = runner(update_cmd, capture_output=True, text=True)
        if result.returncode == 0:
            break
        log(f"apt ocupado (tentativa {attempt}), aguardando...")
        sleep(15)
    else:
        raise RuntimeError("apt-get update falhou 40 vezes; lock preso?")

    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    install_cmd = ["apt-get", "install", "-y", "-qq",
                   "--no-install-recommends", *packages]
    for attempt in range(1, 41):
        result = runner(install_cmd, capture_output=True, text=True, env=env)
        if result.returncode == 0:
            return
        log(f"apt install ocupado/falhou (tentativa {attempt}), aguardando...")
        sleep(15)
    raise RuntimeError("apt-get install falhou 40 vezes")


def ensure_host_packages(packages: Sequence[str] | None = None,
                         markers: Sequence[Path] | None = None) -> None:
    packages = list(packages or HOST_PACKAGES)
    markers = list(markers or HOST_MARKERS)
    missing = [str(p) for p in markers if not p.exists()]
    if missing or shutil.which("flatpak") is None or shutil.which("Xvfb") is None:
        if os.geteuid() != 0:
            log(f"Dependencias do host faltando ({missing or 'flatpak/Xvfb'}); "
                "sem root, rode 'sudo python3 studio_permanente.py deps'.")
            return
        log(f"Dependencias do host faltando ({missing or 'flatpak/Xvfb'}); "
            "reinstalando (a VM pode ter sido substituida)...")
        apt_install(packages)
    else:
        log("Dependencias do host presentes.")


# --------------------------------------------------------------------------
# Vinegar / Studio
# --------------------------------------------------------------------------
def flatpak_root(flatpak_home: Path = HOME) -> Path:
    return flatpak_home / ".local" / "share" / "flatpak"


def vinegar_files(flatpak_home: Path = HOME) -> Path:
    return (flatpak_root(flatpak_home) / "app" / VINEGAR_APP_ID
            / "x86_64" / "stable" / "active" / "files")


def vinegar_binary(flatpak_home: Path = HOME) -> Path:
    return vinegar_files(flatpak_home) / "bin" / "vinegar"


def ensure_vinegar(flatpak_home: Path = HOME) -> Path:
    app = vinegar_binary(flatpak_home)
    if app.exists():
        return app
    if shutil.which("flatpak") is None:
        raise RuntimeError("flatpak nao encontrado; rode 'install' primeiro")
    log("Instalando Vinegar via Flathub (user install)...")
    _run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
          "https://dl.flathub.org/repo/flathub.flatpakrepo"], check=True)
    _run(["flatpak", "install", "--user", "-y", "flathub", VINEGAR_APP_ID],
         check=True)
    return app


def vinegar_config_path(home: Path = HOME) -> Path:
    return home / ".config" / "vinegar" / "config.toml"


def ensure_config(home: Path = HOME) -> None:
    cfg = vinegar_config_path(home)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    if not cfg.exists() or cfg.read_text() != VINEGAR_CONFIG:
        cfg.write_text(VINEGAR_CONFIG)
        log(f"Config do Vinegar escrita em {cfg} "
            "(webview desligado, renderer Vulkan).")


def ensure_display(display: str = DISPLAY, screen: str = SCREEN,
                   timeout_s: float = 15.0) -> bool:
    """Garante um Xvfb no display pedido; devolve True se o socket existe."""
    socket = display_socket(display)
    if socket.exists():
        return True
    parse_screen(screen)
    log(f"Subindo tela virtual Xvfb {display} {screen}...")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with (STATE_DIR / f"xvfb{display_number(display)}.log").open("ab") as fh:
        try:
            proc = subprocess.Popen(["Xvfb", display, "-screen", "0", screen],
                                    stdout=fh, stderr=fh, start_new_session=True)
        except FileNotFoundError:
            log("Xvfb nao encontrado; rode 'sudo python3 studio_permanente.py deps'.")
            return False
    _CHILDREN.append(proc)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if socket.exists():
            return True
        if proc.poll() is not None:
            log(f"Xvfb {display} morreu (codigo {proc.returncode}).")
            return False
        time.sleep(0.2)
    log(f"Xvfb {display} nao criou {socket} em {timeout_s:.0f}s.")
    return False


def vinegar_env(home: Path = HOME, display: str = DISPLAY,
                flatpak_home: Path = HOME) -> dict[str, str]:
    """Ambiente do Studio.

    `home` e o HOME do processo (config do Vinegar e prefixo Wine); a
    instalacao Flatpak vem de `flatpak_home`, que numa sessao continua
    sendo o HOME real do dono.
    """
    base = flatpak_root(flatpak_home)
    app = vinegar_files(flatpak_home)
    rt = base / "runtime/org.gnome.Platform/x86_64/50/active/files"
    gl = (base / "runtime/org.freedesktop.Platform.GL.default"
          "/x86_64/25.08/active/files")
    runtime_dir = home / ".local" / "share" / "studio-permanente" / "run"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    runtime_dir.chmod(0o700)
    env = dict(os.environ)
    env.update({
        "HOME": str(home),
        "DISPLAY": display,
        "XDG_RUNTIME_DIR": str(runtime_dir),
        "PUREGOTK_LIB_FOLDER": str(rt / "lib/x86_64-linux-gnu"),
        "PKG_CONFIG_PATH": (f"{rt}/lib/x86_64-linux-gnu/pkgconfig:"
                            f"{rt}/share/pkgconfig"),
        "GI_TYPELIB_PATH": str(rt / "lib/x86_64-linux-gnu/girepository-1.0"),
        "XDG_DATA_DIRS": f"{app}/share:{rt}/share:/usr/share",
        "GSETTINGS_SCHEMA_DIR": str(rt / "share/glib-2.0/schemas"),
        "LIBGL_ALWAYS_SOFTWARE": "1",
        "GALLIUM_DRIVER": "llvmpipe",
        # Mesa do host: o Lavapipe do runtime Flatpak exige glibc mais nova.
        "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/lvp_icd.json",
        "GTK_A11Y": "none",
        # Perfil leve: o AvanT orca a fatia; aqui a gente gasta menos dela.
        "LP_NUM_THREADS": "2",          # Lavapipe limitado as 2 threads do orcamento
        "MESA_SHADER_CACHE_DISABLE": "0",
        "WINEDEBUG": "-all",            # sem log do Wine comendo CPU/RAM
        "MALLOC_TRIM_THRESHOLD_": "65536",
        "MALLOC_ARENA_MAX": "2",
        "NO_AT_BRIDGE": "1",
        "_STUDIO_APP": str(app), "_STUDIO_RT": str(rt), "_STUDIO_GL": str(gl),
    })
    return env


def launch(home: Path = HOME, display: str = DISPLAY,
           log_file: Path | None = None,
           flatpak_home: Path = HOME) -> subprocess.Popen:
    env = vinegar_env(home, display, flatpak_home)
    app = Path(env.pop("_STUDIO_APP"))
    rt = Path(env.pop("_STUDIO_RT"))
    gl = Path(env.pop("_STUDIO_GL"))
    cmd = ["dbus-run-session", "--",
           f"{rt}/lib64/ld-linux-x86-64.so.2",
           "--library-path",
           f"{app}/lib:{rt}/lib/x86_64-linux-gnu:{rt}/lib:"
           f"{gl}/lib/x86_64-linux-gnu:{gl}/lib",
           f"{app}/bin/vinegar", "studio", "run"]
    log("Lancando Roblox Studio via Vinegar (binario direto, sem sandbox)...",
        log_file)
    target = log_file or (STATE_DIR / "vinegar.log")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("ab") as fh:
        proc = subprocess.Popen(cmd, env=env, stdout=fh, stderr=fh,
                                start_new_session=True)
    _CHILDREN.append(proc)
    return proc


def stop_children(timeout_s: float = 10.0) -> None:
    for proc in list(_CHILDREN):
        if proc.poll() is not None:
            continue
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            proc.terminate()
    deadline = time.monotonic() + timeout_s
    for proc in list(_CHILDREN):
        try:
            proc.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()
    _CHILDREN.clear()


def _handle_signal(signum, _frame) -> None:
    log(f"Sinal {signum} recebido; encerrando filhos e saindo.")
    _STOP.set()
    stop_children()


def install_signal_handlers() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)


# --------------------------------------------------------------------------
# Hardware artificial (AvanT)
# --------------------------------------------------------------------------
HARDWARE_SPEC = Path(__file__).resolve().parent / "avant" / "studio.hardware.json"


def artificial_hardware(spec_path: Path = HARDWARE_SPEC) -> dict:
    """Carrega e valida o hardware artificial (avant.hardware/v1).

    Fatias logicas sobre capacidade medida do host + GPU de software
    explicitamente simulada. Nao cria CPU, RAM, GPU nem VRAM fisicas:
    declara o orcamento que o Studio pode consumir, e o supervisor
    impoe esse orcamento (guarda de RAM, CPUQuota, MemoryMax).
    """
    spec = json.loads(Path(spec_path).read_text())
    if spec.get("schema") != "avant.hardware/v1":
        raise ValueError(f"schema inesperado: {spec.get('schema')!r}")
    pools = {pool["id"]: pool for pool in spec["pools"]}
    try:
        cpu = pools["cpu-studio"]
        memory = pools["host-studio-memory"]
        gpu = pools["gpu-studio-software"]
    except KeyError as exc:
        raise ValueError(f"pool ausente no hardware artificial: {exc}") from exc
    if cpu.get("parent") != "cpu-ai":
        raise ValueError("cpu-studio deve derivar do pool medido cpu-ai")
    if memory.get("parent") != "host-ai-memory":
        raise ValueError("host-studio-memory deve derivar de host-ai-memory")
    if gpu.get("source") != "simulated":
        raise ValueError("gpu-studio-software deve ser explicitamente simulada")
    ram_bytes = int(memory["bytes"])
    return {"cpu_units": int(cpu["units"]),
            "ram_gb": max(1, ram_bytes // (1024 ** 3)),
            "pools": sorted(pools)}


def avant_verdict(avant_bin: str | None = None,
                  hw: dict | None = None) -> bool | None:
    """Pergunta ao AvanT se cabe a fatia de hardware agora.

    O AvanT nao cria RAM nem CPU: ele descobre a capacidade real da
    maquina e diz se o plano e viavel (exit 0) ou nao (exit 2), para o
    Studio so consumir hardware quando couber sem apertar o resto.
    Sem o binario `avant`, retorna None e vale so a guarda de RAM.
    """
    avant = avant_bin or shutil.which("avant") or os.environ.get("AVANT_BIN")
    if not avant:
        return None
    hw = hw or artificial_hardware()
    try:
        result = _run([avant, "plan", "--cpu-cores", str(hw["cpu_units"]),
                       "--ram-gb", str(hw["ram_gb"])], timeout=60)
    except subprocess.TimeoutExpired:
        log("AvanT: 'avant plan' demorou mais de 60s; ignorando o veredito.")
        return None
    if result.returncode == 0:
        log(f"AvanT: hardware artificial viavel {hw}.")
        return True
    log("AvanT: plano inviavel agora (capacidade real insuficiente); "
        "aguardando para nao consumir hardware a toa.")
    return False


def wait_for_ram(min_kb: int = MIN_AVAILABLE_KB,
                 check_avant: bool = True) -> None:
    while not _STOP.is_set():
        free = available_kb()
        verdict = avant_verdict() if check_avant else True
        if free >= min_kb and verdict is not False:
            return
        log(f"RAM disponivel {free // 1024} MB "
            f"(minimo {min_kb // 1024} MB); aguardando...")
        _STOP.wait(30)


def supervise() -> int:
    ensure_host_packages()
    ensure_vinegar()
    ensure_config()
    ensure_display()
    attempt = 0
    while not _STOP.is_set():
        pids = studio_pids()
        if pids:
            log(f"Studio ja rodando (pids {pids}); monitorando.")
            while studio_pids() and not _STOP.is_set():
                _STOP.wait(30)
            log("Studio encerrou.")
        wait_for_ram()
        if _STOP.is_set():
            break
        proc = launch()
        started = time.time()
        while proc.poll() is None and not _STOP.is_set():
            _STOP.wait(5)
        if _STOP.is_set():
            stop_children()
            break
        lived = int(time.time() - started)
        log(f"Vinegar/Studio saiu apos {lived}s (codigo {proc.returncode}).")
        backoff = RESTART_BACKOFF_S[attempt]
        attempt = 0 if lived > 600 else min(attempt + 1, len(RESTART_BACKOFF_S) - 1)
        log(f"Reiniciando em {backoff}s...")
        _STOP.wait(backoff)
        ensure_host_packages()
        ensure_display()
    return 0


# --------------------------------------------------------------------------
# Status, screenshot e atualizacao
# --------------------------------------------------------------------------
def status(as_json: bool = False) -> int:
    pids = studio_pids()
    cfg = vinegar_config_path()
    data = {
        "studio_running": bool(pids),
        "studio_pids": pids,
        "available_mb": available_kb() // 1024,
        "min_available_mb": MIN_AVAILABLE_KB // 1024,
        "display": DISPLAY,
        "screen": SCREEN,
        "vinegar_binary": str(vinegar_binary()),
        "vinegar_installed": vinegar_binary().exists(),
        "host_markers": {str(p): p.exists() for p in HOST_MARKERS},
        "config": cfg.read_text().strip() if cfg.exists() else None,
    }
    if as_json:
        print(json.dumps(data, indent=2))
        return 0
    print(f"Studio: {'rodando, pids ' + str(pids) if pids else 'parado'}")
    print(f"RAM disponivel: {data['available_mb']} MB "
          f"(minimo p/ lancar: {data['min_available_mb']} MB)")
    for marker in HOST_MARKERS:
        print(f"{marker}: {'ok' if marker.exists() else 'FALTANDO'}")
    print(f"Config: {data['config'] or 'ausente'}")
    return 0


def screenshot(dest: str, display: str = DISPLAY, screen: str = SCREEN) -> int:
    width, height = parse_screen(screen)
    if not ensure_display(display, screen):
        raise RuntimeError(f"tela virtual {display} indisponivel")
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab",
                        "-video_size", f"{width}x{height}", "-i", display,
                        "-frames:v", "1", dest], check=True)
    except FileNotFoundError:
        log("ffmpeg nao encontrado; rode 'sudo python3 studio_permanente.py deps'.")
        return 1
    print(dest)
    return 0


def flatpak_commit(app_id: str = VINEGAR_APP_ID, home: Path = HOME,
                   runner: Callable = _run) -> str | None:
    """Commit instalado do app, ou None se o flatpak nao souber responder."""
    if shutil.which("flatpak") is None:
        return None
    result = runner(["flatpak", "info", "--user", "--show-commit", app_id])
    if result.returncode != 0:
        return None
    commit = result.stdout.strip()
    return commit or None


def verify_installation(home: Path = HOME, seconds: int = 0,
                        launcher: Callable | None = None) -> bool:
    """Confere a instalacao; com seconds > 0, abre o Studio e espera."""
    if not vinegar_binary().exists():
        log(f"Verificacao: binario do Vinegar ausente em {vinegar_binary()}.")
        return False
    if not vinegar_config_path(home).exists():
        log("Verificacao: config do Vinegar ausente.")
        return False
    if seconds <= 0:
        return True
    if not ensure_display():
        return False
    proc = (launcher or launch)(home=home)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            log(f"Verificacao: Studio saiu cedo (codigo {proc.returncode}).")
            return False
        time.sleep(1)
    log(f"Verificacao: Studio permaneceu vivo por {seconds}s.")
    stop_children()
    return True


def update(home: Path = HOME, verify_seconds: int = 0,
           runner: Callable = _run, verifier: Callable | None = None) -> int:
    """Atualiza o Vinegar e reverte se a verificacao falhar.

    Retorna 0 (atualizado e verificado), 2 (revertido) ou 1 (sem volta).
    """
    if shutil.which("flatpak") is None:
        log("Atualizacao: flatpak nao encontrado.")
        return 1
    before = flatpak_commit(home=home, runner=runner)
    log(f"Atualizacao: commit atual {before or 'desconhecido'}.")
    result = runner(["flatpak", "update", "--user", "-y"])
    if result.returncode != 0:
        log("Atualizacao: 'flatpak update' falhou; nada foi revertido.")
        return 1
    ok = (verifier or (lambda: verify_installation(home, verify_seconds)))()
    if ok:
        log("Atualizacao: concluida e verificada.")
        return 0
    if not before:
        log("Atualizacao: verificacao falhou e nao ha commit anterior para voltar.")
        return 1
    log(f"Atualizacao: verificacao falhou; revertendo para {before}...")
    result = runner(["flatpak", "update", "--user", "-y",
                     f"--commit={before}", VINEGAR_APP_ID])
    if result.returncode == 0:
        log("Atualizacao: revertida para a ultima versao boa.")
        return 2
    log("Atualizacao: rollback tambem falhou; intervencao manual necessaria.")
    return 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version="studio-permanente 1.0.0")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="supervisiona o Studio (uso do systemd)")
    status_p = sub.add_parser("status", help="mostra o estado atual")
    status_p.add_argument("--json", action="store_true", help="saida JSON")
    shot = sub.add_parser("screenshot", help="salva um PNG da tela virtual")
    shot.add_argument("dest", nargs="?", default="studio.png")
    sub.add_parser("install", help="instala Vinegar + config (como o dono)")
    sub.add_parser("deps", help="instala dependencias do host (requer root)")
    upd = sub.add_parser("update", help="atualiza o Vinegar com rollback")
    upd.add_argument("--verify-seconds", type=int, default=0,
                     help="abre o Studio por N segundos para validar")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    command = args.command or "status"
    if command == "run":
        install_signal_handlers()
        try:
            return supervise()
        finally:
            stop_children()
    if command == "deps":
        if os.geteuid() != 0:
            log("deps requer root: rode 'sudo python3 studio_permanente.py deps'.")
            return 1
        try:
            ensure_host_packages()
        except subprocess.CalledProcessError as exc:
            log(f"Falha ao instalar dependencias: {exc}")
            return 1
        log("Dependencias do host instaladas.")
        return 0
    if command == "install":
        if os.geteuid() == 0:
            if os.environ.get("SUDO_USER"):
                log("install como root instalaria o Flatpak no HOME do root; "
                    "rode sem sudo, como o dono da conta.")
                return 1
            ensure_host_packages()
        else:
            log("Sem root: pulando apt (use 'deps' como root se faltar algo).")
        try:
            ensure_vinegar()
            ensure_config()
        except (RuntimeError, subprocess.CalledProcessError) as exc:
            log(f"Falha na instalacao: {exc}")
            return 1
        log("Instalacao concluida.")
        return 0
    if command == "screenshot":
        return screenshot(args.dest)
    if command == "update":
        return update(verify_seconds=args.verify_seconds)
    return status(getattr(args, "json", False))


if __name__ == "__main__":
    raise SystemExit(main())
