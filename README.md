# Roblox Studio Permanente 🍇

Deixa o **Roblox Studio rodando de forma permanente** numa VM Linux sem GPU
(Ubuntu 24.04 em container), usando o [Vinegar](https://vinegarhq.org/)
(Wine) — e faz ele **voltar sozinho** quando a VM reinicia, quando cai ou
quando é morto por falta de memória.

Linguagens: **Python 3** (supervisor, só biblioteca padrão), **Bash**
(instalador) e **systemd** (serviço).

## O problema (e a solução de cada pedaço)

| Problema encontrado | Solução |
|---|---|
| `flatpak run` quebra: o container bloqueia o loopback do bubblewrap (`bwrap: loopback: Failed RTM_NEWADDR` → `ldconfig failed`) | Rodar o binário do Vinegar **direto**, com o loader/libs do runtime Flatpak, sem sandbox |
| Download do WebView2 da Microsoft falha (conexão resetada) | `webview = ""` na config do Vinegar; login cai para **Login via Browser** |
| DXVK crasha na inicialização sobre renderização por software | `renderer = "Vulkan"` — Vulkan nativo do Studio sobre Lavapipe |
| Lavapipe do runtime Flatpak exige glibc mais nova que a do host | Mesa Vulkan/EGL **do host** via apt (`mesa-vulkan-drivers`, `libegl1`) |
| Pacotes apt somem quando a VM é substituída | Supervisor verifica e **reinstala** o que faltar antes de lançar |
| Studio parado usa ~1,6 GB e já foi morto por OOM | Guarda de RAM (só lança com ≥1,2 GB disponíveis), teto de memória no systemd e reinício com backoff |

## Uso

```bash
bash install.sh          # instala dependências + serviço systemd e ativa
python3 studio_permanente.py status
python3 studio_permanente.py screenshot studio.png
journalctl -u roblox-studio -f
```

O Studio abre numa tela virtual (Xvfb `:99`, 1600×900) e para na **tela de
login**. Nenhuma senha é pedida ou guardada aqui: quem loga é o dono da
conta, pelo botão **Login via Browser**.

## Limites honestos

- Renderização é **por software** (Lavapipe/llvmpipe): abre e funciona,
  mas edição 3D pesada vai ser lenta. Não há GPU nesta VM.
- Sem WebView, páginas web internas (Toolbox etc.) podem não carregar.
- Vinegar é projeto da comunidade, não oficial da Roblox.

## Estrutura

- `studio_permanente.py` — supervisor: dependências, config, tela virtual,
  lançamento, guarda de RAM, reinício com backoff, status e screenshot
- `install.sh` — instalação completa + ativação do serviço
- `systemd/roblox-studio.service` — serviço permanente (`Restart=always`)
- `tests/` — testes da config e das guardas

Feito para o ecossistema Luna. Licença MIT.

## Integração com o AvanT 🧠

O AvanT não cria RAM nem CPU — nenhum software cria. O que ele faz é
**descobrir a capacidade real da máquina e planejar fatias dela**
(`avant doctor`, `avant plan`), para o Studio só consumir hardware
quando couber sem apertar o resto:

- Antes de lançar, o supervisor pergunta ao AvanT se uma fatia de
  **2 núcleos / 2 GB** é viável agora (`avant plan --cpu-cores 2
  --ram-gb 2`). Se o AvanT disser inviável, o Studio espera.
- Sem o binário `avant` instalado, vale só a guarda de RAM local.
- O serviço systemd limita o consumo: `MemoryMax=3G`, `CPUQuota=200%`
  e `Nice=10`, para o Studio nunca roubar a máquina dos outros trabalhos.

É o ecossistema Luna se ajudando: AvanT decide *se cabe*, o Studio
Permanente decide *como abrir e manter aberto*.

### Hardware artificial do projeto

`avant/studio.hardware.json` declara, no contrato `avant.hardware/v1`,
o hardware artificial do Studio Permanente:

- `cpu-studio`: fatia lógica de 2 threads sobre o pool medido `cpu-ai`
- `host-studio-memory`: fatia lógica de 2 GiB sobre `host-ai-memory`
- `gpu-studio-software` + `gpu-studio-memory`: GPU de software
  **simulada** (Lavapipe), marcada como simulada — não é GPU/VRAM física

O supervisor carrega essa definição, deriva dela o plano pedido ao
AvanT e impõe o orçamento com guarda de RAM e limites do systemd.
Hardware artificial aqui é contrato e orçamento sobre capacidade real,
nunca capacidade inventada.

Plano de acesso pelo navegador: [docs/acesso-navegador.md](docs/acesso-navegador.md).

## Docker local

Tudo num container, acesso só pela própria máquina: [docs/docker-local.md](docs/docker-local.md).

O que já está pronto e o que falta: [docs/o-que-falta.md](docs/o-que-falta.md).

### Perfil leve

O AvanT nao substitui RAM real — memoria artificial e orcamento e
contabilidade sobre a RAM do host, nunca capacidade inventada. O que
da para fazer e **gastar menos da fatia**: tela virtual 1280x720,
Lavapipe limitado a 2 threads, log do Wine desligado, malloc enxuto
e `MemoryHigh=2G` no systemd pressionando o processo a devolver
memoria antes de chegar no teto.
