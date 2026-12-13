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
4. volta ao commit anterior se a validação falhar;
5. lê o commit de novo depois do rollback e falha se ele não for o alvo
   registrado.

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

Se a validação falhar, o log mostra o alvo do rollback e o resultado. Para
exercitar o rollback de propósito, sem esperar uma release quebrada:

```bash
python3 stulua.py update --force-rollback
```

Ele atualiza primeiro, força a validação a falhar, reverte e confere o commit
resultante. Código `2` significa rollback concluído e commit restaurado. Uma
execução real nesta revisão retornou `2` e restaurou `addf1c36…`; o comando
também se recusa a declarar sucesso se o Flatpak informar outro commit depois
do rollback.

## Sem D-Bus de sistema

`update` usa o mesmo helper de D-Bus privado do `install` quando
`/run/dbus/system_bus_socket` não existe. Ver
[installation.pt.md](installation.pt.md#sem-d-bus-de-sistema).
