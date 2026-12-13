"""File server tests: real HTTP on an ephemeral port."""

import http.client
import json
import threading

import pytest

import stulua_files as sa


@pytest.fixture
def server(tmp_path):
    srv = sa.create_server(tmp_path / "projects", port=0, max_bytes=64)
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


def test_put_and_get_roundtrip(server, tmp_path):
    content = b"<roblox>project</roblox>"
    status, response_body = request(server, "PUT", "/game.rbxl", content)
    assert status == 201
    assert json.loads(response_body)["size"] == len(content)

    status, response_body = request(server, "GET", "/game.rbxl")
    assert status == 200
    assert response_body == content

    status, response_body = request(server, "GET", "/")
    assert status == 200
    assert b"game.rbxl" in response_body

    status, response_body = request(server, "GET", "/?json=1")
    assert json.loads(response_body)["files"][0]["name"] == "game.rbxl"


def test_rejects_disallowed_extension(server):
    status, _ = request(server, "PUT", "/script.lua", b"x")
    assert status == 400


@pytest.mark.parametrize("caminho", ["/..%2fevil.rbxl", "/%2e%2e/evil.rbxl",
                                     "/sub/evil.rbxl", "/a%5cevil.rbxl"])
def test_rejects_path_traversal(server, caminho):
    status, _ = request(server, "PUT", caminho, b"x")
    assert status == 400


def test_rejects_file_too_large(server):
    status, _ = request(server, "PUT", "/large.rbxl", b"x" * 65)
    assert status == 413


def test_rejects_symlink(server, tmp_path):
    real = tmp_path / "projects" / "real.rbxl"
    real.write_bytes(b"real")
    (tmp_path / "projects" / "link.rbxl").symlink_to(real)
    status, _ = request(server, "GET", "/link.rbxl")
    assert status == 400


def test_percent_name_is_not_decoded_twice(server):
    status, _ = request(server, "PUT", "/100%2520.rbxl", b"x")
    assert status == 201
    status, body = request(server, "GET", "/?json=1")
    names = [item["name"] for item in json.loads(body)["files"]]
    assert "100%20.rbxl" in names


def test_rejects_quotes_and_control_in_name(server):
    assert request(server, "PUT", "/a%22b.rbxl", b"x")[0] == 400
    assert request(server, "PUT", "/a%0ab.rbxl", b"x")[0] == 400


def test_list_ignores_directory_with_extension(server, tmp_path):
    (tmp_path / "projects" / "dir.rbxl").mkdir()
    status, body = request(server, "GET", "/?json=1")
    assert status == 200
    assert json.loads(body)["files"] == []


def test_head_sends_no_body(server):
    request(server, "PUT", "/game.rbxl", b"abc")
    status, body = request(server, "HEAD", "/game.rbxl")
    assert status == 200
    assert body == b""


def test_delete(server):
    request(server, "PUT", "/game.rbxl", b"x")
    status, body = request(server, "DELETE", "/game.rbxl")
    assert status == 200
    assert json.loads(body)["deleted"] == "game.rbxl"
    assert request(server, "GET", "/game.rbxl")[0] == 404


def test_method_not_allowed(server):
    assert request(server, "POST", "/game.rbxl", b"x")[0] == 405


def test_token_required_when_configured(tmp_path):
    srv = sa.create_server(tmp_path / "projects", port=0, token="s3cr3t")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(srv, "GET", "/")[0] == 401
        assert request(srv, "GET", "/",
                       headers={"X-Stulua-Token": "s3cr3t"})[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()


def test_store_save_requires_content_length(tmp_path):
    store = sa.Store(tmp_path, max_bytes=10)
    with pytest.raises(ValueError):
        store.save("a.rbxl", object(), -1)


def test_atomic_write_leaves_no_partial(server, tmp_path):
    request(server, "PUT", "/game.rbxl", b"abc")
    remaining = [p.name for p in (tmp_path / "projects").iterdir()]
    assert remaining == ["game.rbxl"]


def test_directory_with_extension_is_not_downloaded(server, tmp_path):
    (tmp_path / "projects" / "dir.rbxl").mkdir()
    assert request(server, "GET", "/dir.rbxl")[0] == 404
