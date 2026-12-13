"""Testes das sessoes: estado, capacidade, portas e isolamento."""

import json
import os
import socket

import pytest

import studio_sessoes as ss

HW = {"cpu_units": 2, "ram_gb": 2}


@pytest.fixture
def env(tmp_path):
    return {"path": tmp_path / "sessoes.json", "base": tmp_path / "sessoes"}


def criar(nome, env, available_mb=8000, ativas=0):
    return ss.criar(nome, path=env["path"], base=env["base"],
                    available_mb=available_mb, ativas_agora=ativas,
                    hardware=HW)


def test_cabe_mais_uma_respeita_ram():
    assert ss.cabe_mais_uma(2400, 1)
    assert not ss.cabe_mais_uma(1000, 1)
    assert ss.cabe_mais_uma(ss.RAM_POR_SESSAO_MB, 0)


@pytest.mark.parametrize("nome", ["", "Ana", "a b", "../x", "a/b", "-x", "a" * 33])
def test_nome_invalido_e_recusado(nome, env):
    with pytest.raises(ss.SessionError):
        criar(nome, env)


def test_criar_recusa_quando_nao_cabe(env):
    with pytest.raises(ss.CapacityError):
        criar("ana", env, available_mb=1000)


def test_criar_atribui_display_e_portas_unicas(env):
    ana = criar("ana", env)
    bia = criar("bia", env)
    assert ana["display"] == ":100"
    assert bia["display"] == ":101"
    assert ana["vnc_port"] != bia["vnc_port"]
    assert ana["web_port"] != bia["web_port"]
    assert ana["hardware"]["gpu"] == "simulated"


def test_criar_e_idempotente(env):
    assert criar("ana", env) == criar("ana", env)


def test_remover_libera_indice_para_reuso(env):
    criar("ana", env)
    criar("bia", env)
    assert ss.remover("bia", path=env["path"], base=env["base"])
    caio = criar("caio", env)
    assert caio["index"] == 1
    assert caio["display"] == ":101"


def test_remover_inexistente_retorna_false(env):
    assert not ss.remover("ninguem", path=env["path"], base=env["base"])


def test_estado_usa_schema_e_formato_antigo_e_lido(tmp_path):
    antigo = {"ana": {"display": ":100", "vnc_port": 6000, "web_port": 6100}}
    path = tmp_path / "sessoes.json"
    path.write_text(json.dumps(antigo))
    assert ss.load(path) == antigo

    ss.save(ss.load(path), path)
    data = json.loads(path.read_text())
    assert data["schema"] == ss.SCHEMA
    assert data["sessions"] == antigo


def test_next_index_ignora_buracos_e_reaproveita(env):
    sessions = {
        "a": {"display": ":100", "index": 0},
        "c": {"display": ":102", "index": 2},
    }
    assert ss.next_index(sessions) == 1


def test_port_free_detecta_porta_ocupada():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        port = sock.getsockname()[1]
        assert not ss.port_free(port)
    assert ss.port_free(port)


def test_running_pids_e_ativas(env, tmp_path):
    sessao = criar("ana", env)
    pids = ss.pids_path("ana", env["base"])
    pids.parent.mkdir(parents=True, exist_ok=True)
    pids.write_text(json.dumps({"studio": os.getpid(), "morto": 999999}))
    vivos = ss.running_pids("ana", env["base"])
    assert vivos == {"studio": os.getpid()}
    assert ss.is_running("ana", env["base"])
    assert ss.ativas({"ana": sessao}, env["base"]) == 1
    pids.unlink()
    assert not ss.is_running("ana", env["base"])


def test_capacidade_relata_estado():
    data = ss.capacidade(available_mb=1200, sessions={})
    assert data["can_start_one_more"] is True
    assert data["ram_per_session_mb"] == ss.RAM_POR_SESSAO_MB
