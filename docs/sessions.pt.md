# Sessões por pessoa

[English](sessions.md) · **Português**

Cada pessoa pode ter a própria sessão: display, portas, HOME/prefixo Wine,
fatia de hardware artificial e fuso/idioma opcionais. O objetivo é isolar
estado e ter uma fila honesta — se a RAM real não cabe outra sessão, `create`
é recusado, a menos que você use `--queue`; `start` espera capacidade em vez de
fazer overcommit.

## Uso

```bash
python3 stulua_sessions.py capacity
python3 stulua_sessions.py create ana --timezone America/Sao_Paulo --language pt-BR
python3 stulua_sessions.py start ana
# abra http://127.0.0.1:6100/vnc.html
python3 stulua_sessions.py create bia --queue
python3 stulua_sessions.py start bia --wait-seconds 300
python3 stulua_sessions.py status
python3 stulua_sessions.py stop ana
python3 stulua_sessions.py remove ana --data
```

`list` mostra definições; `status` mostra processos vivos e settings efetivos;
`capacity` mostra quantas sessões cabem agora.

## O que cada sessão ganha

| Recurso | Primeira sessão | Segunda sessão |
|---|---|---|
| Display X | `:100` | `:101` |
| VNC | 127.0.0.1:6000 | 127.0.0.1:6001 |
| noVNC | 127.0.0.1:6100 | 127.0.0.1:6101 |
| HOME / prefixo Wine | `.../sessions/ana` | `.../sessions/bia` |
| Hardware | 2 threads / 2 GiB (orçamento) | igual |
| Fuso/idioma | global ou por sessão | global ou por sessão |

A sessão principal do sistema fica em `:99` / 5999 / 6080. Índices são
reaproveitados quando uma sessão é removida.

O Vinegar é instalado uma vez no HOME real do dono. Cada sessão reutiliza essa
instalação Flatpak, mas tem HOME, config do Vinegar e prefixo Wine próprios.
`kombucha` e `versions` são symlinks do HOME global para não baixar
Wine/Studio de novo; `prefixes` e `appdata` ficam dentro da sessão.

## Personalização por sessão

`create` aceita `--timezone` e `--language`; quando omitidos, a sessão herda os
settings globais de `~/.config/stulua/settings.json`. No start, a sessão monta
um objeto `Settings` efetivo e passa para `stulua.launch()`, que exporta `TZ`,
`LANG`, `LC_ALL` e `LANGUAGE` para o Studio.

## Capacidade

`RAM_PER_SESSION_MB` (padrão 1200, ajustável com `STULUA_SESSION_RAM_MB`)
define o mínimo por sessão. A regra é:

```
MemAvailable >= RAM_PER_SESSION_MB * (sessões_ativas + 1)
```

Se falhar, `create` retorna erro com o cálculo explícito. `create --queue`
guarda a definição no estado `queued`; `start --wait-seconds N` move para
`waiting`, confere a RAM real de novo e lança quando houver capacidade. Não há
overcommit: o número de sessões ativas nunca passa do que a RAM real permite.

## Estado

`~/.local/share/stulua/sessions/sessions.json`:

```json
{
  "schema": "stulua.sessions/v1",
  "sessions": {
    "ana": {
      "name": "ana",
      "index": 0,
      "display": ":100",
      "vnc_port": 6000,
      "web_port": 6100,
      "hardware": {"cpu_units": 2, "ram_gb": 2, "gpu": "simulated"},
      "home": "/home/ana/.local/share/stulua/sessions/ana",
      "state": "active",
      "timezone": "America/Sao_Paulo",
      "language": "pt-BR"
    }
  }
}
```

Arquivos antigos (sem `schema`, ou com chaves `sessoes`, `nome`,
`definida`/`ativa`) são lidos e convertidos. `pids.json` dentro do HOME da
sessão rastreia processos vivos para o `stop` como registros `{pid, starttime}`.
Um PID reutilizado cujo starttime não bate é ignorado, então `stop` não mata
processo alheio. Um lock `fcntl` serializa o ciclo ler-modificar-salvar entre
comandos concorrentes.

## Ciclo de vida

`start` faz, em ordem:

1. confere RAM e portas;
2. escreve a config do Vinegar no HOME da sessão;
3. sobe Xvfb no display da sessão;
4. gera a senha VNC da sessão (0600);
5. sobe `x11vnc` e `websockify` em `127.0.0.1`;
6. lança o Studio via Vinegar com aquele HOME, display e settings efetivos.

Se qualquer passo falhar, os processos já iniciados são encerrados.

`stop` envia `SIGTERM` para cada grupo de processos, espera 8 s e usa `SIGKILL`
se preciso. `remove --data` também apaga o HOME/prefixo Wine.

## Validado ao vivo

A sessão `ana` foi criada e iniciada com display `:100`, VNC `6000`, web `6100`
e hardware `{cpu_units: 2, ram_gb: 2, gpu: simulated}`. O Studio real abriu, a
sessão foi parada e reiniciada sem processos órfãos, e os symlinks
`kombucha`/`versions` apontaram para o HOME global enquanto
`appdata`/`prefixes` ficaram dentro da sessão.

Um teste com **duas** sessões ao mesmo tempo ou na fila ainda está pendente; a
capacidade desta VM é uma sessão ativa por vez.

## Limites honestos

- A capacidade depende da RAM medida. Esta VM rodou duas sessões reais; uma
  terceira precisaria de mais ~1,2 GiB disponíveis.
- Cada sessão tem o próprio login Roblox; compartilhar conta viola as regras da
  plataforma.
- A segunda janela do Studio pode mostrar o fallback "Launch Failed" da Roblox
  com a interface já aberta; use "Login via Browser" ou tente de novo. É uma
  limitação do caminho de login da Roblox, não uma queda do Stulua.
