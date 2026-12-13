# Native Mac setup

The project builds as a native Apple Silicon Unreal application. It now includes
the first ancient sanctuary reconstruction and the original house conversation demo.

## Lagina exploration

The ancient sanctuary launches with `./run-lagina.sh`. Start its speech server
with `uv run tour.py -t websocket --host localhost --port 7861` from `bot`.
It supports guided tours, nearby conversations, and free-exploration voice controls.
Set the guide's ASR and TTS choices in `bot/.env`. See the [provider settings](docs/lagina/GUIDED-TOUR.md#speech-providers).
The older `explore.py` server supports only basic fixed commands, using
the existing `ASSEMBLYAI_API_KEY`. This mode controls the player's own avatar and
requires no Jev, LLM or TTS service. `-LaginaNoVoice` enables keyboard-only play.
See the [reconstruction guide](docs/lagina/RECONSTRUCTION.md) for its plan,
historical assumptions, controls and validation. The house-specific instructions
below still apply to `run-mac.sh` and `bot/bot.py`.

### Night with moonlight and torches

Press **L** to switch between daylight and night. Say **“Make it night”**,
**“Show me the sanctuary by moonlight”**, or **“Bring back daylight”**.
Equivalent requests work in other languages, for example **“Accendi le torce”**
and **“Torniamo alla luce del giorno”**. Lighting also works during guided tours;
it does not change the pending stop. As with other speech, the guide waits while
you speak; ask her to continue when ready.

Start directly at night from the repository root:

```sh
./run-lagina.sh -LaginaNight
```

Night includes a moon aligned with its directional light, stars, animated flames,
and 27 bronze torch stands placed clear of entrances and stairs. White marble
keeps its material and picks up cool moonlight and warm firelight. The stands and
their placement are interpretive scenery, not a claim about excavated fixtures.
Daylight remains the default; **L** works without a voice connection. No new UI
overlay or API key is needed. A lighting-only voice request preserves an existing
walking plan. Flames and local lights are disabled during daylight; torch
lights and shadows fade out with distance to limit rendering cost on Mac.

### Free-exploration voice controls

Say **“End the tour”** (Italian: **“Termina il tour”**) before controlling your
own avatar by voice. Pausing the guide still leaves the guided tour active.
The same running `tour.py` server handles these commands and conversations.
Keep `ASSEMBLYAI_API_KEY` and `OPENROUTER_API_KEY` in the ignored `bot/.env`.

| Control | Examples |
| --- | --- |
| Walk or run | “Move forward”, “Run backward”, “Run forward five metres” |
| Sideways or diagonal movement | “Step left”, “Move forward right” |
| Change pace or stop | “Faster”, “Slow down”, “Stop” |
| Look and turn | “Turn left 30 degrees”, “Look up”, “Look straight ahead” |
| Continuous looking | “Keep turning right”, “Stop turning” |
| Navigate | “Run to the altar”, “Take me to the inner chamber” |
| Leave a room or building | “Walk out of this room”, “Go outside” |
| Use stairs | “Walk up the altar stairs”, “Take me to the foot of the stairs” |
| Correct or combine requests | “The staircase, I mean”, “Go outside, then turn left” |
| Face a landmark | “Look at the temple” |
| Jump | “Jump” |
| Perspective | “First person”, “Third person”, “Switch view” |
| Map and close-ups | “Show the map”, “Show the west frieze close-up”, “Next detail”, “Back to my avatar” |
| Pointer and controls | “Release the mouse”, “Capture mouse”, “Show controls”, “Hide controls” |

Equivalent requests work through the multilingual model, for example **“Corri
avanti”**, **“Fermati”**, **“Portami all’altare”**, and **“Gira a sinistra”**.
Natural phrasing goes through a dedicated Luna movement planner with a compact
live snapshot of your room, exits, heading, current journey and available targets.
It remembers the last eight requests and Unreal's execution results, so follow-up
corrections can retain their destination. The historical guide prompt is separate.
Commands do not wait for synthesized speech. A short “Stop” bypasses model
inference and can take effect from the interim transcript.

Directions follow your current view. An unspecified distance means continuous
movement until stopped; a “step” is 60 cm and “a bit” defaults to about two metres. Requested distances are bounded to
0.1–100 metres. Running uses twice your normal walking speed and resets when you
stop, arrive, lose the voice connection, or take over with movement keys.
W/A/S/D and the arrow keys always allow manual takeover. Mouse movement takes
over voice-controlled looking. Obstacles still block movement.

Named destinations are the entrance, altar, temple, portico, inner chamber
(cella), east/north/west colonnades, and south gateway. Unreal chooses a walkable
route; these names do not authorize walking through walls or teleporting. The
inner-chamber exit, outside of the temple, temple steps, foot/top of the altar
stairs, open court and court below the entrance stairs are distinct targets.
“Out of this room” uses your current area's doorway; “outside” leaves the whole
temple for the court. Climbing the altar means using its stairs, not jumping onto
the sacrificial table.

Up to four actions can run sequentially. Arrival finishes one step before the
next begins. Stop, manual takeover, disconnection or a blocked path cancels the
remaining sequence. “Faster” changes an ongoing journey's pace without losing
its destination or remaining steps. At rest, “run faster” starts forward running.
Unclear references receive a short spoken clarification; blocked paths receive
spoken feedback. The model cannot invent rooms or coordinates, and Unreal rejects
stale plans after a stop, manual takeover or a newly started tour.

Desktop shortcuts and operating-system controls are
outside this in-world command set. The interface remains hidden by default.

The command regression fixture is `bot/tests/fixtures/movement_requests.json`.
`uv run evaluate_movement_planner.py` in `bot` explicitly exercises the configured
live model without moving Unreal or playing speech. The native automation test
`Lagina.Controls.MovementPlanner` checks actual doorway/stair navigation,
sequencing, speed updates, cancellation, collisions and the tour boundary.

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

In Lagina, **Esc** releases and shows the mouse pointer without closing the
world or disconnecting voice. Moving the released pointer does not turn the
camera. **Left-click inside the world** to hide/capture it and resume mouse-look.
Command–Tab can still switch to another Mac application.
Both the arrow keys and W/A/S/D take over from automatic following and restore
the normal walking speed, including when the guide is paused or speaking.

`UE_ROOT` overrides the engine location. `PIPECAT_CLIENT_CXX` can point to an
existing compatible SDK checkout for the production build. `BUILD_JOBS` controls
compilation concurrency, defaulting to six. The library build defaults match
UE 5.8.4's bundled curl 8.15.0 and OpenSSL 1.1.1t; check the engine's module rules
before changing `UE_CURL_DIR` or `UE_OPENSSL_DIR` for another engine release.
Generated libraries, content, intermediate files and caches are ignored by Git.

## Live voice

Create the ignored `bot/.env` from `bot/env.example` and fill in the required
OpenRouter, AssemblyAI and Jev credentials. The example selects OpenRouter for
both replies and voices, and AssemblyAI for streaming speech recognition. These
are hosted services; Unreal and Pipecat still run on the Mac.

```dotenv
OPENROUTER_API_KEY=your-openrouter-key
ASSEMBLYAI_API_KEY=your-assemblyai-key
JEV_API_KEY=your-typesafe-key
LLM_PROVIDER=openrouter
STT_PROVIDER=assemblyai
TTS_PROVIDER=openrouter
```

Keys belong only in `bot/.env`, never in `env.example`, Unreal assets, or Git.
Create/manage them in [OpenRouter](https://openrouter.ai/settings/keys),
[AssemblyAI](https://www.assemblyai.com/dashboard), and
[TypeSafe](https://console.typesafe.ai/keys). The OpenRouter key covers both model
calls and speech; direct OpenAI, Cartesia, Deepgram and Daily keys are not needed
for this selection. Each service needs API access/credit on its own account.

`OPENROUTER_MODEL` selects the reply model (currently `openai/gpt-6-luna`).
Luna runs with reasoning effort `none` to keep spoken replies responsive.
`OPENROUTER_TTS_MODEL` defaults to `x-ai/grok-voice-tts-1.0`;
`TTS_VOICE_MAYA=ara`, `TTS_VOICE_THEO=rex` and `TTS_VOICE_JUNO=eve` select
distinct Grok voices.
Voice names must match the speech model. The integration expects **24 kHz mono
signed 16-bit PCM**; models that only return MP3 need another audio adapter.
See [OpenRouter speech documentation](https://openrouter.ai/docs/guides/overview/multimodal/tts).
AssemblyAI uses `universal-3-6-pro` with its own turn detection. Optional provider
settings in `env.example` retain the original OpenAI/PhoneLLM, Cartesia and
Deepgram options. Explicit shell variables override `.env`.

After saving the keys, start the bot in a separate terminal:

```sh
cd bot
uv run bot.py -t websocket
```

Launch `bash run-mac.sh` without `-PipecatNoMicrophone`. Unreal Editor may ask
for macOS microphone permission. The Mac capture path enables Apple's native
echo cancellation and noise suppression for speaker use. This WebSocket
route does not require Daily or a remote GPU. Live API checks on 27 October 2026 verified GPT-6 Luna replies, all three Grok
voices, and AssemblyAI transcription of generated speech. Jev also connected and
routed the Unreal test message successfully. A microphone conversation with the
player remains a manual check after changes to audio processing.

### Speaker echo cancellation

`PipecatMicrophoneMac.mm` starts the native `PipecatMicrophone` helper, which uses
Apple's `AVAudioEngine` voice processing. It sends only the processed microphone
channel to the game as 16 kHz mono PCM. The game's level detection and the bot's
speech recognition therefore both receive cleaned audio. Automatic gain control
is disabled because the game already adapts its speech threshold; amplifying
quiet residual echo can otherwise trigger false interruptions.

The helper runs outside Unreal because loading Apple's VoiceProcessor into the
UE 5.8 editor process crashed in its global C++ memory deallocator on this Mac.
The `-ansimalloc` option did not resolve that conflict. No allocator override is
needed with the helper. Unreal's Mac pre-build step compiles and signs it locally;
its source and build script are under `Plugins/Pipecat/ThirdParty/MacMicrophone`
and `Plugins/Pipecat/ThirdParty/build-mac-microphone.sh`. It stops with the game.

The game log should contain `with Apple voice-processing echo cancellation`.
Startup failures are logged rather than silently falling back to raw microphone
audio. Capture follows changes to the default microphone and audio output. If
the helper exits or sends no audio for 10 seconds, capture restarts automatically
without disconnecting the conversation or resetting the tour. Failed restarts
retry with a delay of up to five seconds; the log reports `Mac audio reconnecting`
and then `Microphone started` when audio resumes. A named microphone preference
is retained across retries. The existing volume gate is a secondary aid, not
echo cancellation.

To check speakers, ask a nearby character a question, stay silent while they
answer, and check that their words do not appear as your transcript. Then speak
during their answer to check intentional interruption still works. This acoustic
test depends on the room, volume, and microphone; an enabled AEC flag alone does
not establish its effectiveness.

## Validation on 27 October 2026

- Apple M4 Pro, 48 GiB memory, macOS 26.7.1, Xcode 27.1.
- Microphone recovery: the native build passed. Terminating the owned capture
  helper restored processed PCM in 8.4 seconds; suspending it restored PCM in
  15.5 seconds, including the 10-second stall timeout. Both checks kept the same
  Unreal process alive, confirmed echo cancellation enabled, and removed the old
  helper. The resumed tour then reached the entrance and played its narration.
- Unreal 5.8.4 accepts the installed Xcode and macOS SDK.
- Apple's Metal Toolchain component is installed and `xcrun metal --version`
  runs successfully (compiler 32023.921).
- Native ARM64 editor modules compiled and linked successfully for both the
  game and Pipecat plugin.
- The native microphone helper compiled, and the running game confirmed active
  Apple voice processing on the MacBook Pro microphone, delivering 16 kHz mono
  PCM. Live spoken commands and NPC replies resumed. Speaker echo rejection and
  deliberate interruption still require the listening check described above.
- The template/material setup completed successfully. The house scene renders
  through Metal SM6, character background activities run, and a held W key moves
  the player. Captured mouse input still needs a manual check.
- Launching with the bot stopped now reports a connection warning and leaves
  the game running, instead of aborting on an SDK exception.
- The standalone Pipecat core and WebSocket SDK tests passed: **125 tests**.
- The Python 3.12 bot environment passes **148 tests**, including provider
  selection, PCM streaming, and AssemblyAI turn handling. Lint and type checks pass.

The standalone SDK check uses Homebrew OpenSSL and the macOS SDK's curl.
The game uses a separate build against Unreal's bundled libraries, targeting
macOS 14.0 to match this engine's deployment target. The plugin uses Apple's
voice-processing microphone helper on Mac and the SDK's current user-input callback while
retaining the older callback for SDK versions before 1.2. Two compiler findings
in the original scene were also fixed without changing their behavior.
The plugin catches Pipecat's exception base explicitly because Unreal's Mac
compilation produces a local `std::exception` type descriptor that does not
match the system libc++ hierarchy used by the SDK's errors. The unavailable-bot
launch exercised this error path successfully.

Mac-specific settings use Metal SM6, software Lumen and reduced shadow/fog
settings. Hardware ray tracing and MegaLights are disabled for this baseline.
A packaged standalone `.app` and distribution signing have not yet been validated.
The existing Windows workflow remains
in the [README](README.md).

Epic's [Mac development requirements](https://dev.epicgames.com/documentation/unreal-engine/macos-development-requirements-for-unreal-engine)
provide the vendor reference. The installed engine's SDK configuration and actual
build are the checks used for this machine's newer Xcode; the machine-wide Xcode
selection has not been changed.

Game logs on this Mac are written to `~/Library/Logs/PipecatRoom/PipecatRoom.log`;
editor commandlet logs are under `~/Library/Logs/Unreal Engine/PipecatRoomEditor/`.
