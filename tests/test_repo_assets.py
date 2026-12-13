"""Testes de sanidade dos arquivos de repositorio (systemd, shell, Docker)."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNITS = sorted((ROOT / "systemd").glob("*.service"))
SHELL_SCRIPTS = [ROOT / "install.sh", ROOT / "studio_web.sh",
                 ROOT / "docker-entrypoint.sh"]


def test_units_nao_tem_caminho_fixo():
    for unit in UNITS:
        text = unit.read_text()
        assert "/home/hatch" not in text
        assert "@PROJECT@" in text
        assert "@USER@" in text
        assert "@HOME@" in text
        if "studio_permanente.py" in text or "studio_arquivos.py" in text:
            assert "@PYTHON@" in text


def test_install_renderiza_todas_as_units():
    text = (ROOT / "install.sh").read_text()
    assert "systemd/*.service" in text
    assert "@PROJECT@" in text
    assert "studio-arquivos.service" in text


def test_scripts_shell_tem_sintaxe_valida():
    for script in SHELL_SCRIPTS:
        result = subprocess.run(["bash", "-n", str(script)],
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_dockerfile_copia_todos_os_modulos():
    text = (ROOT / "Dockerfile").read_text()
    for module in ("studio_permanente.py", "studio_sessoes.py",
                   "studio_arquivos.py", "studio_web.sh"):
        assert module in text
    assert "HEALTHCHECK" in text


def test_compose_publica_somente_localhost():
    text = (ROOT / "compose.yaml").read_text()
    assert '"127.0.0.1:6080:6080"' in text
    assert "0.0.0.0" not in text


def test_gitignore_cobre_estado_local():
    text = (ROOT / ".gitignore").read_text()
    for pattern in ("*.log", "*.png", ".venv/"):
        assert pattern in text
