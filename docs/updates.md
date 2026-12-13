# Updates with rollback

**English** · [Português](updates.pt.md)

Vinegar and Studio are updated with:

```bash
python3 stulua.py update --verify-seconds 90
```

The command:

1. records the current Vinegar Flatpak commit;
2. runs `flatpak update --user -y`;
3. optionally opens Studio for `--verify-seconds`;
4. rolls back to the previous commit if verification fails;
5. reads the commit again after the rollback and reports failure if it does not
   match the recorded target.

Exit codes:

| Code | Meaning |
|---|---|
| `0` | Updated and verified |
| `2` | Verification failed; rolled back to the previous commit |
| `1` | Failure without a safe rollback |

## Why manual

A silent update on a tight VM can take Studio down in the middle of an edit.
Stulua makes the update explicit, verifies the new version and keeps the
previous commit as a fallback.

## Requirements

- `flatpak` available;
- network access to Flathub;
- enough RAM to open Studio for verification.

## Verification

```bash
python3 stulua.py update --verify-seconds 40
python3 stulua.py status
```

If verification fails, the log shows the rollback target and the result. To
exercise the rollback path deliberately, without waiting for a broken release:

```bash
python3 stulua.py update --force-rollback
```

This updates first, forces verification to fail, rolls back and checks the
resulting commit. Exit code `2` means the rollback completed and the commit was
restored. A real run in this revision returned `2` and restored
`addf1c36…`; the command also refuses to claim success if Flatpak reports a
different commit after the rollback.

## Without a system D-Bus

`update` uses the same private D-Bus helper as `install` when
`/run/dbus/system_bus_socket` is missing. See
[installation.md](installation.md#without-a-system-d-bus).
