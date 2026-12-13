# Atualizações com rollback

Atualizar o Vinegar pode quebrar renderer, login ou o próprio Studio. O comando
`update` registra a versão atual, atualiza, valida e volta atrás se a validação
falhar.

## Uso

```bash
python3 studio_permanente.py update
python3 studio_permanente.py update --verify-seconds 90
```

Sem `--verify-seconds`, a verificação é estrutural: binário do Vinegar e config
presentes. Com `--verify-seconds N`, o supervisor sobe a tela virtual, lança o
Studio e exige que ele permaneça vivo por N segundos.

## Códigos de saída

| Código | Significado |
|---|---|
| `0` | Atualizou e passou na verificação |
| `2` | Atualizou, falhou na verificação e foi revertido para o commit anterior |
| `1` | Falhou sem rollback possível (flatpak ausente, update falhou, sem commit anterior, rollback falhou) |

## Como o rollback funciona

1. `flatpak info --user --show-commit org.vinegarhq.Vinegar` guarda o commit.
2. `flatpak update --user -y` atualiza.
3. A verificação roda.
4. Se falhar: `flatpak update --user -y --commit=<anterior> org.vinegarhq.Vinegar`.
5. Se o rollback falhar, o comando retorna `1` e pede intervenção manual.

## Verificação recomendada

| Situação | Recomendação |
|---|---|
| Atualização de segurança pequena | `--verify-seconds 30` |
| Atualização do Vinegar/runtime | `--verify-seconds 90` |
| Sem RAM para abrir o Studio | verificação estrutural e teste manual depois |

`--verify-seconds` abre o Studio de verdade; ele precisa de RAM e de uma tela
virtual livres. Em VM apertada, prefira a verificação estrutural e valide
manualmente quando a RAM liberar.

## Recuperação manual

Se o rollback automático não resolver:

```bash
flatpak remote-info --user --log flathub org.vinegarhq.Vinegar   # histórico
flatpak update --user --commit=<commit> org.vinegarhq.Vinegar
python3 studio_permanente.py install
python3 studio_permanente.py status
journalctl -u roblox-studio -n 100 --no-pager
```

## O que não é coberto

- Rollback do Roblox Studio em si (o Vinegar gerencia o prefixo Wine; um
  projeto corrompido precisa ser restaurado do backup).
- Atualizações automáticas agendadas. O comando é manual de propósito: update
  silencioso em máquina com pouca RAM pode derrubar o Studio.
- Assinatura/verificação criptográfica dos pacotes Flatpak além do que o
  próprio flatpak faz.
