# Contributing

**English** · [Português](CONTRIBUTING.pt.md)

Thanks for helping. This project prioritizes **real proof** and **honest limits**
over speed.

## Environment

```bash
python3 -m pip install pytest ruff shellcheck-py
make check
```

`make check` runs `ruff`, `shellcheck` and `pytest`. Xvfb, Vinegar and Studio
are not required for the default suite; it tests the supervisor, settings,
sessions, a real HTTP server (on an ephemeral port) and repository sanity.

## Style

- Python 3.11+, standard library when possible, `from __future__ import
  annotations`.
- Lines up to 100 columns (`ruff`).
- Comments only for invariants, non-obvious decisions or limits — do not narrate
  the code.
- Shell scripts use `set -eu`, `umask 077` when touching secrets and clean
  `bash -n` + `shellcheck`.
- systemd units use `@USER@`, `@HOME@`, `@PROJECT@` and `@PYTHON@`; never a
  machine-specific path.

## Tests

- Prefer real paths: a real socket for the HTTP server, a real subprocess
  (`/bin/true`, `/bin/false`) for the AvanT verdict.
- Dependency injection is acceptable for `flatpak`/`apt` (runner) and for update
  verification; do not mock what can be exercised for real.
- Every new behavior needs a test or a clear justification in the PR.
- Run `make check` before opening a PR.

## Documentation and status

- Did an item change state? Update `docs/whats-missing.md` with `[x]`, proof and
  date.
- Do not claim "proven" for something that was not executed. "Code ready,
  runtime pending" is valid; "it works" without proof is not.
- Changed a decision in section 6? Open an ADR in `docs/adr/`.

## Security

- Never commit passwords, tokens, `vncpass`, Wine prefixes or user projects.
- Do not publish ports outside `127.0.0.1`.
- The file server must not gain slash paths, symlinks or arbitrary extensions.
- Sensitive reports: see [SECURITY.md](SECURITY.md).

## Commits and PRs

- Short imperative messages, with a scope when useful
  (`sessions: refuse a session without RAM`).
- One PR per subject; describe what was executed and what remains pending.
- If the PR changes visible behavior, update README and docs in the same PR.
