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
4. rolls back to the previous commit if verification fails.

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

If verification fails, the log shows the rollback target and the result. A real
update was exercised in this revision and Studio relaunched successfully; a
forced failing verification/rollback still needs a future update to test.

## Without a system D-Bus

`update` uses the same private D-Bus helper as `install` when
`/run/dbus/system_bus_socket` is missing. See
[installation.md](installation.md#without-a-system-d-bus).
