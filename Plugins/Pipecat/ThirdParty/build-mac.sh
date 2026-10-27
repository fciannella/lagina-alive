#!/usr/bin/env bash
# Build the Apple Silicon WebSocket client against Unreal's curl and OpenSSL.
set -euo pipefail

[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || {
    echo "Run this build in a native Apple Silicon macOS shell." >&2; exit 1;
}
: "${UE_ROOT:=/Users/Shared/Epic Games/UE_5.8}"
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${PIPECAT_CLIENT_CXX:=$HERE/build/client-source}"
BUILD="$HERE/build/Mac"
PREFIX="$HERE/Mac"
THIRD_PARTY="$UE_ROOT/Engine/Source/ThirdParty"
# Versions selected by UE 5.8.4's libcurl.Build.cs and OpenSSL.Build.cs.
: "${UE_CURL_DIR:=$THIRD_PARTY/libcurl/8.15.0}"
: "${UE_OPENSSL_DIR:=$THIRD_PARTY/OpenSSL/1.1.1t}"

for required in "$PIPECAT_CLIENT_CXX/CMakeLists.txt" \
    "$UE_CURL_DIR/include/curl/curl.h" "$UE_CURL_DIR/lib/Mac/Release/libcurl.a" \
    "$UE_OPENSSL_DIR/include/Mac/openssl/ssl.h" \
    "$UE_OPENSSL_DIR/lib/Mac/libssl.a" "$UE_OPENSSL_DIR/lib/Mac/libcrypto.a"; do
    [[ -f "$required" ]] || { echo "Missing $required. See MAC-SETUP.md." >&2; exit 1; }
done

cmake -S "$PIPECAT_CLIENT_CXX" -B "$BUILD" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER="$(xcrun --find clang)" \
    -DCMAKE_CXX_COMPILER="$(xcrun --find clang++)" \
    -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 \
    -DPIPECAT_BUILD_WEBSOCKET=ON \
    -DPIPECAT_BUILD_TESTS=OFF \
    -DCMAKE_DISABLE_FIND_PACKAGE_LibDataChannel=TRUE \
    -DCMAKE_DISABLE_FIND_PACKAGE_SpeexDSP=TRUE \
    -DCMAKE_DISABLE_FIND_PACKAGE_nlohmann_json=TRUE \
    -DCURL_INCLUDE_DIR="$UE_CURL_DIR/include" \
    -DCURL_LIBRARY="$UE_CURL_DIR/lib/Mac/Release/libcurl.a" \
    -DOPENSSL_ROOT_DIR= \
    -DOPENSSL_USE_STATIC_LIBS=TRUE \
    -DOPENSSL_INCLUDE_DIR="$UE_OPENSSL_DIR/include/Mac" \
    -DOPENSSL_SSL_LIBRARY="$UE_OPENSSL_DIR/lib/Mac/libssl.a" \
    -DOPENSSL_CRYPTO_LIBRARY="$UE_OPENSSL_DIR/lib/Mac/libcrypto.a"
cmake --build "$BUILD" --parallel "${BUILD_JOBS:-6}"
cmake --install "$BUILD" --prefix "$PREFIX"
echo "Installed the ARM64 Pipecat libraries in $PREFIX"
