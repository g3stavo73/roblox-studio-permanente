# Studio Permanente local: tudo num container, acesso so pela maquina local.
# Build:  docker build -t studio-permanente .
# Run:    docker compose up -d   (porta publicada SOMENTE em 127.0.0.1)
FROM ubuntu:24.10

LABEL org.opencontainers.image.title="studio-permanente" \
      org.opencontainers.image.description="Roblox Studio permanente via Vinegar/Wine, Vulkan por software, noVNC local" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/g3stavo73/roblox-studio-permanente"

ENV DEBIAN_FRONTEND=noninteractive \
    HOME=/home/studio \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 flatpak xvfb ffmpeg dbus procps \
      mesa-vulkan-drivers libegl1 \
      x11vnc websockify novnc \
      ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -d /home/studio studio
WORKDIR /app
COPY studio_permanente.py studio_sessoes.py studio_arquivos.py \
     studio_web.sh docker-entrypoint.sh ./
COPY avant/ ./avant/
RUN chmod +x studio_web.sh docker-entrypoint.sh \
    && chown -R studio:studio /app /home/studio

USER studio
# Dados persistentes (Vinegar, Studio, senha VNC) ficam neste volume.
VOLUME ["/home/studio"]
# noVNC (websockify). Publique apenas em 127.0.0.1 no host.
EXPOSE 6080
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD curl -fsS http://127.0.0.1:6080/vnc.html >/dev/null || exit 1
ENTRYPOINT ["/app/docker-entrypoint.sh"]
