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
