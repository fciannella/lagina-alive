#!/usr/bin/env bash
# Build a system-allocated audio process, isolated from Unreal's C++ allocator.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SOURCE="$HERE/MacMicrophone/main.mm"
OUTPUT="$HERE/../Binaries/Mac/PipecatMicrophone"
if [[ ! -f "$OUTPUT" || "$SOURCE" -nt "$OUTPUT" || "$0" -nt "$OUTPUT" ]]; then
    mkdir -p "$(dirname "$OUTPUT")"
    xcrun clang++ -std=c++17 -fobjc-arc -O2 -Wall -Wextra -Werror \
        -arch arm64 -mmacosx-version-min=14.0 \
        -framework AVFoundation -framework CoreAudio \
        "$SOURCE" -o "$OUTPUT"
    codesign --force --sign - "$OUTPUT"
fi
