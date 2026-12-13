# Stulua local: everything in one container, accessible only from localhost.
# Build:  docker build -t stulua .
# Run:    docker compose up -d   (port published on 127.0.0.1 ONLY)
FROM ubuntu:24.04

LABEL org.opencontainers.image.title="stulua" \
      org.opencontainers.image.description="Permanent Roblox Studio via Vinegar/Wine, software Vulkan, local noVNC" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/g3stavo73/roblox-studio-permanente"

ENV DEBIAN_FRONTEND=noninteractive \
    HOME=/home/stulua \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 flatpak xvfb ffmpeg dbus procps \
      mesa-vulkan-drivers libegl1 \
      x11vnc websockify novnc \
      ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -d /home/stulua stulua \
    && mkdir -p /tmp/.X11-unix \
    && chmod 1777 /tmp/.X11-unix
WORKDIR /app
COPY stulua.py stulua_sessions.py stulua_files.py stulua_settings.py \
     stulua_web.sh docker-entrypoint.sh ./
COPY avant/ ./avant/
RUN chmod +x stulua_web.sh docker-entrypoint.sh \
    && chown -R stulua:stulua /app /home/stulua

USER stulua
# Persistent data (Vinegar, Studio, VNC password, settings) lives in this volume.
VOLUME ["/home/stulua"]
# noVNC (websockify). Publish only on 127.0.0.1 on the host.
EXPOSE 6080
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD curl -fsS http://127.0.0.1:6080/vnc.html >/dev/null || exit 1
ENTRYPOINT ["/app/docker-entrypoint.sh"]
