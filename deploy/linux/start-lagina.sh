#!/usr/bin/env bash
set -euo pipefail

cirrus=/opt/pixel-streaming/SignallingWebServer
player_port="${LAGINA_PLAYER_PORT:-8080}"
streamer_port="${LAGINA_STREAMER_PORT:-8888}"
sfu_port="${LAGINA_SFU_PORT:-8889}"
signal_args=(--no_config --serve --http_root "$cirrus/www" --homepage player_esm.html
    --player_port "$player_port" --streamer_port "$streamer_port"
    --sfu_port "$sfu_port" --max_players 1 --log_folder /tmp/lagina-signalling)
if [[ -n "${LAGINA_PEER_OPTIONS_FILE:-}" ]]; then
    signal_args+=(--peer_options_file "$LAGINA_PEER_OPTIONS_FILE")
fi

# The packaged game and the signalling server belong to the same session.
node "$cirrus/dist/index.js" "${signal_args[@]}" &
signal_pid=$!
game_pid=
stop_children() {
    kill -TERM "$signal_pid" ${game_pid:+"$game_pid"} 2>/dev/null || true
    wait "$signal_pid" 2>/dev/null || true
    if [[ -n "$game_pid" ]]; then
        wait "$game_pid" 2>/dev/null || true
    fi
}
trap stop_children EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# Let the signalling listener open before the game initiates its connection.
for _ in {1..100}; do
    if (exec 3<>"/dev/tcp/127.0.0.1/$streamer_port") 2>/dev/null; then
        break
    fi
    if ! kill -0 "$signal_pid" 2>/dev/null; then
        echo 'Pixel Streaming signalling server exited during startup.' >&2
        exit 1
    fi
    sleep 0.1
done
if ! (exec 3<>"/dev/tcp/127.0.0.1/$streamer_port") 2>/dev/null; then
    echo 'Pixel Streaming signalling listener did not start.' >&2
    exit 1
fi

/opt/lagina/PipecatRoom.sh -Lagina -LaginaNoVoice -PipecatNoLogo -RenderOffscreen \
    -ForceRes "-ResX=${LAGINA_WIDTH:-1280}" "-ResY=${LAGINA_HEIGHT:-720}" \
    "-PixelStreamingURL=ws://127.0.0.1:$streamer_port" -Unattended -StdOut "$@" &
game_pid=$!
wait -n "$signal_pid" "$game_pid"
