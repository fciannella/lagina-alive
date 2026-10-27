# Pipecat Room on our PC: build plan

A plan for getting **Pipecat Room** (the Unreal Engine house with Maya, Theo and
Juno) building and running on our Windows RTX PC. It comes from reading the
code in this repo on 2026-10-27, plus a few checks of the external pieces it
depends on. Where something is an estimate rather than a verified fact, it says
so.

**Bottom line:** this is a complete project, not something to build from
scratch. The work is installing a toolchain, running three build steps the
README already scripts, and getting API keys for four or five cloud services.
Expect about an afternoon if nothing goes wrong, and a day if something does.

> **Update 2026-10-27:** there is now a second plan for running the game in OCI and
> playing it from the Mac, with the LLM on OpenRouter: see [`CLOUD-PLAN.md`](CLOUD-PLAN.md).

---

## 1. What we are building

Two programs that talk to each other over localhost:

| Piece | Where | What it is |
|---|---|---|
| **The game** | `Source/`, `Plugins/Pipecat/`, `Config/` | An Unreal Engine 5.8 C++ project (about 18k lines). It builds the house procedurally when play begins, places three mannequin characters, captures your microphone, and plays each character's voice from where they stand. |
| **The Pipecat plugin** | `Plugins/Pipecat/` | A thin Unreal plugin around the Pipecat C++ client SDK. It starts the bot over HTTP, streams the mic, and receives one voice track per character over Daily (WebRTC) or a WebSocket. |
| **The bot** | `bot/` | A Python Pipecat pipeline. Speech to text with Deepgram Flux, a TypeSafe "Jev" classifier that decides who you addressed and how everyone reacts, one OpenAI LLM per character, one Cartesia TTS voice per character. |

All the heavy lifting (STT, LLM, TTS, classification) happens in the cloud. The
PC only renders the house and moves audio around. That is why the GPU is the
only demanding piece of hardware.

```
  Windows PC
  ┌─────────────────────────────┐        ┌──────────────────────────┐
  │ Unreal game (PipecatRoom)   │  mic   │ bot.py (uv / Pipecat)    │
  │  - Pipecat plugin           │───────▶│  - Deepgram Flux (STT)   │──▶ cloud
  │  - 3 voice tracks played    │◀───────│  - TypeSafe Jev (router) │──▶ cloud
  │    from each character      │ voices │  - OpenAI x3 (LLM)       │──▶ cloud
  │  - who is in earshot        │───────▶│  - Cartesia x3 (TTS)     │──▶ cloud
  └─────────────────────────────┘        └──────────────────────────┘
          http://localhost:7860/start  +  Daily room  or  WebSocket
```

---

## 2. Hardware checklist

- [ ] **Windows 10 or 11, x86_64.** The Pipecat plugin only allows Win64 and
      Linux. The DualSense controller code, the audio capture plugin and the
      DLSS hooks are all Windows-only paths. macOS is not a target (see §9).
- [ ] **An NVIDIA RTX GPU.** `Config/DefaultEngine.ini` turns on Lumen hardware
      ray tracing, MegaLights and virtual shadow maps, and targets DX12 Shader
      Model 6. Everything falls back to software tracing without RT hardware,
      but the project is tuned for RTX.
  - DLSS Super Resolution: any RTX card.
  - DLSS Frame Generation: RTX 40 or 50 series only. Optional.
- [ ] **RAM and disk** (estimate, not from the repo): 32 GB RAM is comfortable
      for the Unreal editor. Budget roughly 100 to 150 GB of disk for UE 5.8,
      Visual Studio, the derived data cache and the first shader compile.
- [ ] **A microphone.** Headphones are strongly recommended. Without them the
      game gates the mic so the characters' voices are not fed back to the
      bot, but it is still a worse experience.
- [ ] Optional: an Xbox or DualSense controller. Keyboard and mouse work fine.

---

## 3. Software to install

In roughly the order you need them.

| # | Software | Version / notes | Why |
|---|---|---|---|
| 1 | **Visual Studio 2022** (Community or Build Tools) | Workloads: *Desktop development with C++*, *C++ CMake tools for Windows*, *.NET Framework 4.8 SDK*. The build script also needs `ninja.exe` and `git.exe` on the path; VS's CMake component ships Ninja. | Compiles the C++ client and the Unreal project. |
| 2 | **Git for Windows** | Any recent | Cloning this repo and the client SDK. Note `.gitattributes` forces LF on `*.sh` for WSL. |
| 3 | **Epic Games Launcher → Unreal Engine 5.8** | 5.8.x. Released June 2026; Epic says it is the last 5.x release before UE 6. The project's `Target.cs` files pin `Unreal5_8` include order and `BuildSettingsVersion.V7`, so 5.7 or older will not build it. | The engine. |
| 4 | **Pipecat C++ client SDK source** | `git clone https://github.com/pipecat-ai/pipecat-client-cxx` (public, actively pushed as of 2026-10-19) | Built by `build-windows.ps1` into the plugin's `ThirdParty/Win64`. |
| 5 | **uv** | Any recent. It will download Python 3.12 itself (the bot requires `>=3.12`). | Runs the bot and its tests. |
| 6 | **WSL 2 + Ubuntu** | `wsl --install` | **Only for the Daily transport.** `daily-python` 0.33.0 ships wheels for macOS and manylinux only, no Windows wheel (verified in `bot/uv.lock`). The WebSocket transport does not need it. |
| 7 | **NVIDIA DLSS 4.5 plugin for UE 5.8** | Optional. From the NVIDIA Developer DLSS download page. Unzip `DLSS` and `Streamline*` into `Plugins/`. | Sharper upscaling and Frame Generation. Without it the game uses Unreal's TSR, which is fine. See §7 for the availability caveat. |

The Daily Core SDK (version 0.23.0, Windows x86_64 zip) is downloaded
automatically by `build-windows.ps1` from Daily's GitHub releases. That release
and asset exist; nothing to do by hand.

---

## 4. Accounts and API keys

All pay-as-you-go cloud services. The bot reads them from `bot/.env` (copy
`bot/env.example`). It fails fast at startup if a required one is missing.

| Env var | Service | Used for | Required? |
|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI | The three characters' LLM. Default model `gpt-4.1-mini`; `OPENAI_MODEL` overrides. | Yes, unless using the PhoneLLM route below |
| `CARTESIA_API_KEY` | Cartesia | Text to speech, one voice per character (voice IDs in `bot/characters.json`). | Yes |
| `DEEPGRAM_API_KEY` | Deepgram | Speech to text with the Flux model, which also decides when your turn ends. | Yes |
| `JEV_API_KEY` | TypeSafe | The Jev classifier (`jev-1.13.0`): who you are talking to, whether you asked someone to move or do something, moods, gestures, how long the characters keep talking. Pipecat's docs call the same key `TYPESAFE_API_KEY`; this bot reads `JEV_API_KEY`. Create it in the TypeSafe console. | Yes for the real experience. If Jev is unreachable the bot logs a warning and falls back to simpler routing, so a missing key is not fatal for a smoke test. |
| `DAILY_API_KEY` | Daily | The runner creates a Daily room for the game and bot to meet in. | Only with `-t daily` |

**Alternative LLM.** Setting `PHONELLM_API_KEY`, `PHONELLM_BASE_URL` and
`LLM_MODEL` together switches every character to any OpenAI-compatible
endpoint (the bot calls it "PhoneLLM"; it runs at temperature 0 with a
repetition penalty). This could be a local vLLM or NIM. Caveat from the code:
`bot/services.py` sends vLLM-style `extra_body` fields (`chat_template_kwargs`
with `enable_thinking`, and `repetition_penalty`), so a server that rejects
unknown fields will not work without a small code change.

- [ ] OpenAI key
- [ ] Cartesia key
- [ ] Deepgram key
- [ ] TypeSafe (Jev) key
- [ ] Daily key (skip if starting with WebSocket)

---

## 5. Build and run, step by step

Everything below is in PowerShell on the PC unless noted. The commands are the
README's, with the reasoning added.

### Phase 0: get the code onto the PC

```powershell
git clone <this repo's URL> C:\src\lagina-alive
cd C:\src\lagina-alive
git clone https://github.com/pipecat-ai/pipecat-client-cxx C:\src\pipecat-client-cxx
```

Set the two environment variables every script expects. Put them in your
PowerShell profile so they survive new terminals:

```powershell
$env:UE_ROOT = "C:\Program Files\Epic Games\UE_5.8"
$env:PIPECAT_CLIENT_CXX = "C:\src\pipecat-client-cxx"
```

### Phase 1: build the Pipecat C++ client (about 10 min, estimate)

```powershell
.\Plugins\Pipecat\ThirdParty\build-windows.ps1
```

What it does: finds Visual Studio with `vswhere`, builds the client plus its
Daily and WebSocket transports with CMake and Ninja against Unreal's own
libcurl and OpenSSL, downloads the Daily Core SDK once, and installs
everything into `Plugins\Pipecat\ThirdParty\Win64` (gitignored). Success looks
like a list of `.lib` files printed at the end.

If PowerShell refuses to run scripts, use `build-windows.bat`, which bypasses
the execution policy.

### Phase 2: build the game (10 to 30 min, estimate)

```powershell
& "$env:UE_ROOT\Engine\Build\BatchFiles\Build.bat" PipecatRoomEditor Win64 Development -Project="$PWD\PipecatRoom.uproject"
```

This compiles the `PipecatRoom` module and the plugin. The project's
`.uproject` has an empty `EngineAssociation`, which is why the build is run
through the engine's `Build.bat` rather than by double-clicking the project.

### Phase 3: content and materials (a few minutes)

```powershell
.\setup.ps1
```

The repo ships almost no `Content/` (it is gitignored, apart from the splash
screens and the Pipecat logo video). `setup.ps1` copies Unreal's Third Person
template (the player character, the mannequins, their animations, the input
setup) out of the engine install, then runs `Scripts/create_content.py` inside
the headless editor to create the two materials the game uses. It refuses to
run until Phase 2 has produced `Binaries\Win64\UnrealEditor-PipecatRoom.dll`.

### Phase 4: the bot

```powershell
cd bot
copy env.example .env     # then paste the keys from §4
uv run ruff check . ; uv run pyright ; uv run pytest -q
```

The tests need no API keys and are a good check that the Python environment is
healthy before involving the game.

### Phase 5: first run, WebSocket transport (no WSL, no Daily)

Terminal 1, in `bot\`:

```powershell
uv run bot.py -t websocket
```

Terminal 2, in the repo root:

```powershell
& "$env:UE_ROOT\Engine\Binaries\Win64\UnrealEditor.exe" "$PWD\PipecatRoom.uproject" -game -PipecatTransport=websocket
```

The first launch compiles shaders for Lumen, MegaLights and SM6 and will be
slow (tens of minutes is normal, estimate). Subsequent launches are fast.

Useful flags while debugging:

- `-PipecatNoMicrophone -PipecatSay="Hello?"`: test the whole chain without a mic.
- `-PipecatMicrophone=Yeti`: pick a mic by part of its name.
- `-PipecatStartUrl=http://localhost:7860/start`: if the bot runs elsewhere.
- Set `bDebugMessages=True` in `Config/DefaultGame.ini` to see connection state on screen.

### Phase 6: Daily transport (the README's default)

Once WebSocket works, switch to Daily for the per-character WebRTC audio
tracks. This needs WSL because `daily-python` has no Windows wheel.

```powershell
wsl --install            # once, then reboot
cd bot
wsl bash ./run-wsl.sh    # installs uv inside WSL on first run, then starts the bot on 0.0.0.0:7860
```

Then start the game without the transport flag (the config default is
`Transport=daily`). WSL forwards port 7860 to Windows automatically.

### Phase 7 (optional): DLSS

Download NVIDIA's DLSS plugin for UE 5.8, unzip `DLSS` and `Streamline*` into
`Plugins\`, and rebuild (Phase 2). `PipecatRoom.Build.cs` detects the folders
and defines `WITH_DLSS` and `WITH_DLSS_FRAME_GENERATION` accordingly. The game
then renders at a fixed DLSS resolution instead of dynamic resolution, and
turns on Frame Generation and Reflex where the GPU supports them.

---

## 6. Verification checklist

- [ ] `build-windows.ps1` ends with a list of `.lib` files and `Win64\bin\daily_core.dll` exists.
- [ ] `Build.bat` finishes with no errors and `Binaries\Win64\UnrealEditor-PipecatRoom.dll` exists.
- [ ] `setup.ps1` reports the template copy and the materials in `Content\Room`.
- [ ] `uv run pytest -q` passes in `bot\`.
- [ ] Bot log shows `Session: Maya, Theo, Juno on gpt-4.1-mini, Jev jev-1.13.0` when the game connects.
- [ ] The game shows the Pipecat logo, then the house, and the three characters wave.
- [ ] Say "hello" near a character and they answer in their own voice from their position.
- [ ] Walk away: a character out of range no longer hears you (the bot log shows the earshot updates).
- [ ] `-PipecatNoMicrophone -PipecatSay="Hello?"` works, to separate mic problems from pipeline problems.

---

## 7. Known gotchas and risks (from reading the code)

1. **Unreal version is strict.** The targets pin UE 5.8 APIs. Do not try 5.7.
2. **Daily on Windows needs WSL.** Confirmed: `daily-python` wheels exist only
   for macOS and Linux. Start with WebSocket to keep the first run simple.
3. **DLSS plugin for UE 5.8 is uncertain.** An NVIDIA forum thread mentions a
   DLSS 4.5 plugin 8.7.2 for 5.8 on the download page, but NVIDIA's own
   plugin archive post only lists builds up to UE 5.7, and people using a
   community patch report Frame Generation crashes on 5.8. Treat DLSS as a
   nice-to-have for after everything else works.
4. **`setup.ps1` must run after the build**, not before. It checks for the DLL.
5. **Content is copied from the engine, so the engine install must include
   the templates** (the launcher's default install does).
6. **The TypeSafe key is the unusual one.** Make sure we can get an account
   before relying on the full experience. The bot degrades without it.
7. **Visual Studio must have Ninja and CMake on the path**, or run the build
   from a "Developer PowerShell for VS 2022". The script does try to set that
   up itself via `vcvars64.bat`.
8. **Mic gating.** With `bGateMicrophone=True` (the default) the bot only
   hears you while the game thinks you are speaking, based on `SpeechMinDb=-46`.
   A very quiet mic may need that threshold lowered in `Config/DefaultGame.ini`.
9. **Logs.** The bot writes `bot/logs/bot.log` (gitignored). Set
   `BOT_LOG_LEVEL=DEBUG` in `.env` to include what was said. The game logs to
   `Saved/Logs/PipecatRoom.log`.

---

## 8. Time and cost (estimates)

| Item | Estimate |
|---|---|
| Installing VS 2022 + UE 5.8 | 1 to 2 hours, mostly downloads |
| Phases 1 to 4 | 30 to 60 minutes |
| First shader compile on first launch | 20 to 60 minutes |
| Getting the five API keys | 30 minutes if accounts already exist |
| Total, happy path | an afternoon |

Running cost is pay-as-you-go on four services. A conversation uses a few
minutes of STT and TTS, a few thousand LLM tokens per character turn on a small
model, and a handful of classifier calls per turn. Small per session; worth
setting spend limits on each account anyway.

---

## 9. What about the Mac?

The Mac this plan was written on (Apple Silicon, macOS 26.7) **can run the bot
but not the game**:

- Bot: yes. `uv` 0.9.14 is installed, `daily-python` has macOS arm64 wheels,
  and uv will fetch Python 3.12 (the system Python is 3.9). The test suite can
  run here today.
- Game: no. The plugin's `PlatformAllowList` is Linux and Win64 only, the
  `Build.cs` has no macOS third-party path, the audio capture plugin is
  restricted to Win64, and the DualSense and DLSS code are Windows-only.
  Porting would mean building the C++ client for macOS (the Daily Core SDK
  does ship a macos-arm64 zip), adding Mac to the allow lists, choosing a mic
  capture path, and dropping the RT-dependent rendering settings. A few days
  of work, not a config change.

A Linux box with an RTX card is a middle option: the plugin supports Linux over
WebSocket with SDL mic capture and there is a `build-linux.sh`, but the README
only documents Windows and the DLSS path is Windows-only.

---

## 10. Open decisions

- [ ] Which PC, and does it have an RTX 40/50 card (Frame Generation) or older RTX (Super Resolution only)?
- [ ] WebSocket first, then Daily? (Recommended: yes.)
- [ ] Who owns the TypeSafe, Cartesia, Deepgram and OpenAI accounts, and are there spend limits?
- [ ] Do we want to try a local or NIM-hosted LLM through the PhoneLLM variables after the OpenAI path works?
- [ ] DLSS: wait for an official UE 5.8 plugin, or skip?

---

## References

- Project README: [`README.md`](README.md)
- Pipecat Jev classifier docs: https://docs.pipecat.ai/api-reference/server/classifiers/jev
- Pipecat C++ client: https://github.com/pipecat-ai/pipecat-client-cxx
- Daily Core SDK releases: https://github.com/daily-co/daily-core-sdk/releases
- UE 5.8 release coverage: https://wnhub.io/news/engines/item-51157
- NVIDIA DLSS Unreal plugin archive thread: https://forums.developer.nvidia.com/t/nvidia-dlss-unreal-engine-plugin-archive/377564
- NVIDIA forum thread on the UE 5.8 DLSS plugin: https://forums.developer.nvidia.com/t/official-dlss-5-neural-rendering-plugin-access-for-unreal-engine-5-8-2/382731
