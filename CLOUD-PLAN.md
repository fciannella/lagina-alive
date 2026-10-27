# Playing Pipecat Room from a Mac: run the game in OCI

A plan for playing **Pipecat Room** without a Windows gaming PC. The game
renders on a GPU machine in Oracle Cloud (OCI), the picture and sound stream
to the Mac, and the Mac's microphone goes back the other way. The LLM comes
from OpenRouter, so no GPU cluster is needed for inference. The GPU does one
thing: render the house.

This complements [`PLAN.md`](PLAN.md), which covers building on a local
Windows PC. Written 2026-10-27 from the code in this repo and a few checks of
the external pieces. Estimates are marked as such.

---

## 1. The decision in one page

**What has to be remote.** The game needs an NVIDIA GPU with ray tracing
hardware and a Windows or Linux OS. The Mac has neither. Everything else (the
bot, the speech services, the LLM) was never tied to the PC.

**What has to reach the Mac.** Three streams: the rendered picture, the
characters' voices, and your microphone going the other way. Picture and sound
are solved by any game streamer. **The microphone is the only hard part**,
because the game reads a local recording device on the machine it runs on.

**Two routes:**

| | Route A: Windows VM + Parsec | Route B: Linux node + Pixel Streaming |
|---|---|---|
| OCI shape | VM.GPU.A10.1 with Windows Server | A10 or L40S node, Linux |
| Code changes | None | One new microphone backend in the plugin (about a day, estimate) |
| Mac client | Parsec app | A browser tab |
| Mic path | Parsec's mic passthrough creates a virtual mic on the host | Pixel Streaming carries the browser mic over WebRTC into the game |
| Fits a temporary Kubernetes cluster | No | Yes, containerized |
| Setup pain | Windows Server admin, headless display and audio devices | UE Linux binaries, signalling server, one C++ file |
| Works later on the Windows PC too | n/a | Yes, the same backend replaces Parsec there |

**Recommendation.** If the temporary clusters are Linux, take **Route B** and
pay for the microphone backend once. If you can get a Windows A10 VM and want
zero code, **Route A** gets you playing sooner. Both end with the same bot
configuration and the same cloud keys.

---

## 2. Architecture

```
  Mac (browser or Parsec)                 OCI GPU node (A10 / L40S)
  ┌────────────────────┐   video+audio    ┌──────────────────────────────┐
  │ picture, sound     │◀────────────────│ Unreal game (PipecatRoom)    │
  │ mic, keys, mouse   │────────────────▶│  - renders the house          │
  └────────────────────┘   WebRTC         │  - plays voices spatially     │
                                          │  - mic from the stream        │
                                          │         │ localhost WebSocket  │
                                          │         ▼                      │
                                          │ bot.py (uv, Linux native)     │──▶ Deepgram Flux (STT)
                                          │  one process, no WSL          │──▶ TypeSafe Jev (router)
                                          │                               │──▶ OpenRouter (LLM x3)
                                          └──────────────────────────────┘──▶ Cartesia (TTS x3)
```

- Game and bot share one host and talk over a localhost WebSocket. No Daily
  account, no WSL, no cross-host audio.
- The bot is CPU-only and small. It orchestrates cloud services.
- Only the GPU node is OCI. The speech and language services stay as SaaS.

---

## 3. The GPU: which OCI shape

The game turns on Lumen hardware ray tracing, MegaLights and virtual shadow
maps, and the stream needs a hardware video encoder. That makes the card
choice simple:

| Card | RT cores | NVENC encoder | Verdict |
|---|---|---|---|
| **A10** (VM.GPU.A10.1 / .2, BM.GPU.A10.4) | Yes | Yes | Right tool. Windows is supported on the VM shapes only. |
| **L40S** | Yes | Yes | Right tool, faster, supports Frame Generation if DLSS is ever added. Linux. |
| A100 / H100 | No | No | The game still runs, with software Lumen and software video encoding. Wrong tool. |

Notes from Oracle's docs:

- Windows Server is supported on **VM.GPU.A10.1 and A10.2**, not on the bare
  metal A10 shape.
- The A10 shapes do not appear in the console until the tenancy has a
  **GPU.A10 service limit above zero**. Request an increase if it is zero.
- Start from a **standard OS image and install the NVIDIA driver yourself**.
  Oracle's guide says the GPU-enabled images ship a driver that does not
  suit RTX workstation use.

Expect DLSS Super Resolution to work on an A10 if the Windows plugin is
installed (unverified), Frame Generation never (it needs Ada), and HDR off in
any remote session. Cap the game at 60 fps or lower for the stream
(`FrameRateLimit` in `Config/DefaultGame.ini`).

---

## 4. The LLM: OpenRouter instead of OpenAI

The bot's "PhoneLLM" settings are really "any OpenAI-compatible endpoint".
Setting all three switches every character to it:

```
PHONELLM_API_KEY=<OpenRouter key>
PHONELLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openai/gpt-4.1-mini        # or any OpenRouter model id
```

What the bot then sends, and what to watch for:

- **Temperature 0 and `repetition_penalty` 1.05.** OpenRouter documents
  `repetition_penalty` as a supported parameter. `LLM_REPETITION_PENALTY=1.0`
  in `.env` turns it off.
- **`chat_template_kwargs` with `enable_thinking`.** A vLLM-specific field. I
  could not confirm whether OpenRouter ignores it or rejects it. Test with the
  real key before anything else; if it complains, drop that field from
  `extra_body()` in `bot/services.py`. Two lines.
- **Persona quality.** The temperature and penalty were tuned for one
  specific model. Expect to try two or three OpenRouter models and perhaps
  touch the prompts in `bot/prompts/`.

The plain `OPENAI_API_KEY` path also still works if you would rather pay
OpenAI directly. It is the default and needs no base URL.

---

## 5. Route B in detail: Linux node + Pixel Streaming

### 5.1 Why this is a real path

The README says Windows, but the repo carries a complete Linux path:

- The plugin's platform allow list is Linux and Win64.
- `Plugins/Pipecat/ThirdParty/build-linux.sh` and `unreal-linux.cmake` build
  the Pipecat client with Unreal's own bundled clang and sysroot.
- `PipecatMicrophoneSDL.cpp` captures the mic with SDL3 on Linux, where
  Unreal's audio capture has no backend.
- `Config/DefaultEngine.ini` targets Vulkan Shader Model 6 on Linux.
- The logo ships as WebM for Linux, since Unreal cannot play MP4 there.

What Linux does not have: the Daily transport (WebSocket only), DLSS, the
DualSense controller, and the `setup.ps1` script. None of them matter here.

### 5.2 Node preparation

- Ubuntu 22.04 or 24.04 on an A10 or L40S shape, or a GPU node pool in the
  temporary cluster.
- NVIDIA driver with Vulkan and NVENC (`libnvidia-encode`). Check with
  `nvidia-smi` and `vulkaninfo --summary`.
- For containers: the NVIDIA container toolkit, and the container run with
  `NVIDIA_DRIVER_CAPABILITIES=all` so graphics and video encoding are exposed,
  not just compute.
- Open ports: the signalling server's HTTP(S) port for the browser, plus
  STUN/TURN if the browser cannot reach the node directly (see 5.7).
- A microphone-free, display-free machine is fine: Pixel Streaming renders
  offscreen with Vulkan and needs no X server.

### 5.3 Unreal Engine 5.8 for Linux

There is no Epic Games Launcher on Linux. Download the prebuilt Linux engine
from Epic's Linux page (requires an Epic account linked to GitHub). It is
large (tens of GB, estimate). Unpack it, for example to `/opt/UE_5.8`.

Two things to confirm after unpacking, because the build scripts depend on
them:

- `Templates/TP_ThirdPersonBP` and `Templates/TemplateResources/High/` exist.
  The content setup copies from them.
- `Engine/Extras/ThirdPartyNotUE/SDKs/HostLinux/Linux_x64/*/x86_64-unknown-linux-gnu`
  exists. `unreal-linux.cmake` points at it. If the prebuilt download lacks
  the toolchain, install Epic's Linux toolchain tarball to that path.

### 5.4 Build

```bash
export UE_ROOT=/opt/UE_5.8
export PIPECAT_CLIENT_CXX=/opt/src/pipecat-client-cxx
git clone https://github.com/pipecat-ai/pipecat-client-cxx "$PIPECAT_CLIENT_CXX"
cd /opt/src/lagina-alive

# 1. The Pipecat client and its WebSocket transport, with Unreal's toolchain.
./Plugins/Pipecat/ThirdParty/build-linux.sh

# 2. The game.
"$UE_ROOT/Engine/Build/BatchFiles/Linux/Build.sh" PipecatRoomEditor Linux Development \
    -Project="$PWD/PipecatRoom.uproject"
```

`build-linux.sh` needs `cmake`, `ninja` and `git` on the host; the compiler
comes from the engine. It installs into `Plugins/Pipecat/ThirdParty/Linux`.

### 5.5 Content, by hand

This is what `setup.ps1` does on Windows. There is no Linux script, so:

```bash
mkdir -p Content
cp -R "$UE_ROOT/Templates/TP_ThirdPersonBP/Content/." Content/
for pack in LevelPrototyping Characters Input; do
    mkdir -p "Content/$pack"
    cp -R "$UE_ROOT/Templates/TemplateResources/High/$pack/Content/." "Content/$pack/"
done
chmod -R u+w Content

"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PWD/PipecatRoom.uproject" \
    -run=pythonscript -script="$PWD/Scripts/create_content.py" \
    -unattended -nosplash -nullrhi
```

Success is `Content/Room/M_Flat` and `Content/Room/M_Ring` existing. The log
is in `Saved/Logs/PipecatRoom.log`.

### 5.6 The code change: a Pixel Streaming microphone backend

This is the one piece of new code. The plugin already hides the microphone
behind a small interface in
`Plugins/Pipecat/Source/Pipecat/Private/PipecatMicrophone.h`:

```cpp
class IPipecatMicrophoneCapture
{
public:
    using FOnAudio = TFunction<void(const int16* Frames, int32 NumFrames)>;
    // Starts capturing at SampleRate (16 kHz mono, 16-bit) and calls OnAudio
    // on the capture's thread, or returns null if it can't.
    static TUniquePtr<IPipecatMicrophoneCapture> Start(int32 SampleRate, FOnAudio OnAudio, const FString& Device);
    virtual ~IPipecatMicrophoneCapture() = default;
};
```

Two backends implement it today: SDL (Linux) and Unreal's audio capture
(everywhere else). The new one:

1. **Register as an audio consumer** on Pixel Streaming's audio sink for the
   connected player. Pixel Streaming delivers the browser's microphone as raw
   PCM to consumers (typically 48 kHz, stereo). In UE 5.8 this is the Pixel
   Streaming 2 plugin; look for the audio sink and audio consumer interfaces
   in its `Public/` headers. The exact names differ between Pixel Streaming
   and Pixel Streaming 2, so confirm them in the engine source rather than
   from memory.
2. **Downmix to mono and resample to the requested rate** (16 kHz). Unreal's
   `Audio::FResampler` or a simple linear resampler is enough for speech.
3. **Call `OnAudio` with 16-bit frames**, in chunks. `FPipecatMicrophone`
   already re-chunks to 10 ms and computes level and waveform, so the backend
   only has to deliver samples.
4. **Select it by device name.** `Start` receives `Device`; treat a value like
   `pixelstreaming` as "use the stream". Then the game is launched with
   `-PipecatMicrophone=pixelstreaming` and nothing else changes.
5. **Build rules.** In `Pipecat.Build.cs`, add the Pixel Streaming module as a
   private dependency when the plugin is enabled, guarded by a define so the
   plugin still builds without it. Enable the Pixel Streaming plugin in
   `PipecatRoom.uproject`.

Everything downstream (gating, the voice ring, the earshot logic) works on
the delivered PCM and needs no change. Estimate: a day for someone who knows
Unreal, including a test with the browser's `useMic` option.

### 5.7 Running it

Terminal 1, the bot (Linux native, no WSL):

```bash
cd bot
cp env.example .env     # OpenRouter (§4), Cartesia, Deepgram, TypeSafe keys
uv run pytest -q         # sanity check, no keys needed
uv run bot.py -t websocket
```

Terminal 2, Epic's signalling server. It is a small Node app from Epic's
pixel-streaming-infrastructure repository; it serves the web frontend to the
browser and brokers the WebRTC connection. Run it on the same node, with its
default port for the game (8888) and a public HTTP(S) port for the browser.

Terminal 3, the game, offscreen:

```bash
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor" "$PWD/PipecatRoom.uproject" -game \
    -RenderOffscreen -AudioMixer -ForceRes -ResX=1920 -ResY=1080 \
    -PixelStreamingURL=ws://127.0.0.1:8888 \
    -PipecatTransport=websocket -PipecatMicrophone=pixelstreaming
```

Flag names for Pixel Streaming change between engine versions; check the 5.8
Pixel Streaming docs if the game does not connect to the signalling server.

On the Mac: open the signalling server's URL in Chrome or Safari, allow the
microphone, click to start the stream. The frontend's microphone option must
be on (`useMic`), or the game hears nothing.

**Networking.** WebRTC wants a direct path from the browser to the node. With
a public IP on the node and the UDP port range open in the security list,
STUN is enough. Behind stricter NAT you need a TURN server; Epic's
infrastructure repo includes a coturn setup script.

### 5.8 Containerizing for the temporary cluster

Pixel Streaming in Docker on Linux is a well-trodden pattern. The outline:

- One image with the built game (`Binaries/`, `Content/`, `Config/`,
  `Plugins/Pipecat/ThirdParty/Linux`), the bot and its uv environment, and
  the signalling server. Build it once, push it to the registry, and the
  temporary cluster pulls it ready to play.
- Run with a GPU request and `NVIDIA_DRIVER_CAPABILITIES=all`.
- A Service of type LoadBalancer for the signalling server's browser port,
  and UDP exposure for WebRTC (a host-network pod is the simplest way to get
  the UDP range through).
- Secrets for the four API keys, mounted as the bot's environment.
- One pod per player. The bot already treats each game connection as one
  session.

### 5.9 Verification

- [ ] `build-linux.sh` ends with a list of `.a` files.
- [ ] `Build.sh` finishes and `Binaries/Linux/UnrealEditor-PipecatRoom.so` exists.
- [ ] `Content/Room/M_Flat` and `M_Ring` exist after the content step.
- [ ] `uv run pytest -q` passes.
- [ ] Game log shows `Connecting to the bot at http://localhost:7860/start` and the bot logs `Session: the game connected`.
- [ ] The browser shows the Pipecat logo, then the house.
- [ ] Browser mic allowed; the game's microphone level responds when you speak (set `bDebugMessages=True` in `Config/DefaultGame.ini` to see it).
- [ ] Say "hello" near a character; they answer in their own voice, positioned left or right as you turn.
- [ ] `-PipecatNoMicrophone -PipecatSay="Hello?"` works, to separate mic problems from pipeline problems.

---

## 6. Route A in detail: Windows VM + Parsec

No code changes. Everything in [`PLAN.md`](PLAN.md) applies, done on the VM
instead of a local PC, plus the remote-play layer.

### 6.1 The VM

- **Shape:** VM.GPU.A10.1, Windows Server image (standard, not GPU-enabled).
- Install the NVIDIA driver, Visual Studio 2022 with the three workloads,
  Unreal Engine 5.8 via the Epic Games Launcher, Git, uv.
- Open the Parsec ports in the security list (Parsec documents them). RDP for
  initial setup.
- **Windows Audio service:** disabled by default on Windows Server. Enable it
  and set it to automatic, or the game has no audio device at all.

### 6.2 Remote play with microphone

Parsec added client-to-host **microphone passthrough** in release 150-90:

- Host (the VM): Parsec with its **Virtual USB driver 0.2.5.0** or newer.
  Set the host's Microphone option to **Persistent**, so the virtual mic is
  not added and removed on every connect.
- Client (the Mac): enable microphone passthrough under Experimental
  settings and pick the Mac's mic.
- Both ends must be signed in to the **same Parsec account** (Teams
  customers are exempt).
- The VM has no monitor and no sound card. Parsec's cloud host setup provides
  a virtual display and virtual audio output; confirm both appear in Windows
  before launching the game, or the GPU has nothing to render to.

Fallback if Parsec gives trouble: Microsoft's Windows App over RDP also
redirects the Mac mic (Devices & Audio, Microphone), with the server policy
"Allow audio recording redirection" enabled. Expect worse frame pacing.

### 6.3 Build and run

Follow `PLAN.md` phases 0 to 5 on the VM. Then launch with the Parsec mic
selected by name (check the game log for the device list, "Microphone 0:
..."):

```powershell
& "$env:UE_ROOT\Engine\Binaries\Win64\UnrealEditor.exe" "$PWD\PipecatRoom.uproject" -game `
    -PipecatTransport=websocket -PipecatMicrophone=Parsec
```

The bot runs on the same VM with `uv run bot.py -t websocket`. No WSL.

### 6.4 Keep the VM

Installing Visual Studio and UE 5.8 takes a couple of hours. After the first
successful run, create a **custom image** from the boot volume. Later
spin-ups come back ready to play.

---

## 7. What stays the same either way

| Piece | Where | Notes |
|---|---|---|
| Deepgram Flux | cloud | STT and turn detection. The design leans on Flux ending turns; swapping it is real work. |
| Cartesia | cloud | Three voices. |
| TypeSafe Jev | cloud | Who you addressed, moods, gestures. No self-hosted equivalent; the bot degrades without it. |
| LLM | OpenRouter (§4) or OpenAI | Swappable with environment variables only. |
| Daily | not needed | Game and bot share a host over WebSocket. |

Keys needed: OpenRouter (or OpenAI), Cartesia, Deepgram, TypeSafe. Four.

---

## 8. Latency and cost

**Latency (estimates).** A game stream from an OCI region near you adds a few
tens of milliseconds each way. Your voice then takes the same hop to the
node, then the bot's normal round trip through Deepgram, Jev, the LLM and
Cartesia. The conversation will feel slightly slower than on a local PC, and
fine for a demo. Pick the OCI region closest to where you sit.

**Cost.** GPU shapes bill by the hour while running. Shut the node down
between sessions and keep the work in a custom image (Route A) or a container
image (Route B). The cloud services bill per use and stay small per
conversation; set spend limits on each account.

---

## 9. Risks and unknowns

1. **Pixel Streaming audio API names in UE 5.8.** The microphone backend
   design is sound, but the exact interfaces must be read from the 5.8 engine
   source. Budget half a day for that discovery inside the one-day estimate.
2. **`chat_template_kwargs` on OpenRouter.** Unconfirmed whether it is
   ignored. One test call settles it.
3. **UE Linux binaries and the bundled toolchain.** Confirm the templates and
   the clang sysroot are present after unpacking (§5.3).
4. **OCI service limits.** GPU.A10 limits are often zero in a fresh tenancy.
   Request early.
5. **Headless Windows (Route A).** Virtual display and audio devices on a
   monitor-less Windows Server VM are the step most likely to eat an hour.
6. **Lumen hardware ray tracing on Linux Vulkan** works on recent NVIDIA
   drivers; an old driver on the node would silently fall back to software
   Lumen. Check the game log for the ray tracing line.
7. **WebRTC through OCI networking.** If the browser cannot reach the node
   directly, set up TURN (§5.7) before concluding the game is at fault.

---

## 10. Next steps

- [ ] Decide Route A or B (default: B if the clusters are Linux).
- [ ] Confirm the tenancy's GPU.A10 (or L40S) service limit and the OCI region.
- [ ] Get the four keys: OpenRouter, Cartesia, Deepgram, TypeSafe.
- [ ] Test OpenRouter with the bot locally on the Mac first: `uv run bot.py -t websocket` plus a one-line chat-completions call with the same `extra_body`. The bot runs on the Mac today; only the game does not.
- [ ] Route B: write the Pixel Streaming microphone backend; test it with the browser's `useMic` option.
- [ ] Build on the node, run the verification list in §5.9 or §6.
- [ ] Snapshot the result (custom image or container image).

---

## References

- Local PC plan: [`PLAN.md`](PLAN.md). Project README: [`README.md`](README.md).
- Oracle: deploying NVIDIA RTX on OCI (A10 shapes, Windows on VM shapes, driver and service-limit notes): https://docs.oracle.com/en/learn/deploy-nvidia-rtx-oci/index.html
- Oracle blog: graphics rendering with A10 shapes: https://blogs.oracle.com/cloud-infrastructure/post/graphics-rendering-nvidia-a10-gpu-oci
- Parsec: microphone passthrough announcement: https://parsec.app/blog/now-available-microphone-passthrough
- Parsec: use your microphone: https://support.parsec.app/hc/en-us/articles/19807988826253-Use-your-Microphone-with-Parsec
- Moonlight/Sunshine mic passthrough status (patched builds only; Linux host unsupported): https://github.com/ClassicOldSong/Apollo/pull/1428 and https://github.com/JimothySnicket/moonlight-mic/releases
- Pixel Streaming microphone notes (third-party host docs): https://docs.eagle3dstreaming.com/wiki/integration-of-mic-in-a-project-using-convai
- OpenRouter parameters (`repetition_penalty`): https://openrouter.ai/openrouter/auto/llms.txt
- Pipecat C++ client: https://github.com/pipecat-ai/pipecat-client-cxx
