# Native Mac setup: progress and next checks

Lagina Alive targets a native Apple Silicon Unreal application. The current
repository still contains the original house scene. The ancient sanctuary
reconstruction is defined in [the Lagina brief](LAGINA-BRIEF.md).

## Verified on 27 October 2026

- Apple M4 Pro, 48 GiB memory, macOS 26.7.1.
- Xcode 27.1: Clang and Metal tools are available. Compatibility with Unreal's
  build system has not yet been established.
- Epic Games Launcher is installed and signed in; Unreal installation is pending.
- Python 3.12 bot environment: 129 tests passed.
- Pipecat C++ SDK at commit
  `eab6fb2e1777dd18b07b3cfa59499b018ffea82c`: the core client and WebSocket
  transport built as native ARM64 binaries, and all 125 upstream tests passed.

The standalone SDK check uses Homebrew OpenSSL and the macOS SDK's curl.
It establishes that those native dependencies compile on this machine. It does
not establish that the Unreal plugin links, the game runs, or a live voice
conversation works. No game build or microphone test has passed yet.

## Reproduce the standalone SDK check

Install Xcode and its command-line tools, then install the build dependencies:

```sh
brew install cmake ninja openssl@3
bash Scripts/check-mac-sdk.sh
```

Run from the repository root. The script fetches the pinned official Pipecat
SDK revision into the ignored `Plugins/Pipecat/ThirdParty/build/` directory,
builds it, and runs its tests. It preserves an existing checkout and refuses to
replace a different revision or local changes. CMake downloads upstream build
dependencies on the first run. `OPENSSL_ROOT_DIR`, `BUILD_JOBS` and `TEST_JOBS`
can override the OpenSSL prefix and build/test concurrency.

This script deliberately does not populate `ThirdParty/Mac`: the plugin's
production libraries need to be built against dependencies compatible with
the installed Unreal engine.

## Unreal installation and integration

The project targets Unreal **5.8**, including its C++ include-order and build
settings. Install that version through Epic Games Launcher with Mac support,
engine source headers, and the templates/resources needed by the Third Person
template. Optional platform packages and editor debug symbols can be omitted
for the initial build to conserve disk space.

After installation:

1. Inspect the installed engine's Mac SDK/Xcode version requirements. Use a
   per-build `DEVELOPER_DIR` if a different Xcode is needed; avoid changing the
   machine-wide developer selection used by other projects.
2. Build the Pipecat core and WebSocket transport with compatible curl/OpenSSL
   libraries, then add Mac to the plugin's supported platforms and enable its
   AudioCapture dependency on Mac.
3. Compile `PipecatRoomEditor` for Mac ARM64. Port the template/material setup
   currently implemented in `setup.ps1` to the Mac engine paths.
4. Establish conservative Mac rendering settings and verify the existing scene
   starts, renders and supports walking. Begin with software Lumen before
   evaluating experimental rendering features.
5. Verify microphone permission/capture and one complete voice conversation
   using WebSocket transport. The bot runs locally with hosted voice services;
   this route does not require Daily or a remote GPU.

API credentials belong in the ignored `bot/.env`, following `bot/env.example`.
The default bot uses OpenAI, Cartesia, Deepgram and Jev credentials. Compilation
and scene testing can proceed without a working live voice connection.

Epic's [Mac development requirements](https://dev.epicgames.com/documentation/unreal-engine/macos-development-requirements-for-unreal-engine)
are the vendor reference; the installed engine and actual build remain the
checks for this machine's newer Xcode. The original Windows instructions remain
in the [README](README.md).
