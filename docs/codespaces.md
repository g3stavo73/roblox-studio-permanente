# Stulua no GitHub Codespaces (RAM de verdade, grátis)

A máquina padrão do Codespaces tem **2 núcleos e 8 GB de RAM**. Contas
pessoais gratuitas do GitHub incluem **120 horas-núcleo/mês** (60 horas
reais na máquina de 2 núcleos) e 15 GB-mês de armazenamento, sem precisar
cadastrar forma de pagamento para começar.

É a rota para rodar o Stulua quando o host local não tem RAM livre
suficiente: lá dentro, a guarda de RAM do supervisor (1.200 MB) passa com
folga.

## Como abrir

1. No repositório `g3stavo73/stulua`, botão **Code → Codespaces → Create
   codespace on main** (máquina padrão, 2 núcleos).
2. O `.devcontainer/devcontainer.json` constrói a imagem do `Dockerfile`
   do projeto e, ao iniciar, sobe o supervisor + noVNC
   (`docker-entrypoint.sh`, log em `/tmp/stulua.log`).
3. Na aba **Ports** do VS Code no navegador, abra a porta **6080**
   (visibilidade **privada** — só a sua conta GitHub acessa).
4. A senha do VNC é gerada na primeira subida e fica dentro do codespace:
   no terminal, `cat ~/.local/share/studio-permanente/web-password.txt`.
5. Na tela do Studio, login pelo **Login via Browser**.

## Limites honestos

- Sem GPU: renderização por software (Lavapipe), igual ao host local.
- O codespace para sozinho após ~30 min ocioso e consome a cota gratuita
  enquanto estiver ativo; pare/delete quando não estiver usando para não
  gastar as 60 horas nem o armazenamento.
- A primeira subida baixa Vinegar/Wine/Studio (alguns GB) e demora.
- Nunca mude a porta 6080 para pública: a tela do Studio é só sua.
- Ainda não validado de ponta a ponta num codespace real; a imagem é a
  mesma do Docker local (CI verde), mas o runtime dentro do Codespaces
  precisa da primeira execução para confirmar.
