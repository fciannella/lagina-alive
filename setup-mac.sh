#!/usr/bin/env bash
# Build the editor modules, copy template content, and create initial materials.
set -euo pipefail
: "${UE_ROOT:=/Users/Shared/Epic Games/UE_5.8}"
export UE_ROOT
ROOT="$(cd "$(dirname "$0")" && pwd)"
TEMPLATES="$UE_ROOT/Templates"

for resource in TP_ThirdPersonBP/Content \
    TemplateResources/High/LevelPrototyping/Content \
    TemplateResources/High/Characters/Content TemplateResources/High/Input/Content; do
    [[ -d "$TEMPLATES/$resource" ]] || {
        echo "Missing $TEMPLATES/$resource. Install Unreal's templates and feature packs." >&2; exit 1;
    }
done

bash "$ROOT/Plugins/Pipecat/ThirdParty/build-mac.sh"
# UE 5.8's Mac linker does not track these external static archives as action
# prerequisites. Rebuild the project if a library is newer than the plugin.
BUILD_ARGS=(-architecture=arm64 "-MaxParallelActions=${BUILD_JOBS:-6}")
PLUGIN="$ROOT/Plugins/Pipecat/Binaries/Mac/libUnrealEditor-Pipecat.dylib"
if [[ -f "$PLUGIN" ]]; then
    for library in "$ROOT/Plugins/Pipecat/ThirdParty/Mac/lib/"*.a; do
        if [[ "$library" -nt "$PLUGIN" ]]; then
            BUILD_ARGS+=(-Rebuild)
            break
        fi
    done
fi
bash "$UE_ROOT/Engine/Build/BatchFiles/Mac/Build.sh" PipecatRoomEditor Mac Development \
    "-Project=$ROOT/PipecatRoom.uproject" "${BUILD_ARGS[@]}"

# Existing project content may have edits; copy only missing files.
mkdir -p "$ROOT/Content"
rsync -a --ignore-existing "$TEMPLATES/TP_ThirdPersonBP/Content/" "$ROOT/Content/"
for pack in LevelPrototyping Characters Input; do
    mkdir -p "$ROOT/Content/$pack"
    rsync -a --ignore-existing "$TEMPLATES/TemplateResources/High/$pack/Content/" "$ROOT/Content/$pack/"
done
chmod -R u+w "$ROOT/Content"

if [[ ! -f "$ROOT/Content/Room/M_Flat.uasset" && ! -f "$ROOT/Content/Room/M_Ring.uasset" ]]; then
    "$UE_ROOT/Engine/Binaries/Mac/UnrealEditor-Cmd" "$ROOT/PipecatRoom.uproject" \
        -run=pythonscript "-script=$ROOT/Scripts/create_content.py" -unattended -nosplash -nullrhi
fi
for material in M_Flat M_Ring; do
    [[ -f "$ROOT/Content/Room/$material.uasset" ]] || {
        echo "Missing $material. See Scripts/create_content.py to regenerate the materials." >&2; exit 1;
    }
done
echo "Mac setup complete. Run: bash run-mac.sh"
