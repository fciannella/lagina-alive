#!/usr/bin/env bash
# Cook the current Lagina checkout and assemble a Linux container build context.
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
output="${1:-$root/Saved/LaginaLinux}"

if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
    echo 'Run this script on a Linux x86_64 build host.' >&2
    exit 1
fi

: "${UE_ROOT:?Set UE_ROOT to an Unreal Engine 5.8 Linux installation}"
: "${PIPECAT_CLIENT_CXX:?Set PIPECAT_CLIENT_CXX to the pipecat-client-cxx checkout}"
build_jobs="${LAGINA_BUILD_JOBS:-12}"
if [[ ! "$build_jobs" =~ ^[1-9][0-9]*$ ]]; then
    echo 'LAGINA_BUILD_JOBS must be a positive integer.' >&2
    exit 1
fi
export UE_ROOT PIPECAT_CLIENT_CXX
UE_ROOT="$(cd -- "$UE_ROOT" && pwd)"
PIPECAT_CLIENT_CXX="$(cd -- "$PIPECAT_CLIENT_CXX" && pwd)"

uat="$UE_ROOT/Engine/Build/BatchFiles/RunUAT.sh"
build_editor="$UE_ROOT/Engine/Build/BatchFiles/Linux/Build.sh"
editor="$UE_ROOT/Engine/Binaries/Linux/UnrealEditor"
runtime="$root/deploy/linux"
for file in "$uat" "$build_editor" "$editor" "$PIPECAT_CLIENT_CXX/CMakeLists.txt" \
    "$UE_ROOT/Engine/Plugins/Media/PixelStreaming2/PixelStreaming2.uplugin" \
    "$root/Config/LaginaLayout.json"; do
    if [[ ! -s "$file" ]]; then
        printf 'Required build input is missing: %s\n' "$file" >&2
        exit 1
    fi
done

if [[ -e "$output" || -L "$output" ]]; then
    printf 'Choose a new output path. Already exists: %s\n' "$output" >&2
    exit 1
fi

mkdir -p -- "$(dirname -- "$output")"
output="$(cd -- "$(dirname -- "$output")" && pwd)/$(basename -- "$output")"
work="$(mktemp -d "$(dirname -- "$output")/.lagina-linux.XXXXXX")"
cleanup() {
    local result=$?
    if (( result == 0 )); then
        rm -rf -- "$work"
    else
        printf 'Build files and any generated logs are in %s\n' "$work" >&2
    fi
}
trap cleanup EXIT

project="$work/project"
archive="$work/archive"
mkdir -p -- "$project"
rsync -a --exclude='.DS_Store' --exclude='Binaries/' --exclude='Intermediate/' \
    --exclude='Saved/' --exclude='DerivedDataCache/' --exclude='ThirdParty/build/' \
    --exclude='ThirdParty/Linux/' --exclude='ThirdParty/Mac/' --exclude='ThirdParty/Win64/' \
    "$root/PipecatRoom.uproject" "$root/Config" "$root/Content" "$root/Source" \
    "$root/Plugins" "$project/"

if [[ ! -s "$project/Content/ThirdPerson/Blueprints/BP_ThirdPersonGameMode.uasset" ]]; then
    templates="$UE_ROOT/Templates"
    if [[ ! -d "$templates/TP_ThirdPersonBP/Content" ]]; then
        printf 'Install Unreal’s Third Person template from your Unreal installation.\n' >&2
        exit 1
    fi
    rsync -a --ignore-existing "$templates/TP_ThirdPersonBP/Content/" "$project/Content/"
    for pack in LevelPrototyping Characters Input; do
        source="$templates/TemplateResources/High/$pack/Content"
        if [[ ! -d "$source" ]]; then
            printf 'Missing Unreal template content: %s\n' "$source" >&2
            exit 1
        fi
        install -d "$project/Content/$pack"
        rsync -a --ignore-existing "$source/" "$project/Content/$pack/"
    done
fi

# Include Pixel Streaming 2 in the cooked build while keeping the development
# project descriptor available to the existing Mac and Windows workflows.
python3 - "$project/PipecatRoom.uproject" <<'PY'
import json
import sys
from pathlib import Path

descriptor_path = Path(sys.argv[1])
descriptor = json.loads(descriptor_path.read_text())
plugins = descriptor.setdefault('Plugins', [])
pixel_streaming = next((plugin for plugin in plugins if plugin['Name'] == 'PixelStreaming2'), None)
if pixel_streaming is None:
    pixel_streaming = {'Name': 'PixelStreaming2'}
    plugins.append(pixel_streaming)
pixel_streaming['Enabled'] = True
descriptor_path.write_text(json.dumps(descriptor, indent=4) + '\n')
PY

CMAKE_BUILD_PARALLEL_LEVEL="$build_jobs" bash "$project/Plugins/Pipecat/ThirdParty/build-linux.sh"
bash "$build_editor" PipecatRoomEditor Linux Development "-Project=$project/PipecatRoom.uproject" \
    "-MaxParallelActions=$build_jobs"
if [[ ! -s "$project/Content/Room/M_Flat.uasset" || ! -s "$project/Content/Room/M_Ring.uasset" ]]; then
    "$editor" "$project/PipecatRoom.uproject" \
        -run=pythonscript "-script=$root/Scripts/create_content.py" -unattended -nosplash -nullrhi
fi
for material in M_Flat M_Ring; do
    if [[ ! -s "$project/Content/Room/$material.uasset" ]]; then
        printf 'Unreal did not create %s.\n' "$material" >&2
        exit 1
    fi
done
bash "$uat" BuildCookRun -utf8output -unattended -nop4 \
    "-project=$project/PipecatRoom.uproject" -target=PipecatRoom -platform=Linux \
    -clientconfig=Development -build -cook -CookAll -stage -pak -package -archive \
    -nodebuginfo "-ubtargs=-MaxParallelActions=$build_jobs" "-archivedirectory=$archive"

game="$archive/Linux"
if [[ ! -x "$game/PipecatRoom.sh" ]]; then
    printf 'Unreal did not produce the expected Linux launcher: %s\n' "$game/PipecatRoom.sh" >&2
    exit 1
fi

# The game reads these layout and reconstruction datasets through ProjectConfigDir.
install -d "$game/PipecatRoom/Config"
install -m 0644 "$root"/Config/Lagina*.json "$game/PipecatRoom/Config/"

context="$work/context"
mkdir -- "$context"
mv -- "$game" "$context/game"
install -m 0644 "$runtime/Dockerfile" "$context/Dockerfile"
install -m 0755 "$runtime/start-lagina.sh" "$context/start-lagina.sh"
mkdir -- "$context/nvcf"
ln -- "$context/game/PipecatRoom/Binaries/Linux/PipecatRoom" "$context/nvcf/PipecatRoom"
install -m 0644 "$runtime/Dockerfile.nvcf" "$context/nvcf/Dockerfile"
install -m 0644 "$runtime/nvidia_icd.json" "$context/nvcf/nvidia_icd.json"
install -m 0755 "$runtime/nvcf-bridge.py" "$context/nvcf/nvcf-bridge.py"
install -m 0644 "$runtime/lagina_audio.py" "$context/nvcf/lagina_audio.py"
install -m 0644 "$root/Source/PipecatRoom/LaginaCommands.cpp" "$context/nvcf/LaginaCommands.cpp"
mkdir -- "$context/nvcf/bot"
install -m 0644 "$root"/bot/*.py "$root/bot/characters.json" "$root/bot/pyproject.toml" \
    "$root/bot/uv.lock" "$context/nvcf/bot/"
printf 'bot/.*\n' > "$context/nvcf/.dockerignore"
printf 'nvcf/\n' > "$context/.dockerignore"
mv -T --no-clobber -- "$context" "$output"
if [[ -d "$context" ]]; then
    printf 'Another process created the output path: %s\n' "$output" >&2
    exit 1
fi
printf 'Linux container build context: %s\n' "$output"
