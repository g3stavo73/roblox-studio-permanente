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
