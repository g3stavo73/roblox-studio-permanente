# Rodando tudo local com Docker

Para usar o Studio Permanente na própria máquina, sem instalar nada no sistema
além do Docker:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Abra no navegador da própria máquina:

    http://127.0.0.1:6080/vnc.html

A senha VNC é gerada na primeira subida e fica dentro do volume:

```bash
docker compose exec studio cat /home/studio/.local/share/studio-permanente/web-password.txt
```

## O que sobe

| Serviço | Porta no host | Observação |
|---|---|---|
| noVNC | 127.0.0.1:6080 | Tela do Studio |
| Arquivos | não publicada | 127.0.0.1:6200 **dentro** do container |

O servidor de arquivos fica acessível de dentro do container. Para usá-lo do
host, publique a porta explicitamente em `127.0.0.1` (nunca em `0.0.0.0`):

```yaml
ports:
  - "127.0.0.1:6200:6200"
```

## Saúde do container

O Dockerfile traz um `HEALTHCHECK` que consulta `/vnc.html` em 6080. O primeiro
start pode ficar `starting` por alguns minutos enquanto o Vinegar baixa Wine e
o Studio.

```bash
docker compose ps
docker compose logs -f studio
```

## Sessões dentro do container

O código de sessões está na imagem (`studio_sessoes.py`), mas cada sessão usa
portas próprias (6100+, 6000+). Para acessá-las do host, publique as portas
correspondentes em `127.0.0.1`. Para uma única pessoa, a sessão principal em
6080 é o caminho recomendado.

## Limites do caminho Docker

- O build da imagem é testado na CI. Abrir o Studio **dentro** do container
  ainda não foi validado nesta VM (o ambiente de desenvolvimento não tinha
  daemon Docker).
- O Vinegar é instalado via Flatpak dentro do container. Em hosts onde
  flatpak/bubblewrap não funciona no container, o supervisor registra a falha
  e reinicia; nesse caso use o caminho systemd numa VM dedicada.
- O primeiro start baixa Wine + Studio e pode demorar; o healthcheck fica
  `starting` até o noVNC responder.

## Segurança

- A porta é publicada **somente em 127.0.0.1**: só a própria máquina acessa.
  Não altere para `0.0.0.0` nem faça port-forwarding — quem alcança a tela
  controla o Studio logado na sua conta.
- Limites do container seguem o hardware artificial AvanT: 2 CPUs e 3 GB de RAM
  no máximo, sem swap além do teto e com `no-new-privileges`.
- Na primeira subida o Vinegar baixa Wine + Roblox Studio (download grande,
  fica no volume `studio-home` para as próximas).
- Para exigir token no servidor de arquivos, defina `STUDIO_FILES_TOKEN` no
  ambiente do container.

## Parar / remover

```bash
docker compose down        # para, mantém os dados
docker compose down -v     # para e apaga os dados (Studio, login, senha)
```
