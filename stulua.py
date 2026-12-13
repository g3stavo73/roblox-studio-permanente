#!/usr/bin/env python3
"""Stulua - permanent Roblox Studio supervisor (Vinegar/Wine) on Linux.

Solves, reproducibly and permanently, the problems found while running
Roblox Studio on a headless Linux VM without a GPU (Ubuntu 24.04, container):

1. `flatpak run` breaks: the container blocks bubblewrap loopback
   (bwrap: loopback: Failed RTM_NEWADDR -> ldconfig failed).
   -> Run the Vinegar binary directly with the Flatpak runtime loader/libs,
      without the sandbox.
2. Microsoft WebView2 download fails (connection reset).
   -> WebView disabled in Vinegar config (webview = ""); Studio login falls
      back to "Login via Browser".
3. DXVK crashes at startup on software rendering.
   -> renderer = "Vulkan" (Studio Vulkan over Lavapipe).
4. The Flatpak runtime Lavapipe requires a newer glibc than the host.
   -> Host Mesa Vulkan/EGL via apt (mesa-vulkan-drivers, libegl1).
5. apt packages disappear when the VM is replaced.
   -> The supervisor checks and reinstalls what is missing before launching.
6. An idle Studio uses ~1.6 GB and has already been OOM-killed.
   -> RAM guard: only launch with enough available memory and restart with
      backoff if it crashes.

Usage:
    stulua.py run                  # supervise (systemd use)
    stulua.py status [--json]      # show the current state
    stulua.py screenshot [file.png]
    stulua.py install              # install dependencies + config
    stulua.py update [--verify-seconds N]
    stulua.py config [--timezone TZ] [--language LANG]
    stulua.py --version

Standard Python 3 only. No password, no login: Studio stops at the login
screen and the account owner signs in through the browser.
"""

from __future__ import annotations

import argparse
import contextlib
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

import stulua_settings as settings_mod

HOME = Path.home()
STATE_DIR = Path(os.environ.get("STULUA_STATE_DIR",
                                HOME / ".local" / "share" / "stulua"))
LOG_FILE = STATE_DIR / "stulua.log"
DISPLAY = os.environ.get("STULUA_DISPLAY", ":99")
SCREEN = os.environ.get("STULUA_SCREEN", "1280x720x24")
MIN_AVAILABLE_KB = int(os.environ.get("STULUA_MIN_AVAILABLE_MB", "1200")) * 1024
MAX_LOG_BYTES = int(os.environ.get("STULUA_MAX_LOG_BYTES", str(5 * 1024 * 1024)))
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
                 "ffmpeg", "x11vnc", "websockify", "novnc", "dbus", "procps"]
HOST_MARKERS = [Path("/usr/share/vulkan/icd.d/lvp_icd.json"),
                Path("/usr/lib/x86_64-linux-gnu/libEGL.so.1")]

_STOP = threading.Event()
_CHILDREN: list[subprocess.Popen] = []


# --------------------------------------------------------------------------
# Utilities
# --------------------------------------------------------------------------
def log(msg: str, log_file: Path | None = None) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    if os.environ.get("STULUA_LOG_STDERR") == "1":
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


def load_settings_safe() -> settings_mod.Settings:
    """Load personalization, falling back to defaults if the file is invalid."""
    try:
        return settings_mod.load()
    except ValueError as exc:
        log(f"Invalid personalization settings ({exc}); using defaults.")
        return settings_mod.Settings()


def parse_screen(screen: str) -> tuple[int, int]:
    """Validate 'WIDTHxHEIGHTxDEPTH' and return (width, height)."""
    match = re.fullmatch(r"(\d+)x(\d+)(?:x\d+)?", screen.strip())
    if not match:
        raise ValueError(f"invalid screen: {screen!r} (expected WIDTHxHEIGHTxDEPTH)")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 320 or height < 240:
        raise ValueError(f"screen too small: {width}x{height}")
    return width, height


def display_number(display: str) -> int:
    match = re.fullmatch(r":(\d+)(?:\.\d+)?", display.strip())
    if not match:
        raise ValueError(f"invalid display: {display!r} (expected :N)")
    return int(match.group(1))


def display_socket(display: str) -> Path:
    return Path("/tmp/.X11-unix") / f"X{display_number(display)}"


def xvfb_pids(display: str) -> list[int]:
    if shutil.which("pgrep") is None:
        return []
    out = subprocess.run(["pgrep", "-f", f"Xvfb {display} "],
                         capture_output=True, text=True)
    return [int(p) for p in out.stdout.split() if p.isdigit()]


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
    """Install host packages, waiting for the apt lock if needed."""
    update_cmd = ["apt-get", "update", "-qq"]
    for attempt in range(1, 41):
        result = runner(update_cmd, capture_output=True, text=True)
        if result.returncode == 0:
            break
        log(f"apt busy (attempt {attempt}), waiting...")
        sleep(15)
    else:
        raise RuntimeError("apt-get update failed 40 times; stuck lock?")

    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    install_cmd = ["apt-get", "install", "-y", "-qq",
                   "--no-install-recommends", *packages]
    for attempt in range(1, 41):
        result = runner(install_cmd, capture_output=True, text=True, env=env)
        if result.returncode == 0:
            return
        log(f"apt install busy/failed (attempt {attempt}), waiting...")
        sleep(15)
    raise RuntimeError("apt-get install failed 40 times")


def ensure_host_packages(packages: Sequence[str] | None = None,
                         markers: Sequence[Path] | None = None) -> None:
    packages = list(packages or HOST_PACKAGES)
    markers = list(markers or HOST_MARKERS)
    missing = [str(p) for p in markers if not p.exists()]
    if missing or shutil.which("flatpak") is None or shutil.which("Xvfb") is None:
        if os.geteuid() != 0:
            log(f"Host dependencies missing ({missing or 'flatpak/Xvfb'}); "
                "without root, run 'sudo python3 stulua.py deps'.")
            return
        log(f"Host dependencies missing ({missing or 'flatpak/Xvfb'}); "
            "reinstalling (the VM may have been replaced)...")
        apt_install(packages)
    else:
        log("Host dependencies present.")


# --------------------------------------------------------------------------
# Vinegar / Studio
# --------------------------------------------------------------------------
def flatpak_root(flatpak_home: Path = HOME) -> Path:
    return flatpak_home / ".local" / "share" / "flatpak"


def vinegar_data(home: Path = HOME) -> Path:
    return home / ".local" / "share" / "vinegar"


def vinegar_files(flatpak_home: Path = HOME) -> Path:
    return (flatpak_root(flatpak_home) / "app" / VINEGAR_APP_ID
            / "x86_64" / "stable" / "active" / "files")


def vinegar_binary(flatpak_home: Path = HOME) -> Path:
    return vinegar_files(flatpak_home) / "bin" / "vinegar"


def flatpak_env(state_dir: Path = STATE_DIR,
                system_bus: Path = Path("/run/dbus/system_bus_socket")
                ) -> dict[str, str]:
    """Environment for flatpak on hosts without a system D-Bus bus.

    Flatpak queries parental controls over the system bus and fails with
    "Could not connect" when /run/dbus does not exist. In that case start
    a private bus in the state directory.
    """
    env = os.environ.copy()
    if env.get("DBUS_SYSTEM_BUS_ADDRESS") or system_bus.exists():
        return env
    daemon = shutil.which("dbus-daemon")
    if daemon is None:
        return env
    bus_dir = state_dir / "dbus"
    bus_dir.mkdir(parents=True, exist_ok=True)
    socket = bus_dir / "system_bus_socket"
    if not socket.exists():
        _run([daemon, "--session", "--fork", "--nopidfile",
              f"--address=unix:path={socket}"], check=False)
    if socket.exists():
        env["DBUS_SYSTEM_BUS_ADDRESS"] = f"unix:path={socket}"
        log("System D-Bus missing; using a private bus for Flatpak.")
    return env


def ensure_vinegar(flatpak_home: Path = HOME) -> Path:
    app = vinegar_binary(flatpak_home)
    if app.exists():
        return app
    if shutil.which("flatpak") is None:
        raise RuntimeError("flatpak not found; run 'install' first")
    log("Installing Vinegar from Flathub (user install)...")
    env = flatpak_env(flatpak_home / ".local" / "share" / "stulua")
    _run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
          "https://dl.flathub.org/repo/flathub.flatpakrepo"], check=True, env=env)
    _run(["flatpak", "install", "--user", "-y", "flathub", VINEGAR_APP_ID],
         check=True, env=env)
    return app


def vinegar_config_path(home: Path = HOME) -> Path:
    return home / ".config" / "vinegar" / "config.toml"


def ensure_config(home: Path = HOME) -> None:
    cfg = vinegar_config_path(home)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    if not cfg.exists() or cfg.read_text() != VINEGAR_CONFIG:
        cfg.write_text(VINEGAR_CONFIG)
        log(f"Vinegar config written to {cfg} "
            "(webview disabled, Vulkan renderer).")


def ensure_display(display: str = DISPLAY, screen: str = SCREEN,
                   timeout_s: float = 15.0) -> bool:
    """Ensure an Xvfb on the requested display; return True if the socket exists."""
    socket = display_socket(display)
    lock = Path(f"/tmp/.X{display_number(display)}-lock")
    with contextlib.suppress(OSError):
        socket.parent.mkdir(mode=0o1777, exist_ok=True)
    if socket.exists() and (xvfb_pids(display) or shutil.which("pgrep") is None):
        return True
    if not xvfb_pids(display):
        lock.unlink(missing_ok=True)
        socket.unlink(missing_ok=True)
    parse_screen(screen)
    log(f"Starting virtual display Xvfb {display} {screen}...")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with (STATE_DIR / f"xvfb{display_number(display)}.log").open("ab") as fh:
        try:
            proc = subprocess.Popen(["Xvfb", display, "-screen", "0", screen],
                                    stdout=fh, stderr=fh, start_new_session=True)
        except FileNotFoundError:
            log("Xvfb not found; run 'sudo python3 stulua.py deps'.")
            return False
    _CHILDREN.append(proc)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if socket.exists():
            return True
        if proc.poll() is not None:
            log(f"Xvfb {display} died (code {proc.returncode}).")
            return False
        time.sleep(0.2)
    log(f"Xvfb {display} did not create {socket} within {timeout_s:.0f}s.")
    return False


def vinegar_env(home: Path = HOME, display: str = DISPLAY,
                flatpak_home: Path = HOME,
                settings: settings_mod.Settings | None = None) -> dict[str, str]:
    """Environment for the Studio process.

    ``home`` is the process HOME (Vinegar config and Wine prefix); the
    Flatpak installation comes from ``flatpak_home``, which for a session
    remains the real owner HOME.
    """
    base = flatpak_root(flatpak_home)
    app = vinegar_files(flatpak_home)
    rt = base / "runtime/org.gnome.Platform/x86_64/50/active/files"
    gl = (base / "runtime/org.freedesktop.Platform.GL.default"
          "/x86_64/25.08/active/files")
    runtime_dir = home / ".local" / "share" / "stulua" / "run"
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
        # Host Mesa: the Flatpak runtime Lavapipe requires a newer glibc.
        "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/lvp_icd.json",
        "GTK_A11Y": "none",
        # Light profile: AvanT budgets the slice; spend less than it.
        "LP_NUM_THREADS": "2",          # Lavapipe limited to the 2 budget threads
        "MESA_SHADER_CACHE_DISABLE": "0",
        "WINEDEBUG": "-all",            # no Wine log eating CPU/RAM
        "MALLOC_TRIM_THRESHOLD_": "65536",
        "MALLOC_ARENA_MAX": "2",
        "NO_AT_BRIDGE": "1",
        "_STULUA_APP": str(app), "_STULUA_RT": str(rt), "_STULUA_GL": str(gl),
    })
    settings_mod.apply_env(env, settings or load_settings_safe())
    return env


def launch(home: Path = HOME, display: str = DISPLAY,
           log_file: Path | None = None,
           flatpak_home: Path = HOME,
           settings: settings_mod.Settings | None = None) -> subprocess.Popen:
    env = vinegar_env(home, display, flatpak_home, settings)
    app = Path(env.pop("_STULUA_APP"))
    rt = Path(env.pop("_STULUA_RT"))
    gl = Path(env.pop("_STULUA_GL"))
    cmd = ["dbus-run-session", "--",
           f"{rt}/lib64/ld-linux-x86-64.so.2",
           "--library-path",
           f"{app}/lib:{rt}/lib/x86_64-linux-gnu:{rt}/lib:"
           f"{gl}/lib/x86_64-linux-gnu:{gl}/lib",
           f"{app}/bin/vinegar", "studio", "run"]
    log("Launching Roblox Studio via Vinegar (direct binary, no sandbox)...",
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
    log(f"Signal {signum} received; stopping children and exiting.")
    _STOP.set()
    stop_children()


def install_signal_handlers() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)


# --------------------------------------------------------------------------
# Artificial hardware (AvanT)
# --------------------------------------------------------------------------
HARDWARE_SPEC = Path(__file__).resolve().parent / "avant" / "stulua.hardware.json"


def artificial_hardware(spec_path: Path = HARDWARE_SPEC) -> dict:
    """Load and validate artificial hardware (avant.hardware/v1).

    Logical slices over measured host capacity plus an explicitly simulated
    software GPU. It does not create physical CPU, RAM, GPU or VRAM: it
    declares the budget Studio may consume, and the supervisor enforces that
    budget (RAM guard, CPUQuota, MemoryMax).
    """
    spec = json.loads(Path(spec_path).read_text())
    if spec.get("schema") != "avant.hardware/v1":
        raise ValueError(f"unexpected schema: {spec.get('schema')!r}")
    pools = {pool["id"]: pool for pool in spec["pools"]}
    try:
        cpu = pools["cpu-studio"]
        memory = pools["host-studio-memory"]
        gpu = pools["gpu-studio-software"]
    except KeyError as exc:
        raise ValueError(f"missing pool in artificial hardware: {exc}") from exc
    if cpu.get("parent") != "cpu-ai":
        raise ValueError("cpu-studio must derive from the measured cpu-ai pool")
    if memory.get("parent") != "host-ai-memory":
        raise ValueError("host-studio-memory must derive from host-ai-memory")
    if gpu.get("source") != "simulated":
        raise ValueError("gpu-studio-software must be explicitly simulated")
    ram_bytes = int(memory["bytes"])
    return {"cpu_units": int(cpu["units"]),
            "ram_gb": max(1, ram_bytes // (1024 ** 3)),
            "pools": sorted(pools)}


def avant_verdict(avant_bin: str | None = None,
                  hw: dict | None = None) -> bool | None:
    """Ask AvanT whether the hardware slice fits right now.

    AvanT does not create RAM or CPU: it discovers the real machine capacity
    and says whether the plan is viable (exit 0) or not (exit 2), so Studio
    only consumes hardware when it fits without squeezing everything else.
    Without the `avant` binary it returns None and only the RAM guard applies.
    """
    avant = avant_bin or shutil.which("avant") or os.environ.get("AVANT_BIN")
    if not avant:
        return None
    hw = hw or artificial_hardware()
    try:
        result = _run([avant, "plan", "--cpu-cores", str(hw["cpu_units"]),
                       "--ram-gb", str(hw["ram_gb"])], timeout=60)
    except subprocess.TimeoutExpired:
        log("AvanT: 'avant plan' took more than 60s; ignoring the verdict.")
        return None
    if result.returncode == 0:
        log(f"AvanT: artificial hardware viable {hw}.")
        return True
    log("AvanT: plan not viable now (insufficient real capacity); "
        "waiting so we do not waste hardware.")
    return False


def wait_for_ram(min_kb: int = MIN_AVAILABLE_KB,
                 check_avant: bool = True) -> None:
    while not _STOP.is_set():
        free = available_kb()
        verdict = avant_verdict() if check_avant else True
        if free >= min_kb and verdict is not False:
            return
        log(f"Available RAM {free // 1024} MB "
            f"(minimum {min_kb // 1024} MB); waiting...")
        _STOP.wait(30)


def supervise() -> int:
    ensure_host_packages()
    ensure_vinegar()
    ensure_config()
    described = settings_mod.describe(load_settings_safe())
    log(f"Personalization: timezone={described['timezone']} "
        f"language={described['language']} ({described['locale']}).")
    ensure_display()
    attempt = 0
    while not _STOP.is_set():
        pids = studio_pids()
        if pids:
            log(f"Studio already running (pids {pids}); monitoring.")
            while studio_pids() and not _STOP.is_set():
                _STOP.wait(30)
            log("Studio exited.")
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
        log(f"Vinegar/Studio exited after {lived}s (code {proc.returncode}).")
        backoff = RESTART_BACKOFF_S[attempt]
        attempt = 0 if lived > 600 else min(attempt + 1, len(RESTART_BACKOFF_S) - 1)
        log(f"Restarting in {backoff}s...")
        _STOP.wait(backoff)
        ensure_host_packages()
        ensure_display()
    return 0


# --------------------------------------------------------------------------
# Status, screenshot and update
# --------------------------------------------------------------------------
def status(as_json: bool = False) -> int:
    pids = studio_pids()
    cfg = vinegar_config_path()
    settings = load_settings_safe()
    data = {
        "studio_running": bool(pids),
        "studio_pids": pids,
        "available_mb": available_kb() // 1024,
        "min_available_mb": MIN_AVAILABLE_KB // 1024,
        "display": DISPLAY,
        "screen": SCREEN,
        "settings": settings_mod.describe(settings),
        "vinegar_binary": str(vinegar_binary()),
        "vinegar_installed": vinegar_binary().exists(),
        "host_markers": {str(p): p.exists() for p in HOST_MARKERS},
        "config": cfg.read_text().strip() if cfg.exists() else None,
    }
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    print(f"Studio: {'running, pids ' + str(pids) if pids else 'stopped'}")
    print(f"RAM available: {data['available_mb']} MB "
          f"(launch minimum: {data['min_available_mb']} MB)")
    studio_time = data["settings"]
    print(f"Studio time: {studio_time['local_time']} "
          f"({studio_time['timezone']}, UTC{studio_time['utc_offset'][:3]}:"
          f"{studio_time['utc_offset'][3:]})")
    print(f"Language: {studio_time['language_name']} "
          f"({studio_time['language']}, {studio_time['locale']})")
    for marker in HOST_MARKERS:
        print(f"{marker}: {'ok' if marker.exists() else 'MISSING'}")
    print(f"Config: {data['config'] or 'missing'}")
    return 0


def screenshot(dest: str, display: str = DISPLAY, screen: str = SCREEN) -> int:
    width, height = parse_screen(screen)
    if not ensure_display(display, screen):
        raise RuntimeError(f"virtual display {display} unavailable")
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab",
                        "-video_size", f"{width}x{height}", "-i", display,
                        "-frames:v", "1", dest], check=True)
    except FileNotFoundError:
        log("ffmpeg not found; run 'sudo python3 stulua.py deps'.")
        return 1
    print(dest)
    return 0


def flatpak_commit(app_id: str = VINEGAR_APP_ID, home: Path = HOME,
                   runner: Callable = _run) -> str | None:
    """Installed app commit, or None if flatpak cannot answer."""
    if shutil.which("flatpak") is None:
        return None
    result = runner(["flatpak", "info", "--user", "--show-commit", app_id])
    if result.returncode != 0:
        return None
    commit = result.stdout.strip()
    return commit or None


def verify_installation(home: Path = HOME, seconds: int = 0,
                        launcher: Callable | None = None) -> bool:
    """Check the installation; with seconds > 0, open Studio and wait."""
    if not vinegar_binary().exists():
        log(f"Verification: Vinegar binary missing at {vinegar_binary()}.")
        return False
    if not vinegar_config_path(home).exists():
        log("Verification: Vinegar config missing.")
        return False
    if seconds <= 0:
        return True
    if not ensure_display():
        return False
    proc = (launcher or launch)(home=home)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            log(f"Verification: Studio exited early (code {proc.returncode}).")
            return False
        time.sleep(1)
    log(f"Verification: Studio stayed alive for {seconds}s.")
    stop_children()
    return True


def update(home: Path = HOME, verify_seconds: int = 0,
           runner: Callable = _run, verifier: Callable | None = None,
           force_verification_failure: bool = False) -> int:
    """Update Vinegar and roll back if verification fails.

    Returns 0 (updated and verified), 2 (rolled back) or 1 (no recovery).
    ``force_verification_failure`` exercises the rollback path deliberately.
    """
    if shutil.which("flatpak") is None:
        log("Update: flatpak not found.")
        return 1
    before = flatpak_commit(home=home, runner=runner)
    log(f"Update: current commit {before or 'unknown'}.")
    env = flatpak_env(home / ".local" / "share" / "stulua")
    result = runner(["flatpak", "update", "--user", "-y"], env=env)
    if result.returncode != 0:
        log("Update: 'flatpak update' failed; nothing was rolled back.")
        return 1
    if force_verification_failure:
        log("Update: forcing verification failure to exercise rollback.")
        ok = False
    else:
        try:
            ok = (verifier or (lambda: verify_installation(home, verify_seconds)))()
        except Exception as exc:
            log(f"Update: verification raised {exc!r}; treating as failure.")
            ok = False
    if ok:
        log("Update: completed and verified.")
        return 0
    if not before:
        log("Update: verification failed and there is no previous commit to return to.")
        return 1
    log(f"Update: verification failed; rolling back to {before}...")
    result = runner(["flatpak", "update", "--user", "-y",
                     f"--commit={before}", VINEGAR_APP_ID], env=env)
    if result.returncode != 0:
        log("Update: rollback also failed; manual intervention required.")
        return 1
    after = flatpak_commit(home=home, runner=runner)
    if after and after != before:
        log(f"Update: rollback returned success but commit is {after}, "
            f"expected {before}; manual intervention required.")
        return 1
    if after is None:
        log("Update: rollback command succeeded but flatpak did not report "
            "the resulting commit; verify manually.")
    log("Update: rolled back to the last good version.")
    return 2


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def configure(args: argparse.Namespace) -> int:
    if args.list_languages:
        for item in settings_mod.list_languages():
            print(f"{item['code']:<6} {item['name']}")
        return 0
    if args.list_timezones:
        print("\n".join(settings_mod.list_timezones()))
        return 0
    try:
        current = settings_mod.load(use_env=False)
    except ValueError as exc:
        log(f"config: {exc}")
        return 2
    if args.timezone or args.language:
        try:
            current = settings_mod.Settings(
                timezone=args.timezone or current.timezone,
                language=args.language or current.language,
            ).validated()
        except ValueError as exc:
            log(f"config: {exc}")
            return 2
        path = settings_mod.save(current)
        log(f"Settings saved to {path}.")
    described = settings_mod.describe(current)
    if args.json:
        print(json.dumps(described, indent=2, ensure_ascii=False))
    else:
        print(f"Timezone: {described['timezone']} "
              f"(setting: {described['timezone_setting']})")
        print(f"Language: {described['language_name']} "
              f"({described['language']}, {described['locale']})")
        print(f"Studio time: {described['local_time']} "
              f"(UTC{described['utc_offset'][:3]}:{described['utc_offset'][3:]})")
        print(f"Settings file: {settings_mod.settings_path()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version="stulua 2.1.0")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="supervise the Studio (systemd use)")
    status_p = sub.add_parser("status", help="show the current state")
    status_p.add_argument("--json", action="store_true", help="JSON output")
    shot = sub.add_parser("screenshot", help="save a PNG of the virtual screen")
    shot.add_argument("dest", nargs="?", default="stulua.png")
    shot.add_argument("--display", default=DISPLAY,
                      help="X display, e.g. :99 or a session display :100")
    sub.add_parser("install", help="install Vinegar + config (as the owner)")
    sub.add_parser("deps", help="install host dependencies (requires root)")
    upd = sub.add_parser("update", help="update Vinegar with rollback")
    upd.add_argument("--verify-seconds", type=int, default=0,
                     help="open the Studio for N seconds to validate")
    upd.add_argument("--force-rollback", action="store_true",
                     help="force verification failure to test rollback")
    cfg = sub.add_parser("config", help="show or change timezone and language")
    cfg.add_argument("--timezone", help="IANA timezone or 'system'")
    cfg.add_argument("--language", help="language code, e.g. en or pt-BR")
    cfg.add_argument("--json", action="store_true", help="JSON output")
    cfg.add_argument("--list-languages", action="store_true",
                     help="list supported languages")
    cfg.add_argument("--list-timezones", action="store_true",
                     help="list IANA timezones")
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
            log("deps requires root: run 'sudo python3 stulua.py deps'.")
            return 1
        try:
            ensure_host_packages()
        except subprocess.CalledProcessError as exc:
            log(f"Failed to install dependencies: {exc}")
            return 1
        log("Host dependencies installed.")
        return 0
    if command == "install":
        if os.geteuid() == 0:
            if os.environ.get("SUDO_USER"):
                log("install as root would put Flatpak in root's HOME; "
                    "run it without sudo, as the account owner.")
                return 1
            ensure_host_packages()
        else:
            log("No root: skipping apt (use 'deps' as root if something is missing).")
        try:
            ensure_vinegar()
            ensure_config()
            path = settings_mod.save(settings_mod.load(use_env=False))
            log(f"Personalization settings ready at {path}.")
        except (RuntimeError, ValueError, OSError,
                subprocess.CalledProcessError) as exc:
            log(f"Installation failed: {exc}")
            return 1
        log("Installation complete.")
        return 0
    if command == "config":
        return configure(args)
    if command == "screenshot":
        return screenshot(args.dest, display=args.display)
    if command == "update":
        return update(verify_seconds=args.verify_seconds,
                      force_verification_failure=args.force_rollback)
    return status(getattr(args, "json", False))


if __name__ == "__main__":
    raise SystemExit(main())
