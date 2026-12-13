# Arquivos de projeto (upload e download)

[English](files.md) · **Português**

`stulua_files.py` é um servidor HTTP local para mover projetos do Studio sem
abrir a pasta no gerenciador de arquivos. Ele escuta **somente** em
`127.0.0.1:6200`.

## Iniciar

```bash
python3 stulua_files.py \
  --dir ~/.local/share/stulua/projects \
  --port 6200 \
  --max-bytes 268435456 \
  --token "$STULUA_FILES_TOKEN"
```

O systemd sobe como `stulua-files`; o Docker sobe pelo entrypoint. O diretório
padrão é `~/.local/share/stulua/projects`.

## Endpoints

| Método | Caminho | Resposta |
|---|---|---|
| `GET` | `/` | Nomes, um por linha |
| `GET` | `/?json=1` | JSON com nome, tamanho e data |
| `GET` | `/<arquivo>` | Download com `Content-Disposition` |
| `PUT` | `/<arquivo>` | Salva o corpo (201) |
| `DELETE` | `/<arquivo>` | Apaga o arquivo (200) |
| `GET` | `/healthz` | `{"status":"ok","files":N}` |

Extensões permitidas: `.rbxl`, `.rbxlx`, `.rbxm`, `.rbxmx`. Nomes não podem ter
barra, `..` ou apontar para symlink.

## Exemplos

```bash
# upload
curl -X PUT --data-binary @jogo.rbxl http://127.0.0.1:6200/jogo.rbxl

# download
curl -O http://127.0.0.1:6200/jogo.rbxl

# listar
curl 'http://127.0.0.1:6200/?json=1'

# apagar
curl -X DELETE http://127.0.0.1:6200/jogo.rbxl
```

Com token configurado, toda requisição precisa do header:

```bash
curl -H "X-Stulua-Token: $STULUA_FILES_TOKEN" \
  -X PUT --data-binary @jogo.rbxl http://127.0.0.1:6200/jogo.rbxl
```

`X-Studio-Token` ainda é aceito para clientes antigos.

## Limites e segurança

- Tamanho máximo padrão: 256 MiB (`STULUA_FILES_MAX_BYTES`).
- Escrita atômica: grava em `.part` e renomeia no final.
- Sem symlinks, sem separadores de caminho e sem sobrescrever diretório.
- Token opcional (`STULUA_FILES_TOKEN` ou `--token`), comparado em tempo
  constante.
- Escuta só em loopback. Para usar de outra máquina, passe por túnel
  autenticado; nunca publique a porta 6200 direto.

No Docker, a porta 6200 não é publicada por padrão. Para alcançar do host,
adicione ao compose:

```yaml
ports:
  - "127.0.0.1:6200:6200"
```
