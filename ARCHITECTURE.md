# Pipecat Room architecture

Lagina runs with `run-lagina.sh` and `bot/tour.py` on port 7861. Its current path is
**Mac microphone with Apple echo cancellation → Pipecat and AssemblyAI →
OpenRouter Luna → validated Unreal actions or streamed speech through Grok TTS**.
It supports guided tours, nearby conversations, and natural-language control of
the visitor's own avatar outside tour mode. It does not require Jev. The original
house conversation architecture described below still uses Jev; `bot/explore.py`
is an older recognition-only path with fixed commands.

Free exploration has a dedicated movement planner (`bot/movement_planner.py`),
separate from Thaleia's historical conversation prompt. Unreal publishes
`avatar-state` twice a second even when no tour is active: room containment,
exits, position, heading, current movement, camera, available targets and a
cancellation epoch. Regions and detailed targets follow the built geometry in
`Config/LaginaExploration.json`; they are interaction metadata, not new historical
claims. A doorway exit is resolved against the current room by Unreal itself.

The planner combines the latest utterance, this state and the last eight requests
and their results. It returns a validated plan of at most four actions, a spoken
clarification, or a handoff to the existing conversation/tour router. Ordinary
actions do not generate acknowledgements or wait for TTS. Short stop commands
remain immediate. The dialogue router cannot separately issue free movement
after a planner handoff.

An `avatar-plan` carries a request ID and the state epoch used to interpret it.
Unreal validates the entire sequence before replacing the previous plan, rejects
stale/duplicate requests, computes walkable paths, and advances only after each
finite action finishes. It sends `avatar-result` messages for acceptance, progress,
completion, cancellation and failure. Pace changes preserve the existing journey
and its remaining actions. Stop, manual takeover, blocked movement and disconnect
cancel queued actions; late model responses cannot resume a cancelled journey.
The Python planner retains actual outcomes and speaks briefly when a path fails.

See the [Mac command guide](MAC-SETUP.md#free-exploration-voice-controls) and
[reconstruction guide](docs/lagina/RECONSTRUCTION.md) for controls and sources.


Pipecat Room combines an Unreal Engine game with a Python voice application. You walk through a house and talk to Maya, Theo and Juno. Their responses depend on their personalities, the conversation and who is close enough to hear.

**Unreal runs the world. Pipecat connects and coordinates the voice services. Jev interprets the conversation. A character language model writes each reply, and a TTS service turns it into speech.** The project's own Python controller turns those services' outputs into decisions about who speaks and what happens next.

## Responsibilities

| Component | What it does in this project | Example |
| --- | --- | --- |
| Unreal Engine | Renders the house, runs movement and interactions, animates characters, captures microphone audio and plays voices at characters' positions. | Theo walks across the kitchen and his voice comes from where he stands. |
| Pipecat | Provides the Python pipeline, service integrations, workers, message bus and transports. Its C++ client connects the game to the bot. | Carries microphone audio into speech recognition and returns each character's generated audio. |
| Jev from TypeSafe | Answers structured questions about text and context, returning choices, probabilities and scores. | Identifies Theo as the person addressed and interprets “follow me” as a movement request. |
| Project conversation controller | Applies hearing restrictions, confidence thresholds, action rules and speaking order. | Allows Theo to respond because he heard the request, then sends a follow command to Unreal. |
| AssemblyAI or Deepgram Flux | Converts incoming speech into text and signals when a spoken turn ends. | Produces “Theo, follow me” from your microphone audio. |
| Character language model | Writes a reply using the character's persona, relevant conversation and current situation. | Writes Theo's acknowledgment in his own style. |
| OpenRouter TTS or Cartesia | Converts the reply into audio using that character's configured voice. | Produces the spoken acknowledgment. |

## How the parts connect

```mermaid
flowchart LR
    P[Player] -->|Microphone and controls| U[Unreal game]
    U -->|Picture and spatial sound| P

    subgraph Python[Python bot using Pipecat]
        T[Transport and speech pipeline]
        D[Project conversation controller]
        W[Character workers]
        F[Speaking order and audio output]
        T -->|Transcript and world state| D
        D -->|Speak jobs with character context| W
        W -->|Generated audio| F
        W -->|Written reply| D
    end

    U -->|Microphone audio and world messages| T
    F -->|Separate character voices| U
    D -->|Actions and conversation messages| U
    T -->|Speech audio| S[AssemblyAI or Deepgram Flux]
    S -->|Text and turn events| T
    D -->|Text, context and questions| J[Jev]
    J -->|Choices and scores| D
    W -->|Persona and conversation| L[Language model service]
    L -->|Reply text| W
    W -->|Reply text and voice selection| C[OpenRouter TTS or Cartesia]
    C -->|Speech audio| W
```

The arrows describe responsibilities. Work overlaps: the bot can ask Jev about partial transcripts while you are speaking and prepare the next reply while the current one is playing.

## Unreal runs the physical world

Unreal owns the camera, player controls, house, objects, character positions, animation and sound playback. The house is assembled by project code, using engine assets and materials prepared by the setup scripts.

It also determines who can hear whom. The game considers positions, distance, walls and the player's voice level, then sends that information to the bot. The Python application therefore receives facts such as “Maya heard this sentence” or “Theo is in the kitchen.” Jev and the character language models receive text and structured context in this implementation; they do not inspect a video feed of the room.

Commands from the bot have defined meanings. A `move` message can ask someone to follow, wait or go to a room. An `act` message can ask them to bring food, pick a flower or play the piano. Unreal's gameplay code implements these behaviors. An `emote` message selects a mood or gesture, which the project's animation code turns into a body pose and movement.

The visuals are rendered 3D graphics with programmed animation. No image or video generation service is involved in the current architecture.

Relevant code: [RoomStage.cpp](Source/PipecatRoom/RoomStage.cpp), [RoomStageLife.cpp](Source/PipecatRoom/RoomStageLife.cpp), [RoomHouse.cpp](Source/PipecatRoom/RoomHouse.cpp) and [RoomRig.cpp](Source/PipecatRoom/RoomRig.cpp).

## Pipecat runs the voice application

Pipecat is the framework that moves audio, text and events through the Python application. A pipeline is a sequence of processing steps. A worker is a unit of application work managed by the framework.

Each game session creates one room worker and one worker per character. With the default cast, these are four workers within the bot application; they do not require four machines or four locally hosted models.

The room pipeline receives microphone audio, filters for speech using Silero voice activity detection, sends speech to the selected STT service, collects the transcript and passes the turn to the conversation controller. Silero detects speech activity; AssemblyAI or Flux supplies transcription and the end-of-turn signal.

Echo cancellation belongs before this pipeline. The native WebSocket transport sends microphone samples unchanged; it does not remove the characters' voices coming back through the speakers. On Mac, `PipecatMicrophoneMac.mm` starts a native helper that captures through Apple's `AVAudioEngine` with voice processing enabled, then converts the processed microphone channel to 16 kHz mono PCM. Keeping Apple's voice processor in a separate process avoids an incompatibility with Unreal's C++ memory allocator. Both the game's speech-level detection and the server receive this processed signal. The volume-based microphone gate remains a secondary aid; it is not an echo canceller. See the [Pipecat WebSocket audio contract](https://docs-cxx.pipecat.ai/websocket.html) and [Apple's voice-processing API](https://developer.apple.com/documentation/avfaudio/avaudioionode/setvoiceprocessingenabled(_:)).

Each character worker receives a `speak` job containing that character's view of the conversation and a cue for the response. It calls the language model, filters the generated text for speech, calls the selected TTS service and sends the audio back through Pipecat's message bus. All three characters can use the same model service while having different prompts, conversation context and voices.

The project's `floor.py` controls when these voices may play. It can hold a reply until the previous speaker finishes, allow a group response, or cancel queued speech when the user interrupts. `mixer.py` preserves each character's audio separately when sending it over WebSocket, allowing Unreal to place each voice at the correct character.

Relevant code: [bot.py](bot/bot.py), [cast.py](bot/cast.py), [speech.py](bot/speech.py), [floor.py](bot/floor.py) and [mixer.py](bot/mixer.py).

## Jev interprets the conversation

Jev is a hosted classification service used through Pipecat's `JevClient` and `JevClassifier`. The project's `Referee` gives it conversation context and sets of structured questions. Depending on the question, its answer is a choice with probabilities, a yes/no probability, or a score.

The application asks three main sets of questions:

| Moment | Questions for Jev |
| --- | --- |
| The user speaks | Who is being addressed? Is it a group? Should they answer together? Is the user asking for an answer, continued conversation or quiet? Are they requesting movement or an action? |
| A character writes a reply | Who should speak next? Does the exchange have enough momentum to continue? Should someone react? What mood or gesture fits? Is the speaker offering to perform an action? |
| The room becomes quiet | Who would naturally break the silence? |

Jev's role is to supply those interpretations. The actual dialogue comes from the character language model. Jev also has no direct connection to an Unreal character's movement controls: the Python controller evaluates its answers and sends the appropriate game messages.

For example, a high confidence “dance” classification still passes through a rule requiring music to be playing. If the music is off, the character receives a cue to ask for a record instead. Similarly, hearing restrictions determine which characters can respond, and confidence thresholds prevent uncertain interpretations from automatically becoming actions.

The controller has two main parts: `engine.py` decides conversational plans, including when characters should stop talking among themselves; `director.py` schedules those plans, calls Jev, starts character jobs and sends messages to Unreal. This Python `Engine` class is separate from Unreal Engine.

Repeated Jev requests with the same questions and state share cached results. The application also starts some requests before the user finishes speaking to reduce delay. If Jev becomes unreachable, routing has fallback behavior, but startup still requires a configured `JEV_API_KEY`.

Relevant code: [room.py](bot/room.py), [engine.py](bot/engine.py), [director.py](bot/director.py), [services.py](bot/services.py) and [config.py](bot/config.py).

## Example of a complete interaction

Suppose you stand near Theo and say, “Theo, follow me.” A successful interaction proceeds like this:

1. **Unreal captures your audio** and reports that Theo heard you, along with the current room state.
2. **Pipecat carries the audio through the room pipeline.** AssemblyAI or Deepgram Flux produces the words and signals the end of your turn.
3. **The controller asks Jev to interpret the request.** The relevant results identify Theo as the addressee and `follow` as the requested movement.
4. **The controller applies its rules.** It checks the result against the hearing information and confidence thresholds, prepares Theo's speaking job and emits a `move` command for him.
5. **Theo's language model writes an acknowledgment.** Its context includes his persona, what he heard and a note about the movement request.
6. **The TTS service voices the text.** Pipecat schedules and sends Theo's audio to the game.
7. **Unreal executes the follow behavior and plays Theo's voice.** Subsequent world updates tell the bot where he has moved.

Movement and speech can overlap; they are separate outputs of the same interpreted request. Each character's conversation view is filtered by who heard each line, so someone elsewhere in the house does not automatically learn everything said to Theo.

The cast and personas live in [characters.json](bot/characters.json) and [prompts](bot/prompts/). Hearing state and transcript views are handled by [space.py](bot/space.py) and [room.py](bot/room.py).

## Communication between the game and bot

The Unreal Pipecat plugin wraps the Pipecat C++ client. It contacts the bot's `/start` endpoint and connects using either WebSocket or Daily. The connection carries audio alongside structured application messages using Pipecat's RTVI protocol.

| Direction | Data carried |
| --- | --- |
| Game to bot | Microphone audio; `world` descriptions; `space` updates; `earshot` information; first meetings and gameplay events. |
| Bot to game | Character audio; cast information; transcript and speaking status; `emote`, `move` and `act` instructions. |

With WebSocket, the bot interleaves the three voices into separate channels of one audio stream. Unreal separates those channels for spatial playback. With Daily, each character has a separate audio track. These connections carry the conversation and game state; remote delivery of the rendered game picture requires a separate streaming layer.

Relevant code: [PipecatVoiceComponent.cpp](Plugins/Pipecat/Source/Pipecat/Private/PipecatVoiceComponent.cpp), [bot.py](bot/bot.py) and [mixer.py](bot/mixer.py).

## Deployment from a Mac

The Python bot can run on macOS or Linux and uses hosted services for Jev, speech recognition, dialogue generation and speech synthesis. Its local speech detection does not require a dedicated GPU. The GPU requirement comes from rendering the Unreal game.

For a remote Linux deployment, the intended arrangement is:

```mermaid
flowchart LR
    M[Mac browser]
    subgraph VM[Linux GPU VM]
        PS[Pixel Streaming]
        U[Unreal game]
        B[Python Pipecat bot]
        U -->|Rendered picture and sound| PS
        PS -->|Controls and microphone bridge| U
        U <-->|Local WebSocket| B
    end
    M -->|Controls and microphone| PS
    PS -->|Video and sound| M
    B <-->|Service requests and responses| API[Hosted Jev, STT, LLM and TTS]
```

**The Pixel Streaming arrangement is planned work.** The repository has Linux build support, but does not yet enable Pixel Streaming or implement the bridge from browser microphone audio into the Pipecat microphone interface. The existing Linux capture backend reads the server's default recording device. Running the game and bot on a GPU VM alone does not send the Mac's microphone to them.

The current `bot/env.example` selects OpenRouter for replies and speech, AssemblyAI for streaming transcription, and Jev for conversation decisions. It needs three keys, stored in the ignored `bot/.env`; Daily credentials are needed only for the Daily transport. `LLM_PROVIDER`, `STT_PROVIDER` and `TTS_PROVIDER` select services independently, with the original OpenAI/PhoneLLM, Deepgram and Cartesia configurations still supported. OpenRouter uses its own LLM adapter rather than PhoneLLM's provider-specific parameters. See [Mac voice setup](MAC-SETUP.md#live-voice) for model and voice settings.

See [README.md](README.md) for the existing build instructions and [CLOUD-PLAN.md](CLOUD-PLAN.md) for the proposed remote setup. Native Mac support for the Unreal project would require additional plugin and build work; it is separate from running the Python bot on the Mac.
