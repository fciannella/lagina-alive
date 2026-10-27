# Native Mac setup

The project builds as a native Apple Silicon Unreal application. It still
contains the original house scene; the ancient sanctuary is the next stage,
defined in [the Lagina brief](LAGINA-BRIEF.md).

## Build and run

Install Unreal **5.8** through Epic Games Launcher, including its templates
and feature packs, and install Xcode with its command-line tools. The verified
engine version is **5.8.4**. From the repository root:

```sh
xcodebuild -downloadComponent MetalToolchain
brew install cmake ninja openssl@3
export UE_ROOT="/Users/Shared/Epic Games/UE_5.8"
bash Scripts/check-mac-sdk.sh
bash setup-mac.sh
bash run-mac.sh -PipecatNoMicrophone
```

The first command script fetches the pinned official Pipecat C++ SDK revision
`eab6fb2e1777dd18b07b3cfa59499b018ffea82c` and runs its standalone tests.
`setup-mac.sh` builds the production libraries against Unreal's bundled curl
and OpenSSL, compiles the game and plugin, copies missing Third Person template
assets, and creates the initial materials. Existing template files and an
existing pair of game materials are preserved. Initial asset processing and
shader compilation can take several minutes.

Recent Xcode versions install the Metal compiler separately. Finding a `metal`
executable with `xcrun --find metal` is not sufficient: verify it actually runs
with `xcrun metal --version`. The launch script checks this before starting Unreal.

The setup script rebuilds project modules when a static Pipecat library is newer
than the plugin, accounting for Unreal 5.8's Mac linker dependency tracking.

`run-mac.sh` launches the native development game through Unreal Editor at
1280 × 800 with WebSocket transport. Walk with WASD and look with the mouse.
The command above disables microphone capture so the environment can be tested
before setting up voice. A bot connection error is expected if no bot is running;
it does not prevent exploring the scene. The script passes additional Unreal
arguments through, for example `-ResX=1600 -ResY=900`.

`UE_ROOT` overrides the engine location. `PIPECAT_CLIENT_CXX` can point to an
existing compatible SDK checkout for the production build. `BUILD_JOBS` controls
compilation concurrency, defaulting to six. The library build defaults match
UE 5.8.4's bundled curl 8.15.0 and OpenSSL 1.1.1t; check the engine's module rules
before changing `UE_CURL_DIR` or `UE_OPENSSL_DIR` for another engine release.
Generated libraries, content, intermediate files and caches are ignored by Git.

## Live voice

Create the ignored `bot/.env` from `bot/env.example` and fill in the required
OpenAI (or configured PhoneLLM), Cartesia, Deepgram and Jev credentials. Do not
commit credentials. Then start the bot in a separate terminal:

```sh
cd bot
uv run bot.py -t websocket
```

Launch `bash run-mac.sh` without `-PipecatNoMicrophone`. Unreal Editor may ask
for macOS microphone permission. Headphones help avoid feedback. This WebSocket
route does not require Daily or a remote GPU. Microphone capture and a complete
live voice conversation still require verification with configured credentials.

## Validation on 27 October 2026

- Apple M4 Pro, 48 GiB memory, macOS 26.7.1, Xcode 27.1.
- Unreal 5.8.4 accepts the installed Xcode and macOS SDK.
- Apple's Metal Toolchain component is installed and `xcrun metal --version`
  runs successfully (compiler 32023.921).
- Native ARM64 editor modules compiled and linked successfully for both the
  game and Pipecat plugin.
- The template/material setup completed successfully. The house scene renders
  through Metal SM6, character background activities run, and a held W key moves
  the player. Captured mouse input still needs a manual check.
- Launching with the bot stopped now reports a connection warning and leaves
  the game running, instead of aborting on an SDK exception.
- The standalone Pipecat core and WebSocket SDK tests passed: **125 tests**.
- The Python 3.12 bot environment passed **129 tests** during initial setup.

The standalone SDK check uses Homebrew OpenSSL and the macOS SDK's curl.
The game uses a separate build against Unreal's bundled libraries, targeting
macOS 14.0 to match this engine's deployment target. The plugin enables Unreal's
AudioCapture module on Mac and uses the SDK's current user-input callback while
retaining the older callback for SDK versions before 1.2. Two compiler findings
in the original scene were also fixed without changing their behavior.
The plugin catches Pipecat's exception base explicitly because Unreal's Mac
compilation produces a local `std::exception` type descriptor that does not
match the system libc++ hierarchy used by the SDK's errors. The unavailable-bot
launch exercised this error path successfully.

Mac-specific settings use Metal SM6, software Lumen and reduced shadow/fog
settings. Hardware ray tracing and MegaLights are disabled for this baseline.
A packaged standalone `.app`, distribution signing, microphone capture and live
conversation have not yet been validated. The existing Windows workflow remains
in the [README](README.md).

Epic's [Mac development requirements](https://dev.epicgames.com/documentation/unreal-engine/macos-development-requirements-for-unreal-engine)
provide the vendor reference. The installed engine's SDK configuration and actual
build are the checks used for this machine's newer Xcode; the machine-wide Xcode
selection has not been changed.

Game logs on this Mac are written to `~/Library/Logs/PipecatRoom/PipecatRoom.log`;
editor commandlet logs are under `~/Library/Logs/Unreal Engine/PipecatRoomEditor/`.
