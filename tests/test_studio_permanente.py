import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_permanente as sp


def test_config_desliga_webview_e_usa_vulkan():
    assert 'webview = ""' in sp.VINEGAR_CONFIG
    assert 'renderer = "Vulkan"' in sp.VINEGAR_CONFIG


def test_guarda_de_ram():
    assert sp.MIN_AVAILABLE_KB >= 1024 * 1024


def test_env_aponta_mesa_do_host():
    env = sp.vinegar_env()
    assert env["VK_ICD_FILENAMES"] == "/usr/share/vulkan/icd.d/lvp_icd.json"
    assert env["DISPLAY"] == ":99"


def test_avant_ausente_nao_bloqueia(monkeypatch=None):
    import os, shutil
    old = os.environ.pop("AVANT_BIN", None)
    try:
        if shutil.which("avant") is None:
            assert sp.avant_verdict() is None
    finally:
        if old:
            os.environ["AVANT_BIN"] = old


def test_hardware_artificial_declarado():
    hw = sp.artificial_hardware()
    assert hw["cpu_units"] == 2
    assert hw["ram_gb"] == 2
    assert "gpu-studio-software" in hw["pools"]


def test_sessoes_fila_respeita_ram():
    import studio_sessoes as ss
    assert ss.cabe_mais_uma(2400, 1)
    assert not ss.cabe_mais_uma(1000, 1)
