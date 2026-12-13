# Contribuindo

[English](CONTRIBUTING.md) · **Português**

Obrigado por ajudar. Este projeto prioriza **provas reais** e **limites
honestos** acima de velocidade.

## Ambiente

```bash
python3 -m pip install pytest ruff shellcheck-py
make check
```

`make check` roda `ruff`, `shellcheck` e `pytest`. Não é preciso Xvfb, Vinegar
nem Studio para a suíte padrão; ela testa supervisor, settings, sessões,
servidor HTTP real (em porta efêmera) e sanidade dos arquivos do repositório.

## Estilo

- Python 3.11+, biblioteca padrão quando possível, `from __future__ import
  annotations`.
- Linhas até 100 colunas (`ruff`).
- Comentários só para invariantes, decisões não óbvias ou limites — não narre
  o código.
- Scripts shell com `set -eu`, `umask 077` quando tocam segredos e `bash -n` +
  `shellcheck` limpos.
- Units systemd usam `@USER@`, `@HOME@`, `@PROJECT@` e `@PYTHON@`; nunca caminho
  fixo de máquina.

## Testes

- Prefira caminhos reais: socket de verdade para o servidor HTTP, subprocesso
  real (`/bin/true`, `/bin/false`) para o veredito do AvanT.
- Injeção de dependência é aceitável para `flatpak`/`apt` (runner) e para a
  verificação de update; não use mock para o que dá para exercitar de verdade.
- Todo comportamento novo precisa de teste ou de uma justificativa clara no PR.
- Rode `make check` antes de abrir PR.

## Documentação e status

- Mudou o estado de um item? Atualize `docs/whats-missing.md` (e a versão
  `.pt.md`) com `[x]`, prova e data.
- Não declare "provado" o que não foi executado. "Código pronto, runtime
  pendente" é uma frase válida; "funciona" sem prova não é.
- Mudou uma decisão da seção 6? Abra um ADR em `docs/adr/`.

## Segurança

- Nunca comite senha, token, `vncpass`, prefixo Wine ou projeto de usuário.
- Não publique portas fora de `127.0.0.1`.
- O servidor de arquivos não pode ganhar caminho com barra, symlink ou
  extensão arbitrária.
- Relatos sensíveis: ver [SECURITY.pt.md](SECURITY.pt.md).

## Commits e PRs

- Mensagens curtas no imperativo, com escopo quando útil
  (`sessions: refuse a session without RAM`).
- Um PR por assunto; descreva o que foi executado e o que ficou pendente.
- Se o PR alterar comportamento visível, atualize README e docs no mesmo PR.
