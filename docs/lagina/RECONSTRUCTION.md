# Lagina: first walkable reconstruction

This build restores the **standing ancient sanctuary**, with the temple, altar,
monumental entrance and surrounding colonnades. It is a spatial and architectural
study, not a finished archaeological reconstruction. The first goal is to explore
the sanctuary at human scale and direct your own avatar by voice.

![Working sanctuary plan](layout.svg)

## What the photographs contribute

The 41 HEIC photographs in the sibling `Lagina` directory were reviewed locally.
The originals are unchanged and remain outside the Git repository. Their filenames
and reference groups are recorded in [LaginaLayout.json](../../Config/LaginaLayout.json).

| Material | Photographs | Use |
| --- | --- | --- |
| Site and terrain | IMG_2777, 2781, 2784–2788, 2793, 2804, 2815, 2817, 2821 | Setting, surviving levels and relationships between remains |
| Entrance, columns, steps, paving | IMG_2780, 2806, 2808–2814, 2816, 2818–2820 | Architectural proportions and visible construction details |
| Carved architecture | IMG_2789–2792, 2805, 2807 | Borders, profiles and references for later detailed assets |
| Ceiling coffers | IMG_2794–2803 | Recessed ceiling panels and the flower, vessel, lyre, mask and spiral motifs modelled in the art pass |

These are valuable reference photographs. They are not a calibrated survey or a
complete overlapping photogrammetry capture, so they do not establish every missing
height, roof, colour or sculptural arrangement. No photo textures or photogrammetric
meshes have been generated yet.

## Evidence and working assumptions

The **Early Imperial period** is the working phase: the late Hellenistic temple is
standing within its developed sanctuary and colonnades. This is a period-level
proposal, not an assertion that every element shown existed together in one exact
year. The later church between temple and altar, modern shelter, fences, visitor
paths and piles of stored fragments are excluded.

| Element | Evidence used | First-build interpretation and limits |
| --- | --- | --- |
| Sanctuary layout | [PAU excavation-team plan](https://www.pau.edu.tr/lagina/tr/sayfa/lagina-hekate-kutsal-alani-plani) | Approximate tracing from the published raster plan and its scale bar. Local plan axes; not GIS coordinates. Stoa names follow the drawing. |
| Temple plan and elevation | [PAU temple description and reconstructed elevations](https://www.pau.edu.tr/lagina/tr/sayfa/hekate-tapinagi) | Five steps; 8 × 11 exterior columns, counting corner columns once (36 total); deep pronaos and approximately square cella. |
| Temple dimensions | PAU elevation and [Williamson, sanctuary study](https://brill.com/display/book/9789004461277/BP000015.xml) | About 28 × 21.3 m used for the overall stepped footprint. Publications use “stylobate” differently from the apparent extent in the elevation; precise reconciliation remains open. Column heights are scaled estimates, not individual measured-block data. |
| Architectural detail | User photographs and [TU Berlin architectural investigation](https://www.tu.berlin/hbd/forschung/projekte/laufende-projekte/der-hekate-tempel-in-lagina) | Fluted shafts with carved Corinthian capitals, Ionic volutes, relief ornament bands and decorated ceiling coffers. These are photo-informed artistic restorations; measured capital profiles and the narrative figure frieze remain open. |
| Altar and propylon | PAU sanctuary plan | Separate angled altar and apsidal entrance; approximate footprints and provisional elevations. |
| Colonnades and chronology | PAU plan and Williamson | Four surrounding stoas, including the angled west terrace. Roof heights and terrace elevations are provisional. |
| Roof, finishes, landscape | Architectural interpretation and photo setting | Muted tile roofs, light stone, earth court, olive-like trees and distant hills. Colours, ancient polychromy, paving extent, vegetation and terrain are not established by the current evidence. |

The lost cult image has not been invented: there is only a placeholder plinth.
Permission to walk into the cella is an exploration feature, not a claim about
historical public access. Published reference images are linked rather than
redistributed as project assets.

## Run on this Mac

The existing Apple Silicon development build uses Unreal Engine 5.8. The launch
script opens an editor-hosted game window; a distributable `.app` is a later step.
See [Mac setup](../../MAC-SETUP.md) if rebuilding the native dependencies.

Start the exploration speech server in one terminal:

```sh
cd bot
uv run explore.py -t websocket --host localhost --port 7861
```

Then start the sanctuary from another terminal:

```sh
cd /path/to/lagina-alive
./run-lagina.sh
```

Use `--host localhost` for this Pipecat runner: its advertised WebSocket scheme is
`ws` for localhost and `wss` for other host strings. The server is local to the Mac.
`./run-lagina.sh -LaginaNoVoice` works without the speech server or API keys.
The house remains available through `./run-mac.sh` and `bot/bot.py` on port 7860.

## Explore

| Control | Action |
| --- | --- |
| W / A / S / D | Forward / left / backward / right |
| Mouse | Look around |
| V | Switch first-person / third-person view |
| 1–8 | Walk to the numbered destination in the on-screen list |
| Space or WASD during a route | Cancel automatic walking |
| M | Toggle sanctuary overview |
| H | Show / hide the optional interface (hidden on startup) |
| C | Cycle close-up architectural views; WASD returns to your avatar |
| “Take me to the temple” | Walk to the temple frontage |
| “Go to the altar” | Walk to a viewing point beside the altar |
| “Walk into the inner chamber” | Walk through the portico and cella doorway |
| “Go to the west colonnade” | Walk to the raised west terrace |
| “Return to the entrance” | Walk to the propylon |
| “First person” / “Third person” | Choose the view; also returns from map or detail views |
| “Switch view” | Toggle first-person / third-person |
| “Move forward” / “Move backward” | Keep walking relative to your view until stopped |
| “Move left” / “Move right” | Keep moving sideways relative to your view |
| “Stop” / “Stop walking” | Stop direct movement, a turn or the current route |
| “Turn left” / “Turn right” | Turn the view smoothly through 90 degrees |
| “Turn around” | Turn through 180 degrees |
| “Look up” / “Look down” | Raise / lower your gaze 20 degrees |
| “Look straight ahead” | Level your gaze |
| “Show map” | Toggle overview |
| “Back to my avatar” | Leave map / detail view |

The game starts in first-person view, with a steady camera 1.70 m above the
avatar's feet and a walking speed of 2.2 m/s. The mannequin is hidden from its
own eye camera, with its shadow retained; third-person and inspection views show
it again. The interface stays hidden by default. `-LaginaThirdPerson` starts with
the shoulder camera instead.

Direct voice movement continues until “Stop”, a movement key, Space, an obstacle,
or a reported speech connection error. You can steer it by looking with the mouse.
Turning or looking by voice stops walking first. Switching camera preserves an
active destination route. Direct commands require a complete phrase, so ordinary
sentences mentioning “first person” or “move forward” do not activate those actions.

The recognition-only `explore.py` vocabulary is English. It recognizes the phrases above; it
does not yet support arbitrary descriptions such as “the third column behind me,”
multi-stop tours or historical questions. Route requests use Unreal's navigation
mesh and character movement, so the avatar walks around obstacles rather than
teleporting. A blocked route stops and reports the problem on screen.

Speech follows **Mac microphone with Apple voice processing → Pipecat / Silero →
AssemblyAI → final transcript → Unreal destination controller**. Interim transcripts
can stop movement; only final transcripts start movement or switch cameras. Exploration
requires only `ASSEMBLYAI_API_KEY` in `bot/.env`. Existing OpenRouter and Jev keys
stay available for the separate house conversation mode; this exploration mode
does not call an LLM or play TTS.

The conversational `tour.py` mode adds multilingual guiding, historical questions,
and a persistent nine-stop route. See [guided tour behavior](GUIDED-TOUR.md) for
language switching and how questions preserve the pending destination.

Native control checks can run in a disposable game instance:

```sh
bash run-lagina.sh -LaginaNoVoice -nullrhi -unattended \
  '-ExecCmds=Automation RunTests Lagina.Controls' \
  '-TestExit=Automation Test Queue Empty'
```

These test command normalization and negation, camera switching and eye height,
transcript-driven movement, interim stop, wall collision, map/detail return and
compatibility with destination routes. Speech recognition itself still depends on
the live microphone and AssemblyAI connection.

## Entrance, altar and spectator routes

The [circulation pass](CIRCULATION-REVIEW.md) adds the gateway stairs and side
doorway, the paved altar approach, an open altar colonnade with small offering
altars, and more detailed stoas with usable seating aisles. It also updates the
starting level and the guide’s descriptions. Its evidence and validation notes
supersede the corresponding first-build descriptions below.

## Refining the reconstruction

The [complete frieze proposal](FRIEZE-RESTORATION.md) replaces the normal view's
blank stretches with 26 distinct, fully restored narrative sections. The original
fragment-based display remains available for comparison. Its source record
separates surviving motifs from newly proposed anatomy, attributes and scenes.

`Config/LaginaLayout.json` holds site dimensions, destination coordinates,
references and uncertainty notes. `Source/PipecatRoom/LaginaSanctuary.cpp` generates
the architecture at runtime; repeated stonework uses instanced meshes. Some temple
details are still fixed in C++, so the JSON is a layout description rather than a
fully general building editor. Regenerate this plan after layout changes with
`python3 Scripts/draw_lagina_plan.py`.

## Validation on this Mac

The native `Lagina.Controls.VoiceParsing` and `Lagina.Controls.CameraAndMovement`
tests pass. The latter checks the actual player camera, feet-to-eye distance,
movement from final transcripts, early stop from interim transcripts, turns,
map/detail transitions, route preservation, collision with the cella wall and
stopping free movement after a reported speech connection failure.

The ARM64 Unreal build succeeds. Runtime navigation found complete routes from the
entrance to all eight named destinations, and the avatar completed an automated
94 m walk into the cella. Live microphone commands subsequently reached the temple,
inner chamber, altar and portico, with the matching recognized text and arrival
status shown in the game. All 151 Python tests pass, including speech-only startup
without conversation-provider credentials. Acoustic echo performance is not
quantified by these checks; exploration currently plays no TTS.

The [carved-architecture art pass](ART-NOTES.md) now supplies detailed columns,
relief coffers, ornamental mouldings, stone materials and olive trees. Next priorities
are to review the viewing experience together and refine friezes, roof and terrain
with better evidenced assets.
The photographs are especially useful for that detailing phase. Exact topography,
ancient finishes and detailed reconstruction drawings remain the largest evidence gaps.

## Sculpture refinement and south gateway

The [sculpture and south gateway pass](SCULPTURE-AND-SOUTH-GATE.md) adds the
three-column southern propylon and a ninth destination and guided stop. The
English and Italian introductions are supplied alongside shared multilingual
source notes. Press **9** or ask to visit the south gateway; **C** also reaches
its inspection view. Capitals, lion spouts and the restored frieze surfaces have
received a further carving pass. The older reports above describe earlier stages.
