"""Repository sanity tests (systemd, shell, Docker)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNITS = sorted((ROOT / "systemd").glob("*.service"))
SHELL_SCRIPTS = [ROOT / "install.sh", ROOT / "stulua_web.sh",
                 ROOT / "docker-entrypoint.sh"]


def test_units_have_no_fixed_path():
    for unit in UNITS:
        text = unit.read_text()
        assert "/home/hatch" not in text
        assert "@PROJECT@" in text
        assert "@USER@" in text
        assert "@HOME@" in text
        if "stulua.py" in text or "stulua_files.py" in text:
            assert "@PYTHON@" in text


def test_install_renders_all_units():
    text = (ROOT / "install.sh").read_text()
    assert "systemd/*.service" in text
    assert "@PROJECT@" in text
    assert "stulua-files.service" in text


def test_shell_scripts_have_valid_syntax():
    for script in SHELL_SCRIPTS:
        result = subprocess.run(["bash", "-n", str(script)],
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_dockerfile_copies_all_modules():
    text = (ROOT / "Dockerfile").read_text()
    for module in ("stulua.py", "stulua_sessions.py", "stulua_files.py",
                   "stulua_settings.py", "stulua_web.sh"):
        assert module in text
    assert "HEALTHCHECK" in text


def test_repository_uses_stulua_names_only():
    for path in (ROOT / "Dockerfile", ROOT / "install.sh", ROOT / "compose.yaml",
                 ROOT / "stulua.py", ROOT / "stulua_sessions.py",
                 ROOT / "stulua_files.py", ROOT / "stulua_web.sh"):
        text = path.read_text()
        for old in ("studio_permanente", "studio_sessoes", "studio_arquivos",
                    "studio_web.sh", "studio-arquivos", "studio-web.service",
                    "roblox-studio.service"):
            assert old not in text, f"{old} still in {path}"


def test_docs_links_resolve():
    docs = [ROOT / "README.md", ROOT / "README.pt.md",
            ROOT / "SECURITY.md", ROOT / "SECURITY.pt.md",
            ROOT / "CONTRIBUTING.md", ROOT / "CONTRIBUTING.pt.md",
            ROOT / "AGENTS.md", ROOT / "AGENTS.pt.md",
            ROOT / "CHANGELOG.md", ROOT / "CHANGELOG.pt.md"]
    docs.extend((ROOT / "docs").rglob("*.md"))
    for doc in docs:
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", doc.read_text()):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            path = target.split("#")[0]
            if path:
                assert (doc.parent / path).resolve().exists(), f"{doc}: {target}"


def test_compose_publishes_localhost_only():
    text = (ROOT / "compose.yaml").read_text()
    assert '"127.0.0.1:6080:6080"' in text
    assert '"0.0.0.0:' not in text
    assert "STULUA_WEB_BIND: 0.0.0.0" in text


def test_gitignore_covers_local_state():
    text = (ROOT / ".gitignore").read_text()
    for pattern in ("*.log", "*.png", ".venv/"):
        assert pattern in text
