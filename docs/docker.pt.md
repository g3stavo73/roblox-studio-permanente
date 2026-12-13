# Rodando tudo localmente com Docker

[English](docker.md) · **Português**

Para usar o Stulua na própria máquina sem instalar nada além do Docker:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Abra no navegador local:

    http://127.0.0.1:6080/vnc.html

A senha VNC é gerada na primeira subida, dentro do volume:

```bash
docker compose exec stulua cat /home/stulua/.local/share/stulua/web-password.txt
```

## Personalização

Defina fuso e idioma no ambiente ou no `compose.yaml`:

```yaml
environment:
  STULUA_TIMEZONE: America/Sao_Paulo
  STULUA_LANGUAGE: pt-BR
```

O entrypoint salva os valores no volume antes de lançar. Também é possível
alterar em tempo de execução:

```bash
docker compose exec stulua python3 /app/stulua.py config \
  --timezone America/Sao_Paulo --language pt-BR
docker compose exec stulua python3 /app/stulua.py status
```

## O que sobe

| Serviço | Porta no host | Observação |
|---|---|---|
| noVNC | 127.0.0.1:6080 | Tela do Studio |
| Arquivos | não publicada | 127.0.0.1:6200 **dentro** do container |

O servidor de arquivos é alcançável dentro do container. Para usar do host numa
rede bridge, publique a porta em `127.0.0.1` (nunca `0.0.0.0`) e faça o servidor
escutar na interface do container:

```yaml
services:
  stulua:
    environment:
      STULUA_FILES_BIND: 0.0.0.0
    ports:
      - "127.0.0.1:6200:6200"
```

Com `--network=host`, mantenha `STULUA_FILES_BIND` em `127.0.0.1`.

## Saúde do container

O Dockerfile tem `HEALTHCHECK` que consulta `/vnc.html` na 6080. A primeira
subida pode ficar `starting` por vários minutos enquanto o Vinegar baixa Wine e
Studio.

```bash
docker compose ps
docker compose logs -f stulua
```

## Sessões dentro do container

O código de sessões está na imagem (`stulua_sessions.py`), mas cada sessão usa
portas próprias (6100+, 6000+). Para alcançar do host, publique as portas
correspondentes em `127.0.0.1`. Para uma pessoa, a sessão principal na 6080 é o
caminho recomendado.

## Validado nesta revisão

- `docker build --network=host -t stulua:local .` concluído (imagem de 303 MB comprimida / 1,23 GB descomprimida).
- Container real com volume persistente instalou Vinegar via Flatpak, baixou
  Wine 11.22 e abriu **Roblox Studio 0.750.0.7502041 na tela de login**.
- noVNC respondeu HTTP 200 em `127.0.0.1:6080`; handshake RFB retornou
  `RFB 003.008`.
- Upload e download de `.rbxl` funcionaram em `127.0.0.1:6200`.
- `docker restart` voltou `healthy`, com Xvfb e Studio novamente e sem baixar
  tudo de novo.
- O runtime do compose foi exercitado numa rede bridge criada pelo usuário
  depois de `docker build --network=host`: o container ficou `healthy` e
  `127.0.0.1:6080/vnc.html` retornou HTTP 200. A correção principal é
  `STULUA_WEB_BIND=0.0.0.0` **dentro** do container; a publicação no host
  continua em `127.0.0.1:6080`. Neste daemon (`--bridge=none`), o
  `compose --build` também precisa da imagem pré-construída com rede host; num
  daemon normal isso não é necessário.

## Limites do Docker

- O compose em bridge foi validado com a rede criada pelo usuário; o daemon
  ainda sobe com `--bridge=none`, então a rede `bridge` padrão não é usada.
- O Vinegar é instalado via Flatpak dentro do container. Em hosts onde
  flatpak/bubblewrap não funciona em container, o supervisor registra a falha e
  tenta de novo; use o caminho systemd numa VM dedicada.
- A primeira subida baixa Wine + Studio e pode demorar; o healthcheck fica
  `starting` até o noVNC responder.
- Copiar/colar usa o polling padrão do x11vnc; o framebuffer é fixo em 1280×720
  e o navegador só escala a imagem.

## Problemas conhecidos no container

### Flatpak: `Could not connect: No such file or directory`

O Flatpak consulta controle parental pelo D-Bus de sistema. Em containers sem
`/run/dbus/system_bus_socket`, o supervisor sobe um barramento privado em
`~/.local/share/stulua/dbus/` e exporta `DBUS_SYSTEM_BUS_ADDRESS` só para os
comandos Flatpak. Se a mensagem persistir, confirme o pacote `dbus`.

### Xvfb: `_XSERVTransmkdir: euid != 0` ou `server already running`

A imagem cria `/tmp/.X11-unix` com modo `1777`; o supervisor também remove
socket/lock órfãos quando não há Xvfb vivo. Com `--network=host`, dois Xvfb no
mesmo display colidem no socket abstrato: use
`-e STULUA_DISPLAY=:101` no container ou pare o Xvfb do host. O caminho normal
com portas publicadas não tem esse conflito.

### Porta 6080 ou 6200 ocupada

Com `--network=host`, o container disputa as portas do host. Pare o processo
local ou rode com portas publicadas em rede bridge.

## Segurança

- A porta é publicada **somente em 127.0.0.1**: só a máquina local alcança. Não
  mude para `0.0.0.0` nem faça forward — quem alcança a tela controla o Studio
  logado.
- Os limites do container seguem o hardware artificial do AvanT: no máximo 2
  CPUs e 3 GB de RAM, sem swap além do teto e com `no-new-privileges`.
- A primeira subida baixa Wine + Roblox Studio (download grande, guardado no
  volume `stulua-home` para as próximas).
- Para exigir token no servidor de arquivos, defina `STULUA_FILES_TOKEN` no
  ambiente do container.

## Parar / remover

```bash
docker compose down        # para, mantém os dados
docker compose down -v     # para e apaga os dados (Studio, login, senha)
```
