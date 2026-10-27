#!/usr/bin/env bash
# Standalone Apple Silicon compatibility check; does not install Unreal libraries.
set -euo pipefail

if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
    echo "Run this check in a native arm64 shell on an Apple Silicon Mac." >&2
    exit 1
fi

for tool in git cmake ninja xcrun; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
xcrun --find clang >/dev/null

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK_REVISION=eab6fb2e1777dd18b07b3cfa59499b018ffea82c
SOURCE="$ROOT/Plugins/Pipecat/ThirdParty/build/client-source"
BUILD="$ROOT/Plugins/Pipecat/ThirdParty/build/Mac-sdk-check"

if [[ -z "${OPENSSL_ROOT_DIR:-}" ]]; then
    command -v brew >/dev/null || { echo "Set OPENSSL_ROOT_DIR to OpenSSL 3's prefix." >&2; exit 1; }
    OPENSSL_ROOT_DIR="$(brew --prefix openssl@3)"
fi
for library in libssl.a libcrypto.a; do
    [[ -f "$OPENSSL_ROOT_DIR/lib/$library" ]] || {
        echo "Missing $OPENSSL_ROOT_DIR/lib/$library; install openssl@3 or set OPENSSL_ROOT_DIR." >&2
        exit 1
    }
done

if [[ ! -d "$SOURCE" ]]; then
    mkdir -p "$(dirname "$SOURCE")"
    git init "$SOURCE"
    git -C "$SOURCE" remote add origin https://github.com/pipecat-ai/pipecat-client-cxx.git
    git -C "$SOURCE" fetch --depth 1 origin "$SDK_REVISION"
    git -C "$SOURCE" checkout --detach FETCH_HEAD
fi
if [[ "$(git -C "$SOURCE" rev-parse HEAD)" != "$SDK_REVISION" ]]; then
    echo "Expected SDK revision $SDK_REVISION in $SOURCE; leaving your checkout unchanged." >&2
    exit 1
fi
if [[ -n "$(git -C "$SOURCE" status --porcelain)" ]]; then
    echo "SDK checkout has local changes; leaving it unchanged." >&2
    exit 1
fi

cmake -S "$SOURCE" -B "$BUILD" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_OSX_DEPLOYMENT_TARGET=14.5 \
    -DPIPECAT_BUILD_WEBSOCKET=ON \
    -DPIPECAT_BUILD_TESTS=ON \
    -DOPENSSL_ROOT_DIR="$OPENSSL_ROOT_DIR" \
    -DOPENSSL_USE_STATIC_LIBS=TRUE \
    -DCMAKE_DISABLE_FIND_PACKAGE_LibDataChannel=TRUE \
    -DCMAKE_DISABLE_FIND_PACKAGE_SpeexDSP=TRUE
cmake --build "$BUILD" --parallel "${BUILD_JOBS:-6}"
ctest --test-dir "$BUILD" --output-on-failure --parallel "${TEST_JOBS:-4}"
echo "Standalone SDK check passed. Unreal integration and live microphone/voice still need verification."
