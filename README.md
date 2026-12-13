# Lagina Alive

Explore a first reconstruction of the ancient Sanctuary of Hecate at Lagina,
running natively on Apple Silicon. The standing temple, altar, entrance and four
colonnades are built from the published excavation plan and architectural references,
with the user's site photographs informing the details.

See the [reconstruction guide and working plan](docs/lagina/RECONSTRUCTION.md)
for sources, assumptions, launch instructions and voice commands. This is an early
architectural study; detailed sculpture, terrain and ancient finishes remain provisional.

## Walkthrough

The [9-minute guided tour](https://github.com/fciannella/lagina-alive/releases/latest)
follows Thaleia through all nine stops. The video shows the full artwork.

## Run from source

This release includes the runtime-generated sanctuary, the guide, and the Linux
and browser deployment code. The local build uses procedural scenery and Unreal
template characters. Follow the [Mac setup](MAC-SETUP.md) or
[Linux build instructions](deploy/linux/README.md) with your own Unreal installation.
Use `-LaginaNoVoice` to explore with keyboard and mouse alone.

Start `uv run tour.py -t websocket --host localhost --port 7861` from `bot`,
then `./run-lagina.sh` from the repository root. The guide's default setup uses
`OPENROUTER_API_KEY` in `bot/.env`. Use `LAGINA_STT_PROVIDER` and
`LAGINA_TTS_PROVIDER` to [choose the speech services independently](docs/lagina/GUIDED-TOUR.md#speech-providers).
Replies and decisions use `OPENROUTER_MODEL` (Luna by default).
Set `TOUR_LANGUAGE=it` for the initial Italian session (or `en`
for English). Narration, answers and recovery speech share one session language.
Ask **“Continuiamo in italiano”**, **“Parlons en français”**, or the equivalent in
your language to switch; a substantive utterance in another supported language
also changes the session choice. Short borrowed commands such as “stop” retain it.
Supported language codes are `en it es fr de pt ar zh hi ja ko ru tr vi`.
English/Italian scripts are checked in; other narration is translated and cached
through the configured OpenRouter LLM. Intent routing and answers share one streamed
model request; validated routing metadata is removed before speech. Historical
questions and uncertain requests never authorize movement.
Italian commands include **“Prossimo stop”**, **“Continua il tour”**,
**“Fermati”**, **“Segui la guida”** and **“Portami all’altare”**.
Replace the exploration server on port 7861 when switching;
only one server can listen on that port.

Say **“Start the guided tour”** or press **T** to meet Thaleia. Your avatar follows
her through nine stops, from the entrance through the temple and south gateway
to the surrounding colonnades. She waits if you fall behind and narrates after
you both arrive.
Ask questions about Hecate, ceremonies, architecture or the people who used the
sanctuary. Questions pause the walk as soon as the speaking turn begins, retaining
the pending destination. **“Continue the tour”** and **“Next stop”** / **N** finish
that journey first. At an arrived stop, an interrupted introduction is repeated;
only a completed introduction allows these commands to advance the route.
**“Skip this stop”** explicitly bypasses a destination or introduction;
**“Take me to the altar”** changes the guide's destination.

**WASD** takes over walking; **“Follow the guide”** / **F** restores following.
**“Stop”** / **Space** pauses movement, **“End the tour”** returns to independent
exploration. **T** also pauses/resumes an active tour. **V** switches first/third
person, **M** opens the overview, and **H** toggles optional help. The interface
starts hidden. Historical questions never count as destination commands.

The source-linked knowledge and narration are in
[Config/LaginaTour.json](Config/LaginaTour.json). They distinguish excavation
evidence, ancient literary accounts and illustrative reconstruction. This is a
bounded first tour of the currently built sanctuary, not a complete account of
every period or every building at Lagina. Ask for sources and Thaleia names the
relevant excavation team or author.

Thaleia speaks as a guide accompanying the visitor. Her scripts and historical
answers avoid game/interface terminology while keeping archaeological uncertainty
honest. See [tour behavior and validation](docs/lagina/GUIDED-TOUR.md) for the
language policy, interruption protocol and test commands.

For recognition-only exploration, use `uv run explore.py -t websocket --host
localhost --port 7861` instead. It requires only AssemblyAI and has no spoken guide.
**1–8** selects destinations in either mode. The existing Mac voice-processing
microphone path supplies echo cancellation for the tour too. A transcript safeguard
also filters recognizable copies of the guide's current speech before turn detection,
while preserving questions, corrections and stop requests.

## Original Pipecat Room demo

![Maya, Theo and Juno waving in the hall](docs/hello.jpg)

Walk around a house and talk to the three people who live there: Maya (a
botanist, in the conservatory), Theo (a chef, in the kitchen) and Juno (a
musician, in the music room). It's a [Pipecat](https://github.com/pipecat-ai/pipecat)
voice agent in an Unreal Engine game: one conversation, three characters, each
with their own voice, coming from where they stand. Only those close enough hear
you.

For an explanation of Unreal, Pipecat, Jev and the voice services, see the
[architecture guide](ARCHITECTURE.md), including a complete interaction and
the proposed deployment from a Mac.

The [Lagina reconstruction brief](LAGINA-BRIEF.md) describes the project direction.
The instructions below describe the original Pipecat Room demo, still available
through `./run-mac.sh`.

See [native Mac setup](MAC-SETUP.md) for the Apple Silicon build and launch
scripts, validation results, and remaining voice testing.

## Requirements

- Windows (x86_64) with a ray tracing GPU (best on NVIDIA RTX).
- Unreal Engine 5.8.
- Visual Studio (or its Build Tools) with "Desktop development with C++",
  "C++ CMake tools for Windows" and the ".NET Framework 4.8 SDK".
- The [Pipecat C++ client](https://github.com/pipecat-ai/pipecat-client-cxx)
  source.
- [uv](https://docs.astral.sh/uv/), and WSL for the bot (`wsl --install`).
- API keys: OpenRouter (replies and voices), AssemblyAI (speech recognition), and
  Jev / TypeSafe. Daily is required only for the Daily transport. Provider
  alternatives are documented in `bot/env.example`.
- A microphone. Headphones are best.
- Optional: NVIDIA's DLSS 4.5 plugin for UE 5.8 (unzip `DLSS` and `Streamline*`
  into `Plugins/`). Without it, the game uses TSR.

## Build

In PowerShell, from this directory:

```
$env:UE_ROOT = "C:\Program Files\Epic Games\UE_5.8"
$env:PIPECAT_CLIENT_CXX = "C:\path\to\pipecat-client-cxx"
.\Plugins\Pipecat\ThirdParty\build-windows.ps1
& "$env:UE_ROOT\Engine\Build\BatchFiles\Build.bat" PipecatRoomEditor Win64 Development -Project="$PWD\PipecatRoom.uproject"
.\setup.ps1
```

`build-windows.ps1` builds the client and its Daily and WebSocket transports
(downloading Daily's Core SDK the first time). `setup.ps1` copies Unreal's Third
Person template content and creates the game's materials.

## Run

1. Start the bot:

   ```
   cd bot
   copy env.example .env   # then add your API keys
   wsl bash ./run-wsl.sh
   ```

   Without WSL, run `uv run bot.py -t websocket` and start the game with
   `-PipecatTransport=websocket`.

2. Start the game:

   ```
   & "$env:UE_ROOT\Engine\Binaries\Win64\UnrealEditor.exe" "$PWD\PipecatRoom.uproject" -game
   ```

Walk with WASD and the mouse, or a controller. Find someone and say hello. Press
**E** (X on Xbox, square on DualSense) to use what's near you: the gramophone,
the piano, the dinner bell, the cake, the flowers, the fountain, the sculptures,
or to give someone what you're holding.

Things to say: "follow me", "wait here", "let's meet in the gallery", "go back to
what you were doing", "can you introduce me to Juno?", "could I have some cake?",
"pick me a flower", "put a record on", "who wants to dance?".

## Options

- `-PipecatStartUrl=URL`: the bot's start endpoint (default
  `http://localhost:7860/start`).
- `-PipecatMicrophone=NAME`: the microphone to use, by part of its name.
- `-PipecatNoMicrophone -PipecatSay="Hello?"`: try it without speaking.
- `-PipecatNoLogo`: skip the logo.

`Config/DefaultGame.ini` has the voice and hearing distances. `bot/characters.json`
and `bot/prompts/` define the characters. `bot/.env` selects the LLM, STT and TTS
providers independently. The example uses OpenRouter + AssemblyAI; see
[voice setup](MAC-SETUP.md#live-voice) for keys and voice selection. For PhoneLLM,
set `LLM_PROVIDER=phonellm`, `PHONELLM_API_KEY`, `PHONELLM_BASE_URL` and `LLM_MODEL`.

## Procession and placed fruit

The Lagina sanctuary also has an interpretive nighttime key procession:

```bash
bash run-lagina.sh -LaginaProcession
```

With the voice bot running, say “Start the procession”, “Pause the procession”,
“Resume the procession” or “End the procession”. Equivalent requests work in
the session language, including “Avvia la processione della chiave”. **P** starts,
pauses or resumes it; **Shift+P** ends it. Walk alongside freely. The cast follows
the sanctuary entrance, court, altar approach and temple forecourt; the full road
from Stratonikeia is outside the current reconstruction. Nighttime choreography,
torch positions, dress and key shape are artistic interpretations. See the
[key-bearer research](https://journals.openedition.org/mythos/1219) for the
epigraphic evidence and its limits.

Say “Leave three pomegranates on the altar”, “Put a pomegranate here” or “Put two
pomegranates where I’m looking”. **O** places one on the surface at the centre of
the view, within 15 metres; look down at a floor, step or table first. Named
placements also support the temple portico and entrance. **Backspace**, or “Undo
the last placement”, removes the latest batch. Arrangements persist in
`Saved/LaginaPlacedPomegranates.json`; 1–12 fruit per command, up to 96 in total.
Walls, steep surfaces, sky and unsupported table edges are rejected. These are
visitor-placed objects, not a claim about ancient Lagina offerings.

The original fruit model has a hollow calyx, generated photographic rind texture
and PBR surface maps. Rebuild ceremony art with `Scripts/build_lagina_ceremony.py`
and `Scripts/build_lagina_procession_clothes.py` in Blender, then run
`Scripts/import_lagina_ceremony.py` in Unreal Editor Python. Asset provenance is
in `ArtSource/Ceremony/provenance.json`. Native review:

```bash
bash run-lagina.sh -LaginaNoVoice -LaginaNoPlacedObjects -unattended -nosound \
  '-ExecCmds=Automation RunTests Lagina.Ceremony.Runtime' \
  '-TestExit=Automation Test Queue Empty'
```

## Checks

```
cd bot
uv run ruff check . ; uv run pyright ; uv run pytest -q
```

## License

BSD 2-Clause: see [LICENSE](LICENSE).
