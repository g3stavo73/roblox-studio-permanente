# Sessões por pessoa

Cada pessoa pode ter a própria sessão: tela virtual, portas, HOME/prefixo Wine
e fatia de hardware artificial separados. O objetivo é isolamento de estado e
uma fila honesta — se a RAM real não cabe outra sessão, a criação é recusada.

## Uso

```bash
python3 studio_sessoes.py capacidade
python3 studio_sessoes.py criar ana
python3 studio_sessoes.py iniciar ana
# abra http://127.0.0.1:6100/vnc.html
python3 studio_sessoes.py status
python3 studio_sessoes.py parar ana
python3 studio_sessoes.py remover ana --dados
```

`listar` mostra as definições; `status` mostra quais processos estão vivos;
`capacidade` mostra quantas sessões cabem agora.

## O que cada sessão ganha

| Recurso | Primeira sessão | Segunda sessão |
|---|---|---|
| Display X | `:100` | `:101` |
| VNC | 127.0.0.1:6000 | 127.0.0.1:6001 |
| noVNC | 127.0.0.1:6100 | 127.0.0.1:6101 |
| HOME / prefixo Wine | `.../sessoes/ana` | `.../sessoes/bia` |
| Hardware | 2 threads / 2 GiB (orçamento) | idem |

A sessão principal do sistema continua em `:99` / 5999 / 6080. Os índices são
reaproveitados quando uma sessão é removida.

O Vinegar é instalado uma vez no HOME real do dono. Cada sessão reaproveita
essa instalação Flatpak, mas usa `HOME`, config do Vinegar e prefixo Wine
próprios.

## Capacidade

`RAM_POR_SESSAO_MB` (padrão 1200, ajustável por `STUDIO_SESSION_RAM_MB`) define
o mínimo por sessão. A regra é:

```
MemAvailable >= RAM_POR_SESSAO_MB * (sessoes_ativas + 1)
```

Se a condição falhar, `criar` e `iniciar` retornam erro com a conta explícita.
Não há overcommit: o número de sessões ativas nunca é maior do que a RAM real
permite.

## Estado

`~/.local/share/studio-permanente/sessoes/sessoes.json`:

```json
{
  "schema": "studio.sessions/v1",
  "sessions": {
    "ana": {
      "nome": "ana",
      "index": 0,
      "display": ":100",
      "vnc_port": 6000,
      "web_port": 6100,
      "hardware": {"cpu_units": 2, "ram_gb": 2, "gpu": "simulated"},
      "home": "/home/ana/.local/share/studio-permanente/sessoes/ana",
      "state": "ativa"
    }
  }
}
```

Arquivos antigos (sem `schema`) continuam sendo lidos. `pids.json` dentro do
HOME da sessão registra os processos vivos para `parar`.

## Ciclo de vida

`iniciar` faz, em ordem:

1. confere a RAM e as portas;
2. escreve a config do Vinegar no HOME da sessão;
3. sobe o Xvfb do display da sessão;
4. gera a senha VNC da sessão (0600);
5. sobe `x11vnc` e `websockify` presos a `127.0.0.1`;
6. lança o Studio via Vinegar com aquele HOME e display.

Se qualquer passo falhar, os processos já iniciados são encerrados.

`parar` envia `SIGTERM` para o grupo de cada processo, espera 8 s e usa
`SIGKILL` se necessário. `remover --dados` apaga também o HOME/prefixo Wine.

## Limites honestos

- A capacidade desta VM é **1 sessão ativa por vez** com o Studio real; o
  código permite mais apenas quando a RAM medida permite.
- Cada sessão tem o próprio login Roblox; compartilhar conta viola as regras da
  plataforma.
- O teste de integração com dois Studios reais ainda não foi executado nesta VM
  (ver [o-que-falta.md](o-que-falta.md), item 6.2).
