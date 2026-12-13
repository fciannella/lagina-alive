# syntax=docker/dockerfile:1.7
FROM node:22-bookworm-slim AS signalling

ADD --checksum=sha256:6909ce40d246ee2dc4f125ff5ad5015b678f03d6342d217542938b1ed6eb278f https://codeload.github.com/EpicGames/PixelStreamingInfrastructure/tar.gz/refs/tags/UE5.8-0.1.0 /tmp/pixel-streaming.tar.gz
WORKDIR /opt/pixel-streaming
RUN tar -xzf /tmp/pixel-streaming.tar.gz --strip-components=1 \
    && npm ci --include-workspace-root --workspace Common --workspace Signalling \
        --workspace SignallingWebServer --workspace Frontend/library \
        --workspace Frontend/ui-library --workspace Frontend/implementations/typescript \
    && npm run build:cjs --workspace Common --workspace Signalling \
    && npm run build:all:esm \
    && test -s SignallingWebServer/www/player_esm.html \
    && npm ci --omit=dev --ignore-scripts --workspace Common --workspace Signalling \
        --workspace SignallingWebServer \
    && node SignallingWebServer/dist/index.js --version

FROM node:22-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates libasound2 libegl1 libfontconfig1 libgl1 libnss3 \
        libpulse0 libvulkan1 libx11-6 libx11-xcb1 libxcb1 libxcb-dri3-0 \
        libxcb-randr0 libxcursor1 libxext6 libxi6 libxkbcommon0 libxkbcommon-x11-0 \
        libxrandr2 libxinerama1 libxrender1 libxss1 tini \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -m 0700 -o node -g node /home/node/.runtime

ENV NVIDIA_DRIVER_CAPABILITIES=compute,graphics,video,utility,display \
    XDG_RUNTIME_DIR=/home/node/.runtime

COPY --from=signalling /opt/pixel-streaming /opt/pixel-streaming
COPY --chown=node:node game/ /opt/lagina/
COPY --chmod=755 start-lagina.sh /usr/local/bin/start-lagina

USER node
WORKDIR /opt/lagina
EXPOSE 8080/tcp
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/usr/local/bin/start-lagina"]
