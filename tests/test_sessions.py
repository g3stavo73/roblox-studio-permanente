"""Session tests: state, capacity, ports and isolation."""

import json
import os
import socket

import pytest

import stulua_sessions as ss

HW = {"cpu_units": 2, "ram_gb": 2}


@pytest.fixture
def env(tmp_path):
    return {"path": tmp_path / "sessions.json", "base": tmp_path / "sessions"}


def create(name, env, available_mb=8000, active=0, **kwargs):
    return ss.create(name, path=env["path"], base=env["base"],
                     available_mb=available_mb, active_now=active,
                     hardware=HW, **kwargs)


def test_can_fit_one_respects_ram():
    assert ss.can_fit_one(2400, 1)
    assert not ss.can_fit_one(1000, 1)
    assert ss.can_fit_one(ss.RAM_PER_SESSION_MB, 0)


@pytest.mark.parametrize("name", ["", "Ana", "a b", "../x", "a/b", "-x", "a" * 33])
def test_invalid_name_is_rejected(name, env):
    with pytest.raises(ss.SessionError):
        create(name, env)


def test_create_refuses_when_it_does_not_fit(env):
    with pytest.raises(ss.CapacityError):
        create("ana", env, available_mb=1000)


def test_create_assigns_unique_display_and_ports(env):
    ana = create("ana", env)
    bia = create("bia", env)
    assert ana["display"] == ":100"
    assert bia["display"] == ":101"
    assert ana["vnc_port"] != bia["vnc_port"]
    assert ana["web_port"] != bia["web_port"]
    assert ana["hardware"]["gpu"] == "simulated"


def test_create_is_idempotent(env):
    assert create("ana", env) == create("ana", env)


def test_remove_frees_index_for_reuse(env):
    create("ana", env)
    create("bia", env)
    assert ss.remove("bia", path=env["path"], base=env["base"])
    caio = create("caio", env)
    assert caio["index"] == 1
    assert caio["display"] == ":101"


def test_remove_unknown_returns_false(env):
    assert not ss.remove("nobody", path=env["path"], base=env["base"])


def test_state_uses_schema_and_reads_old_format(tmp_path):
    legacy = {"ana": {"display": ":100", "vnc_port": 6000, "web_port": 6100}}
    path = tmp_path / "sessions.json"
    path.write_text(json.dumps(legacy))
    loaded = ss.load(path)
    assert loaded["ana"]["name"] == "ana"

    ss.save(loaded, path)
    data = json.loads(path.read_text())
    assert data["schema"] == ss.SCHEMA
    assert data["sessions"] == loaded


def test_next_index_ignores_gaps_and_reuses(env):
    sessions = {
        "a": {"display": ":100", "index": 0},
        "c": {"display": ":102", "index": 2},
    }
    assert ss.next_index(sessions) == 1


def test_port_free_detects_busy_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        port = sock.getsockname()[1]
        assert not ss.port_free(port)
    assert ss.port_free(port)


def test_running_pids_and_active_count(env, tmp_path):
    session = create("ana", env)
    pids = ss.pids_path("ana", env["base"])
    pids.parent.mkdir(parents=True, exist_ok=True)
    pids.write_text(json.dumps({"studio": os.getpid(), "dead": 999999}))
    live = ss.running_pids("ana", env["base"])
    assert live == {"studio": os.getpid()}
    assert ss.is_running("ana", env["base"])
    assert ss.active_count({"ana": session}, env["base"]) == 1
    pids.unlink()
    assert not ss.is_running("ana", env["base"])


def test_capacity_reports_state():
    data = ss.capacity(available_mb=1200, sessions={})
    assert data["can_start_one_more"] is True
    assert data["ram_per_session_mb"] == ss.RAM_PER_SESSION_MB


def test_shares_kombucha_and_versions(tmp_path):
    global_home = tmp_path / "global"
    src = global_home / ".local" / "share" / "vinegar"
    (src / "kombucha").mkdir(parents=True)
    (src / "versions").mkdir()
    home = tmp_path / "session"
    home.mkdir()

    ss._link_shared_vinegar(home, global_home)

    dst = home / ".local" / "share" / "vinegar"
    assert (dst / "kombucha").is_symlink()
    assert (dst / "versions").is_symlink()
    assert (dst / "kombucha").resolve() == (src / "kombucha").resolve()


def test_sharing_does_not_overwrite_local_directory(tmp_path):
    global_home = tmp_path / "global"
    src = global_home / ".local" / "share" / "vinegar"
    (src / "kombucha").mkdir(parents=True)
    home = tmp_path / "session"
    local = home / ".local" / "share" / "vinegar" / "kombucha"
    local.mkdir(parents=True)

    ss._link_shared_vinegar(home, global_home)

    assert not local.is_symlink()


def test_session_inherits_global_settings_and_allows_overrides(tmp_path, monkeypatch):
    import stulua_settings as settings

    config = tmp_path / "config"
    monkeypatch.setenv("STULUA_CONFIG_DIR", str(config))
    settings.save(settings.Settings(timezone="UTC", language="en"))
    state = {"path": tmp_path / "sessions.json",
             "base": tmp_path / "sessions"}

    inherited = create("ana", state)
    assert ss.session_settings(inherited).timezone == "UTC"
    assert ss.session_settings(inherited).language == "en"

    overridden = create("bia", state, timezone="America/Sao_Paulo",
                        language="pt-BR")
    effective = ss.session_settings(overridden)
    assert effective.timezone == "America/Sao_Paulo"
    assert effective.language == "pt-BR"


def test_create_queue_allows_definition_without_ram(env):
    session = create("ana", env, available_mb=1000, queue=True)
    assert session["state"] == "queued"


def test_wait_for_capacity_times_out_without_overcommit():
    now = [0.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    assert not ss.wait_for_capacity(lambda: 1000, 1, timeout_s=12,
                                    poll_s=5, sleep=sleep,
                                    clock=lambda: now[0])
    assert now[0] >= 12
    assert sleeps


def test_wait_for_capacity_returns_when_ram_frees():
    readings = iter([1000, 1000, 2400])
    assert ss.wait_for_capacity(lambda: next(readings), 1, timeout_s=10,
                                poll_s=1, sleep=lambda _s: None,
                                clock=lambda: 0)


def test_running_pids_rejects_reused_pid(env):
    create("ana", env)
    pids = ss.pids_path("ana", env["base"])
    pids.parent.mkdir(parents=True, exist_ok=True)
    pids.write_text(json.dumps({"studio": {"pid": os.getpid(),
                                           "start": "not-ours"}}))
    assert ss.running_pids("ana", env["base"]) == {}


def test_running_pids_accepts_matching_identity(env):
    create("ana", env)
    pids = ss.pids_path("ana", env["base"])
    pids.parent.mkdir(parents=True, exist_ok=True)
    pids.write_text(json.dumps({"studio": {"pid": os.getpid(),
                                           "start": ss._proc_start(os.getpid())}}))
    assert ss.running_pids("ana", env["base"]) == {"studio": os.getpid()}
