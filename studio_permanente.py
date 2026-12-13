#!/usr/bin/env python3
"""Studio Permanente — supervisor do Roblox Studio (via Vinegar/Wine) em VM Linux.

Resolve, de forma reproduzível e permanente, os problemas encontrados ao rodar
o Roblox Studio numa VM Linux sem GPU (Ubuntu 24.04, container):

1. `flatpak run` quebra: o container bloqueia o loopback do bubblewrap
   (bwrap: loopback: Failed RTM_NEWADDR -> ldconfig failed).
   -> Rodamos o binário do Vinegar direto, com o loader/libs do runtime
      Flatpak, sem sandbox.
2. Download do WebView2 da Microsoft falha (conexão resetada).
   -> WebView desativado na config do Vinegar (webview = ""); o login do
      Studio cai para "Login via Browser".
3. DXVK crasha na inicialização sobre renderização por software.
   -> renderer = "Vulkan" (Vulkan nativo do Studio sobre Lavapipe).
4. O Lavapipe do runtime Flatpak exige glibc mais nova que a do host.
   -> Mesa Vulkan/EGL do próprio host via apt (mesa-vulkan-drivers, libegl1).
5. Pacotes apt somem quando a VM é substituída.
   -> O supervisor verifica e reinstala o que faltar antes de lançar.
6. O Studio parado consome ~1,6 GB e já foi morto por OOM.
   -> Guarda de RAM: só lança com memória disponível suficiente e
      reinicia com backoff se cair/morrer.

Uso:
    studio_permanente.py run        # supervisiona (uso do systemd)
    studio_permanente.py status     # mostra o estado atual
    studio_permanente.py screenshot [arquivo.png]
    studio_permanente.py install    # instala dependências + config

Somente biblioteca padrão do Python 3. Sem senha, sem login: o Studio
para na tela de login e quem loga é o dono da conta, pelo navegador.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
STATE_DIR = HOME / ".local" / "share" / "studio-permanente"
LOG_FILE = STATE_DIR / "studio.log"
DISPLAY = ":99"
SCREEN = os.environ.get("STUDIO_SCREEN", "1280x720x24")  # leve: menos framebuffer

# Memória disponível mínima para lançar o Studio (ele usa ~1,6 GB parado).
MIN_AVAILABLE_KB = int(os.environ.get("STUDIO_MIN_AVAILABLE_MB", "1200")) * 1024
RESTART_BACKOFF_S = [10, 30, 60, 120, 300]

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


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a") as fh:
        fh.write(line + "\n")


def available_kb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return 0


def studio_pids() -> list[int]:
    out = subprocess.run(["pgrep", "-f", "RobloxStudioBeta.exe"],
                         capture_output=True, text=True)
    return [int(p) for p in out.stdout.split() if p.isdigit()]


def apt_install(packages: list[str]) -> None:
    """Instala pacotes do host, esperando o lock do apt se necessário."""
    for attempt in range(1, 41):
        r = subprocess.run(["apt-get", "update", "-qq"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            break
        log(f"apt ocupado (tentativa {attempt}), aguardando...")
        time.sleep(15)
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    subprocess.run(["apt-get", "install", "-y", "-qq",
                    "--no-install-recommends", *packages],
                   check=True, env=env)


def ensure_host_packages() -> None:
    missing = [str(p) for p in HOST_MARKERS if not p.exists()]
    if missing or shutil.which("flatpak") is None or shutil.which("Xvfb") is None:
        log(f"Dependências do host faltando ({missing or 'flatpak/Xvfb'}); "
            "reinstalando (a VM pode ter sido substituída)...")
        apt_install(HOST_PACKAGES)
    else:
        log("Dependências do host presentes.")


def ensure_vinegar() -> Path:
    app = (HOME / ".local/share/flatpak/app/org.vinegarhq.Vinegar"
           "/x86_64/stable/active/files/bin/vinegar")
    if not app.exists():
        log("Instalando Vinegar via Flathub (user install)...")
        subprocess.run(["flatpak", "remote-add", "--user", "--if-not-exists",
                        "flathub",
                        "https://dl.flathub.org/repo/flathub.flatpakrepo"],
                       check=True)
        subprocess.run(["flatpak", "install", "--user", "-y", "flathub",
                        "org.vinegarhq.Vinegar"], check=True)
    return app


def ensure_config() -> None:
    cfg = HOME / ".config" / "vinegar" / "config.toml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    if not cfg.exists() or cfg.read_text() != VINEGAR_CONFIG:
        cfg.write_text(VINEGAR_CONFIG)
        log(f"Config do Vinegar escrita em {cfg} "
            "(webview desligado, renderer Vulkan).")


def ensure_display() -> None:
    if Path("/tmp/.X11-unix/X99").exists():
        return
    log(f"Subindo tela virtual Xvfb {DISPLAY} {SCREEN}...")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with (STATE_DIR / "xvfb.log").open("ab") as fh:
        subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", SCREEN],
                         stdout=fh, stderr=fh, start_new_session=True)
    time.sleep(2)


def vinegar_env() -> dict[str, str]:
    base = HOME / ".local/share/flatpak"
    app = base / "app/org.vinegarhq.Vinegar/x86_64/stable/active/files"
    rt = base / "runtime/org.gnome.Platform/x86_64/50/active/files"
    gl = (base / "runtime/org.freedesktop.Platform.GL.default"
          "/x86_64/25.08/active/files")
    runtime_dir = STATE_DIR / "run"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    runtime_dir.chmod(0o700)
    env = dict(os.environ)
    env.update({
        "DISPLAY": DISPLAY,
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


def launch() -> subprocess.Popen:
    env = vinegar_env()
    app, rt, gl = env.pop("_STUDIO_APP"), env.pop("_STUDIO_RT"), env.pop("_STUDIO_GL")
    cmd = ["dbus-run-session", "--",
           f"{rt}/lib64/ld-linux-x86-64.so.2",
           "--library-path",
           f"{app}/lib:{rt}/lib/x86_64-linux-gnu:{rt}/lib:"
           f"{gl}/lib/x86_64-linux-gnu:{gl}/lib",
           f"{app}/bin/vinegar", "studio", "run"]
    log("Lançando Roblox Studio via Vinegar (binário direto, sem sandbox)...")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    fh = (STATE_DIR / "vinegar.log").open("ab")
    return subprocess.Popen(cmd, env=env, stdout=fh, stderr=fh,
                            start_new_session=True)


HARDWARE_SPEC = Path(__file__).resolve().parent / "avant" / "studio.hardware.json"


def artificial_hardware() -> dict:
    """Carrega e valida o hardware artificial do projeto (avant.hardware/v1).

    Fatias logicas sobre capacidade medida do host + GPU de software
    explicitamente simulada. Nao cria CPU, RAM, GPU nem VRAM fisicas:
    declara o orcamento que o Studio pode consumir, e o supervisor
    impoe esse orcamento (guarda de RAM, CPUQuota, MemoryMax).
    """
    spec = json.loads(HARDWARE_SPEC.read_text())
    assert spec["schema"] == "avant.hardware/v1", spec.get("schema")
    pools = {pool["id"]: pool for pool in spec["pools"]}
    cpu_units = pools["cpu-studio"]["units"]
    ram_bytes = pools["host-studio-memory"]["bytes"]
    assert pools["cpu-studio"]["parent"] == "cpu-ai"
    assert pools["host-studio-memory"]["parent"] == "host-ai-memory"
    assert pools["gpu-studio-software"]["source"] == "simulated"
    return {"cpu_units": cpu_units, "ram_gb": max(1, ram_bytes // (1024 ** 3)),
            "pools": sorted(pools)}


def avant_verdict() -> bool | None:
    """Pergunta ao AvanT se cabe uma fatia de 2 núcleos / 2 GB agora.

    O AvanT não cria RAM nem CPU: ele descobre a capacidade real da
    máquina e diz se o plano é viável (exit 0) ou não (exit 2), para o
    Studio só consumir hardware quando couber sem apertar o resto.
    Sem o binário `avant`, retorna None e vale só a guarda de RAM.
    """
    avant = shutil.which("avant") or os.environ.get("AVANT_BIN")
    if not avant:
        return None
    hw = artificial_hardware()
    r = subprocess.run([avant, "plan", "--cpu-cores", str(hw["cpu_units"]),
                        "--ram-gb", str(hw["ram_gb"])],
                       capture_output=True, text=True)
    if r.returncode == 0:
        log(f"AvanT: hardware artificial viável {hw}.")
        return True
    log("AvanT: plano inviável agora (capacidade real insuficiente); "
        "aguardando para não consumir hardware à toa.")
    return False


def wait_for_ram() -> None:
    while available_kb() < MIN_AVAILABLE_KB or avant_verdict() is False:
        log(f"RAM disponível {available_kb() // 1024} MB "
            f"(mínimo {MIN_AVAILABLE_KB // 1024} MB); aguardando...")
        time.sleep(30)


def supervise() -> int:
    ensure_host_packages()
    ensure_vinegar()
    ensure_config()
    ensure_display()
    attempt = 0
    while True:
        if studio_pids():
            log(f"Studio já rodando (pids {studio_pids()}); monitorando.")
            while studio_pids():
                time.sleep(30)
            log("Studio encerrou.")
        wait_for_ram()
        proc = launch()
        started = time.time()
        proc.wait()
        lived = int(time.time() - started)
        log(f"Vinegar/Studio saiu após {lived}s (código {proc.returncode}).")
        attempt = 0 if lived > 600 else min(attempt + 1, len(RESTART_BACKOFF_S) - 1)
        backoff = RESTART_BACKOFF_S[attempt]
        log(f"Reiniciando em {backoff}s...")
        time.sleep(backoff)
        ensure_host_packages()
        ensure_display()


def status() -> int:
    pids = studio_pids()
    print(f"Studio: {'rodando, pids ' + str(pids) if pids else 'parado'}")
    print(f"RAM disponível: {available_kb() // 1024} MB "
          f"(mínimo p/ lançar: {MIN_AVAILABLE_KB // 1024} MB)")
    for marker in HOST_MARKERS:
        print(f"{marker}: {'ok' if marker.exists() else 'FALTANDO'}")
    cfg = HOME / ".config" / "vinegar" / "config.toml"
    print(f"Config: {cfg.read_text().strip() if cfg.exists() else 'ausente'}")
    return 0


def screenshot(dest: str) -> int:
    ensure_display()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab",
                    "-video_size", SCREEN.split("x")[0] + "x" + SCREEN.split("x")[1], "-i", DISPLAY,
                    "-frames:v", "1", dest], check=True)
    print(dest)
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "run":
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        return supervise()
    if cmd == "install":
        ensure_host_packages(); ensure_vinegar(); ensure_config()
        log("Instalação concluída.")
        return 0
    if cmd == "screenshot":
        return screenshot(argv[2] if len(argv) > 2 else "studio.png")
    return status()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
