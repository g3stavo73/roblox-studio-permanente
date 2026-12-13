"""Supervisor tests: config, guards, artificial hardware and update."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import stulua as sp


def test_config_disables_webview_and_uses_vulkan():
    assert 'webview = ""' in sp.VINEGAR_CONFIG
    assert 'renderer = "Vulkan"' in sp.VINEGAR_CONFIG


def test_ram_guard():
    assert sp.MIN_AVAILABLE_KB >= 1024 * 1024


def test_parse_screen_accepts_optional_depth():
    assert sp.parse_screen("1280x720x24") == (1280, 720)
    assert sp.parse_screen("800x600") == (800, 600)


@pytest.mark.parametrize("bad", ["", "1280", "axbxc", "100x100", "0x0x24"])
def test_parse_screen_rejects_invalid_values(bad):
    with pytest.raises(ValueError):
        sp.parse_screen(bad)


def test_display_socket_and_number():
    assert str(sp.display_socket(":99")) == "/tmp/.X11-unix/X99"
    assert str(sp.display_socket(":100.0")) == "/tmp/.X11-unix/X100"
    with pytest.raises(ValueError):
        sp.display_number("99")


def test_env_points_to_host_mesa():
    env = sp.vinegar_env()
    assert env["VK_ICD_FILENAMES"] == "/usr/share/vulkan/icd.d/lvp_icd.json"
    assert env["DISPLAY"] == ":99"
    assert env["LP_NUM_THREADS"] == "2"
    assert env["WINEDEBUG"] == "-all"


def test_env_isolates_session_home(tmp_path):
    env = sp.vinegar_env(home=tmp_path, display=":101")
    assert env["HOME"] == str(tmp_path)
    assert env["XDG_RUNTIME_DIR"].startswith(str(tmp_path))
    assert env["DISPLAY"] == ":101"


def test_env_separates_flatpak_from_session_home(tmp_path):
    flatpak_home = tmp_path / "dono"
    wine_home = tmp_path / "sessao"
    env = sp.vinegar_env(home=wine_home, display=":102",
                         flatpak_home=flatpak_home)
    assert env["HOME"] == str(wine_home)
    assert str(flatpak_home / ".local" / "share" / "flatpak") in env["XDG_DATA_DIRS"]
    assert str(wine_home / ".local" / "share" / "stulua" / "run") == \
        env["XDG_RUNTIME_DIR"]


def test_artificial_hardware_declared():
    hw = sp.artificial_hardware()
    assert hw["cpu_units"] == 2
    assert hw["ram_gb"] == 2
    assert "gpu-studio-software" in hw["pools"]


def test_hardware_rejects_wrong_schema(tmp_path):
    spec = json.loads(sp.HARDWARE_SPEC.read_text())
    spec["schema"] = "outro/v1"
    bad = tmp_path / "hardware.json"
    bad.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        sp.artificial_hardware(bad)


def test_hardware_requires_simulated_gpu(tmp_path):
    spec = json.loads(sp.HARDWARE_SPEC.read_text())
    for pool in spec["pools"]:
        if pool["id"] == "gpu-studio-software":
            pool["source"] = "physical"
    bad = tmp_path / "hardware.json"
    bad.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        sp.artificial_hardware(bad)


def test_missing_avant_does_not_block(monkeypatch):
    monkeypatch.delenv("AVANT_BIN", raising=False)
    monkeypatch.setattr(sp.shutil, "which", lambda _name: None)
    assert sp.avant_verdict() is None


def test_avant_uses_binary_exit_code():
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


def test_verified_update_does_not_rollback(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    calls = []
    assert sp.update(runner=_fake_runner(calls), verifier=lambda: True) == 0
    assert not any("--commit=abc123" in call for call in calls)


def test_failed_update_rolls_back_to_previous_commit(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    calls = []
    assert sp.update(runner=_fake_runner(calls), verifier=lambda: False) == 2
    assert ["flatpak", "update", "--user", "-y",
            "--commit=abc123", sp.VINEGAR_APP_ID] in calls


def test_update_without_previous_commit_does_not_rollback(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")

    def runner(cmd, **_kwargs):
        return SimpleNamespace(returncode=0 if "update" in cmd else 1,
                               stdout="", stderr="")

    assert sp.update(runner=runner, verifier=lambda: False) == 1


def test_update_with_missing_flatpak(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: None)
    assert sp.update(runner=_fake_runner([]), verifier=lambda: True) == 1


def test_flatpak_env_creates_private_bus(tmp_path, monkeypatch):
    monkeypatch.delenv("DBUS_SYSTEM_BUS_ADDRESS", raising=False)

    def fake_run(cmd, **_kwargs):
        Path(cmd[-1].split("unix:path=", 1)[1]).touch()
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(sp, "_run", fake_run)
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/dbus-daemon")
    env = sp.flatpak_env(tmp_path, system_bus=tmp_path / "missing")
    socket = tmp_path / "dbus" / "system_bus_socket"
    assert env["DBUS_SYSTEM_BUS_ADDRESS"] == f"unix:path={socket}"
    assert socket.exists()


def test_flatpak_env_uses_existing_bus(tmp_path, monkeypatch):
    monkeypatch.delenv("DBUS_SYSTEM_BUS_ADDRESS", raising=False)
    bus = tmp_path / "system_bus_socket"
    bus.touch()
    env = sp.flatpak_env(tmp_path, system_bus=bus)
    assert "DBUS_SYSTEM_BUS_ADDRESS" not in env


def test_xvfb_pids(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/pgrep")
    monkeypatch.setattr(sp.subprocess, "run",
                        lambda *_a, **_k: SimpleNamespace(stdout="12\n34\n"))
    assert sp.xvfb_pids(":99") == [12, 34]


def test_status_json(capsys, monkeypatch):
    monkeypatch.setattr(sp, "studio_pids", lambda: [])
    monkeypatch.setattr(sp, "available_kb", lambda: 2048 * 1024)
    assert sp.status(as_json=True) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["studio_running"] is False
    assert data["available_mb"] == 2048
    assert data["min_available_mb"] == sp.MIN_AVAILABLE_KB // 1024


def test_rollback_is_verified_against_requested_commit(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    commits = iter(["abc123", "def456"])
    calls = []

    def runner(cmd, **_kwargs):
        calls.append(list(cmd))
        if "info" in cmd:
            return SimpleNamespace(returncode=0, stdout=next(commits) + "\n",
                                   stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    assert sp.update(runner=runner, verifier=lambda: False) == 1
    assert any("--commit=abc123" in call for call in calls)


def test_forced_verification_failure_rolls_back(monkeypatch):
    monkeypatch.setattr(sp.shutil, "which", lambda _name: "/usr/bin/flatpak")
    calls = []
    assert sp.update(runner=_fake_runner(calls), verifier=lambda: True,
                     force_verification_failure=True) == 2
    assert ["flatpak", "update", "--user", "-y",
            "--commit=abc123", sp.VINEGAR_APP_ID] in calls
