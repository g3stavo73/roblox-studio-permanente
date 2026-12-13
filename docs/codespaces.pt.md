# Stulua no GitHub Codespaces

[English](codespaces.md) · **Português**

O Codespaces é o caminho quando a VM local não tem RAM livre suficiente. A
máquina padrão tem **2 núcleos e 8 GB de RAM**, o que passa com folga da guarda
de 1.200 MB por sessão do Stulua.

O GitHub Free inclui **120 horas-núcleo/mês** (60 horas reais na máquina de 2
núcleos) e 15 GB-mês de armazenamento. Não é preciso cadastrar forma de
pagamento para começar.

## Como abrir

1. Em `g3stavo73/stulua`, use **Code → Codespaces → Create codespace on main**
   e mantenha a máquina padrão de 2 núcleos.
2. O `.devcontainer/devcontainer.json` constrói o `Dockerfile` do projeto e
   inicia o entrypoint normal: supervisor, servidor de arquivos e noVNC.
3. Na aba **Ports** do VS Code, abra a porta **6080**. Mantenha a visibilidade
   **privada**; só a sua conta GitHub alcança.
4. Leia a senha VNC gerada dentro do codespace:

   ```bash
   cat ~/.local/share/stulua/web-password.txt
   ```

5. Na tela do Studio, use **Login via Browser**. Nenhuma senha passa pelo
   repositório ou pelo chat.

## Limites honestos

- Sem GPU: a renderização usa Lavapipe/llvmpipe, igual ao caminho Docker local.
- O codespace para sozinho após ~30 min ocioso, mas ainda consome cota enquanto
  está ativo. Pare ou apague quando terminar.
- A primeira subida baixa Vinegar, Wine e Studio (vários GB) e demora.
- Nunca torne a porta 6080 pública: quem alcança a tela controla o Studio
  logado.
- Este caminho **não** foi validado de ponta a ponta num codespace real ainda.
  A imagem é a mesma exercitada localmente e na CI; a primeira execução no
  Codespaces ainda precisa confirmar o runtime.
