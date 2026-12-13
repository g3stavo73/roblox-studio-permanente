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

`--host` usa `127.0.0.1` por padrão; `STULUA_FILES_BIND` define o mesmo valor.
Só mude para `0.0.0.0` dentro de um container cuja porta é publicada no loopback
do host.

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
- Escrita atômica: grava em `.part` único, faz `fsync` e renomeia.
- Sem symlinks (`O_NOFOLLOW` no download), sem separadores e sem diretórios.
- Respostas de erro fecham a conexão para um corpo não lido não desalinhar a
  próxima requisição num keep-alive.
- Token opcional (`STULUA_FILES_TOKEN` ou `--token`), comparado em tempo
  constante.
- Escuta só em loopback. Para usar de outra máquina, passe por túnel
  autenticado; nunca publique a porta 6200 direto.

No Docker, a porta 6200 não é publicada por padrão. Numa rede bridge, publique
em loopback e faça o servidor escutar na interface do container:

```yaml
services:
  stulua:
    environment:
      STULUA_FILES_BIND: 0.0.0.0
    ports:
      - "127.0.0.1:6200:6200"
```

Com `--network=host`, deixe `STULUA_FILES_BIND` em `127.0.0.1`.
