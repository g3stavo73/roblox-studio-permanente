# Atualizações com rollback

[English](updates.md) · **Português**

O Vinegar e o Studio são atualizados com:

```bash
python3 stulua.py update --verify-seconds 90
```

O comando:

1. guarda o commit atual do Flatpak do Vinegar;
2. roda `flatpak update --user -y`;
3. opcionalmente abre o Studio por `--verify-seconds`;
4. volta ao commit anterior se a validação falhar.

Códigos de saída:

| Código | Significado |
|---|---|
| `0` | Atualizado e verificado |
| `2` | Validação falhou; voltou ao commit anterior |
| `1` | Falha sem rollback seguro |

## Por que manual

Uma atualização silenciosa numa VM apertada pode derrubar o Studio no meio de
uma edição. O Stulua torna a atualização explícita, valida a versão nova e
mantém o commit anterior como fallback.

## Requisitos

- `flatpak` disponível;
- rede para o Flathub;
- RAM suficiente para abrir o Studio na validação.

## Verificação

```bash
python3 stulua.py update --verify-seconds 40
python3 stulua.py status
```

Se a validação falhar, o log mostra o alvo do rollback e o resultado. Uma
atualização real foi exercitada nesta revisão e o Studio relançou; forçar uma
validação que falhe/rollback ainda depende de uma atualização futura.

## Sem D-Bus de sistema

`update` usa o mesmo helper de D-Bus privado do `install` quando
`/run/dbus/system_bus_socket` não existe. Ver
[installation.pt.md](installation.pt.md#sem-d-bus-de-sistema).
