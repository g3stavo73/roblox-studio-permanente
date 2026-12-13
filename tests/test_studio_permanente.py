"""Testes do supervisor: config, guardas, hardware artificial e update."""

import json
from types import SimpleNamespace

import pytest

import studio_permanente as sp


def test_config_desliga_webview_e_usa_vulkan():
    assert 'webview = ""' in sp.VINEGAR_CONFIG
    assert 'renderer = "Vulkan"' in sp.VINEGAR_CONFIG


def test_guarda_de_ram():
    assert sp.MIN_AVAILABLE_KB >= 1024 * 1024


def test_parse_screen_aceita_profundidade_opcional():
    assert sp.parse_screen("1280x720x24") == (1280, 720)
    assert sp.parse_screen("800x600") == (800, 600)


@pytest.mark.parametrize("bad", ["", "1280", "axbxc", "100x100", "0x0x24"])
def test_parse_screen_rejeita_valores_invalidos(bad):
    with pytest.raises(ValueError):
        sp.parse_screen(bad)


def test_display_socket_e_numero():
    assert str(sp.display_socket(":99")) == "/tmp/.X11-unix/X99"
    assert str(sp.display_socket(":100.0")) == "/tmp/.X11-unix/X100"
    with pytest.raises(ValueError):
        sp.display_number("99")


def test_env_aponta_mesa_do_host():
    env = sp.vinegar_env()
    assert env["VK_ICD_FILENAMES"] == "/usr/share/vulkan/icd.d/lvp_icd.json"
    assert env["DISPLAY"] == ":99"
    assert env["LP_NUM_THREADS"] == "2"
    assert env["WINEDEBUG"] == "-all"


def test_env_isola_home_da_sessao(tmp_path):
    env = sp.vinegar_env(home=tmp_path, display=":101")
    assert env["HOME"] == str(tmp_path)
    assert env["XDG_RUNTIME_DIR"].startswith(str(tmp_path))
    assert env["DISPLAY"] == ":101"


def test_env_separa_flatpak_do_home_da_sessao(tmp_path):
    flatpak_home = tmp_path / "dono"
    wine_home = tmp_path / "sessao"
    env = sp.vinegar_env(home=wine_home, display=":102",
                         flatpak_home=flatpak_home)
    assert env["HOME"] == str(wine_home)
    assert str(flatpak_home / ".local" / "share" / "flatpak") in env["XDG_DATA_DIRS"]
    assert str(wine_home / ".local" / "share" / "studio-permanente" / "run") == \
        env["XDG_RUNTIME_DIR"]


def test_hardware_artificial_declarado():
    hw = sp.artificial_hardware()
    assert hw["cpu_units"] == 2
    assert hw["ram_gb"] == 2
    assert "gpu-studio-software" in hw["pools"]


def test_hardware_rejeita_schema_errado(tmp_path):
    spec = json.loads(sp.HARDWARE_SPEC.read_text())
    spec["schema"] = "outro/v1"
    bad = tmp_path / "hardware.json"
    bad.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        sp.artificial_hardware(bad)


def test_hardware_exige_gpu_simulada(tmp_path):
    spec = json.loads(sp.HARDWARE_SPEC.read_text())
    for pool in spec["pools"]:
        if pool["id"] == "gpu-studio-software":
            pool["source"] = "physical"
    bad = tmp_path / "hardware.json"
    bad.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        sp.artificial_hardware(bad)


def test_avant_ausente_nao_bloqueia(monkeypatch):
    monkeypatch.delenv("AVANT_BIN", raising=False)
    monkeypatch.setattr(sp.shutil, "which", lambda _name: None)
    assert sp.avant_verdict() is None


def test_avant_usa_exit_code_do_binario():
    assert sp.avant_verdict(avant_bin="/bin/true") is True
    assert sp.avant_verdict(avant_bin="/bin/false") is False


def _fake_runner(calls, update_rc=0):
    def runner(cmd, **_kwargs):
        calls.append(list(cmd))
        if "info" in cmd:
            return SimpleNamespace(returncode=0, stdout="abc123\n", stderr="")
        if "update" in cmd:
            return SimpleNamespace(returncode=update_rc, stdout="", stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="")
    return runner


def test_update_verificado_nao_reverte(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    calls = []
    assert sp.update(runner=_fake_runner(calls), verifier=lambda: True) == 0
    assert not any("--commit=abc123" in call for call in calls)


def test_update_falho_reverte_para_commit_anterior(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    calls = []
    assert sp.update(runner=_fake_runner(calls), verifier=lambda: False) == 2
    assert ["flatpak", "update", "--user", "-y",
            "--commit=abc123", sp.VINEGAR_APP_ID] in calls


def test_update_sem_commit_anterior_nao_reverte(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")

    def runner(cmd, **_kwargs):
        return SimpleNamespace(returncode=0 if "update" in cmd else 1,
                               stdout="", stderr="")

    assert sp.update(runner=runner, verifier=lambda: False) == 1


def test_update_com_flatpak_ausente(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: None)
    assert sp.update(runner=_fake_runner([]), verifier=lambda: True) == 1


def test_status_json(capsys, monkeypatch):
    monkeypatch.setattr(sp, "studio_pids", lambda: [])
    monkeypatch.setattr(sp, "available_kb", lambda: 2048 * 1024)
    assert sp.status(as_json=True) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["studio_running"] is False
    assert data["available_mb"] == 2048
    assert data["min_available_mb"] == sp.MIN_AVAILABLE_KB // 1024
