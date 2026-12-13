#!/usr/bin/env bash
# Launch the development game; extra Unreal arguments are passed through.
# Unreal takes the first matching ResX/ResY, so caller values precede defaults.
set -euo pipefail
: "${UE_ROOT:=/Users/Shared/Epic Games/UE_5.8}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
if ! xcrun metal --version >/dev/null 2>&1; then
    echo "Install Xcode's Metal compiler: xcodebuild -downloadComponent MetalToolchain" >&2
    exit 1
fi
for required in Binaries/Mac/libUnrealEditor-PipecatRoom.dylib \
    Plugins/Pipecat/Binaries/Mac/libUnrealEditor-Pipecat.dylib \
    Plugins/Pipecat/Binaries/Mac/PipecatMicrophone \
    Content/ThirdPerson/Blueprints/BP_ThirdPersonGameMode.uasset \
    Content/Room/M_Flat.uasset Content/Room/M_Ring.uasset; do
    [[ -f "$ROOT/$required" ]] || {
        echo "Missing $required. Run bash setup-mac.sh first." >&2; exit 1;
    }
done
exec /usr/bin/arch -arm64 "$UE_ROOT/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" \
    "$ROOT/PipecatRoom.uproject" -game -PipecatTransport=websocket \
    -PipecatNoLogo -windowed "$@" -ResX=1280 -ResY=800
