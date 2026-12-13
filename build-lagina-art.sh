#!/usr/bin/env bash
# Rebuild the project's carved architecture and materials from their source recipe.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
LAGINA_BLENDER="${LAGINA_BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
UE_ROOT="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.8}"
"$LAGINA_BLENDER" --background --python "$ROOT/Scripts/build_lagina_art.py"
"$UE_ROOT/Engine/Binaries/Mac/UnrealEditor-Cmd" "$ROOT/PipecatRoom.uproject" \
    "-ExecutePythonScript=$ROOT/Scripts/import_lagina_art.py" -unattended -nosplash -nullrhi
