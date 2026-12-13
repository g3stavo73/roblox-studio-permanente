"""Testes do servidor de arquivos: HTTP real em porta efemera."""

import http.client
import json
import threading

import pytest

import studio_arquivos as sa


@pytest.fixture
def server(tmp_path):
    srv = sa.create_server(tmp_path / "projetos", port=0, max_bytes=64)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def request(server, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1],
                                      timeout=5)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, data


def test_healthz(server):
    status, body = request(server, "GET", "/healthz")
    assert status == 200
    assert json.loads(body) == {"status": "ok", "files": 0}


def test_put_e_get_roundtrip(server, tmp_path):
    conteudo = b"<roblox>projeto</roblox>"
    status, body = request(server, "PUT", "/jogo.rbxl", conteudo)
    assert status == 201
    assert json.loads(body)["size"] == len(conteudo)

    status, body = request(server, "GET", "/jogo.rbxl")
    assert status == 200
    assert body == conteudo

    status, body = request(server, "GET", "/")
    assert status == 200
    assert b"jogo.rbxl" in body

    status, body = request(server, "GET", "/?json=1")
    assert json.loads(body)["files"][0]["name"] == "jogo.rbxl"


def test_rejeita_extensao_nao_permitida(server):
    status, _ = request(server, "PUT", "/script.lua", b"x")
    assert status == 400


@pytest.mark.parametrize("caminho", ["/..%2fevil.rbxl", "/%2e%2e/evil.rbxl",
                                     "/sub/evil.rbxl", "/a%5cevil.rbxl"])
def test_rejeita_travessia_de_caminho(server, caminho):
    status, _ = request(server, "PUT", caminho, b"x")
    assert status == 400


def test_rejeita_arquivo_grande_demais(server):
    status, _ = request(server, "PUT", "/grande.rbxl", b"x" * 65)
    assert status == 413


def test_rejeita_symlink(server, tmp_path):
    real = tmp_path / "projetos" / "real.rbxl"
    real.write_bytes(b"real")
    (tmp_path / "projetos" / "link.rbxl").symlink_to(real)
    status, _ = request(server, "GET", "/link.rbxl")
    assert status == 400


def test_nome_com_porcento_nao_e_decodificado_duas_vezes(server):
    status, _ = request(server, "PUT", "/100%2520.rbxl", b"x")
    assert status == 201
    status, body = request(server, "GET", "/?json=1")
    names = [item["name"] for item in json.loads(body)["files"]]
    assert "100%20.rbxl" in names


def test_rejeita_aspas_e_controle_no_nome(server):
    assert request(server, "PUT", "/a%22b.rbxl", b"x")[0] == 400
    assert request(server, "PUT", "/a%0ab.rbxl", b"x")[0] == 400


def test_lista_ignora_diretorio_com_extensao(server, tmp_path):
    (tmp_path / "projetos" / "dir.rbxl").mkdir()
    status, body = request(server, "GET", "/?json=1")
    assert status == 200
    assert json.loads(body)["files"] == []


def test_head_nao_envia_corpo(server):
    request(server, "PUT", "/jogo.rbxl", b"abc")
    status, body = request(server, "HEAD", "/jogo.rbxl")
    assert status == 200
    assert body == b""


def test_delete(server):
    request(server, "PUT", "/jogo.rbxl", b"x")
    status, body = request(server, "DELETE", "/jogo.rbxl")
    assert status == 200
    assert json.loads(body)["deleted"] == "jogo.rbxl"
    assert request(server, "GET", "/jogo.rbxl")[0] == 404


def test_metodo_nao_permitido(server):
    assert request(server, "POST", "/jogo.rbxl", b"x")[0] == 405


def test_token_obrigatorio_quando_configurado(tmp_path):
    srv = sa.create_server(tmp_path / "projetos", port=0, token="s3cr3t")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(srv, "GET", "/")[0] == 401
        assert request(srv, "GET", "/",
                       headers={"X-Studio-Token": "s3cr3t"})[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()


def test_store_save_exige_content_length(tmp_path):
    store = sa.Store(tmp_path, max_bytes=10)
    with pytest.raises(ValueError):
        store.save("a.rbxl", object(), -1)


def test_escrita_atomica_nao_deixa_partial(server, tmp_path):
    request(server, "PUT", "/jogo.rbxl", b"abc")
    restantes = [p.name for p in (tmp_path / "projetos").iterdir()]
    assert restantes == ["jogo.rbxl"]
