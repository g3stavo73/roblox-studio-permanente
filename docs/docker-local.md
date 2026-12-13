# Rodando tudo local com Docker

Para quem quer usar o Studio Permanente na própria máquina, sem
instalar nada no sistema além do Docker:

```bash
git clone https://github.com/g3stavo73/roblox-studio-permanente
cd roblox-studio-permanente
docker compose up -d --build
```

Depois abra no navegador da própria máquina:

    http://127.0.0.1:6080/vnc.html

A senha VNC é gerada na primeira subida e fica dentro do volume,
em `~/.local/share/studio-permanente/web-password.txt`:

```bash
docker compose exec studio cat /home/studio/.local/share/studio-permanente/web-password.txt
```

## Segurança
- A porta é publicada **somente em 127.0.0.1**: só a própria máquina
  acessa. Não altere para `0.0.0.0` nem faça port-forwarding — quem
  alcança a tela controla o Studio logado na sua conta.
- Limites do container seguem o hardware artificial AvanT:
  2 CPUs e 3 GB de RAM no máximo.
- Na primeira subida o Vinegar baixa Wine + Roblox Studio (download
  grande, fica no volume `studio-home` para as próximas).

## Parar / remover
```bash
docker compose down        # para, mantem os dados
docker compose down -v     # para e apaga os dados (Studio, login, senha)
```
