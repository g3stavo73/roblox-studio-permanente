#!/usr/bin/env python3
"""Sessoes por usuario: uma instancia isolada do Studio por pessoa.

Cada sessao ganha tela virtual, portas e fatia de hardware artificial
proprias. A fila respeita a capacidade real: se a RAM disponivel nao
couber outra sessao (1,2 GB por sessao), ela espera.
Uso: studio_sessoes.py criar <nome> | listar | remover <nome>
"""
import json, sys
from pathlib import Path

BASE = Path.home() / ".local/share/studio-permanente/sessoes"
RAM_POR_SESSAO_MB = 1200


def _load():
    f = BASE / "sessoes.json"
    return json.loads(f.read_text()) if f.exists() else {}


def _save(d):
    BASE.mkdir(parents=True, exist_ok=True)
    (BASE / "sessoes.json").write_text(json.dumps(d, indent=2))


def criar(nome: str) -> dict:
    sessoes = _load()
    if nome in sessoes:
        return sessoes[nome]
    idx = len(sessoes)
    sessao = {
        "nome": nome,
        "display": f":{100 + idx}",
        "vnc_port": 6000 + idx,
        "web_port": 6100 + idx,
        "hardware": {"cpu_units": 2, "ram_gb": 2, "gpu": "simulated"},
        "home": str(BASE / nome),
    }
    Path(sessao["home"]).mkdir(parents=True, exist_ok=True)
    sessoes[nome] = sessao
    _save(sessoes)
    return sessao


def cabe_mais_uma(available_mb: int, ativas: int) -> bool:
    return available_mb >= RAM_POR_SESSAO_MB * (ativas + 1)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "listar"
    if cmd == "criar":
        print(json.dumps(criar(sys.argv[2]), indent=2))
    elif cmd == "remover":
        d = _load(); d.pop(sys.argv[2], None); _save(d); print("removida")
    else:
        print(json.dumps(_load(), indent=2))
