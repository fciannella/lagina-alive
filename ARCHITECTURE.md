# Pipecat Room architecture

Pipecat Room combines an Unreal Engine game with a Python voice application. You walk through a house and talk to Maya, Theo and Juno. Their responses depend on their personalities, the conversation and who is close enough to hear.

**Unreal runs the world. Pipecat connects and coordinates the voice services. Jev interprets the conversation. A character language model writes each reply, and Cartesia turns it into speech.** The project's own Python controller turns those services' outputs into decisions about who speaks and what happens next.

## Responsibilities

| Component | What it does in this project | Example |
| --- | --- | --- |
| Unreal Engine | Renders the house, runs movement and interactions, animates characters, captures microphone audio and plays voices at characters' positions. | Theo walks across the kitchen and his voice comes from where he stands. |
| Pipecat | Provides the Python pipeline, service integrations, workers, message bus and transports. Its C++ client connects the game to the bot. | Carries microphone audio into speech recognition and returns each character's generated audio. |
| Jev from TypeSafe | Answers structured questions about text and context, returning choices, probabilities and scores. | Identifies Theo as the person addressed and interprets “follow me” as a movement request. |
| Project conversation controller | Applies hearing restrictions, confidence thresholds, action rules and speaking order. | Allows Theo to respond because he heard the request, then sends a follow command to Unreal. |
| Deepgram Flux | Converts incoming speech into text and signals when a spoken turn ends. | Produces “Theo, follow me” from your microphone audio. |
| Character language model | Writes a reply using the character's persona, relevant conversation and current situation. | Writes Theo's acknowledgment in his own style. |
| Cartesia | Converts the reply into audio using that character's configured voice. | Produces the spoken acknowledgment. |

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
    T -->|Speech audio| S[Deepgram Flux]
    S -->|Text and turn events| T
    D -->|Text, context and questions| J[Jev]
    J -->|Choices and scores| D
    W -->|Persona and conversation| L[Language model service]
    L -->|Reply text| W
    W -->|Reply text and voice selection| C[Cartesia]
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

The room pipeline receives microphone audio, filters for speech using Silero voice activity detection, sends speech to Deepgram Flux, collects the transcript and passes the turn to the conversation controller. Silero detects speech activity; Flux supplies transcription and the end-of-turn signal.

Each character worker receives a `speak` job containing that character's view of the conversation and a cue for the response. It calls the language model, filters the generated text for speech, calls Cartesia and sends the audio back through Pipecat's message bus. All three characters can use the same model service while having different prompts, conversation context and voices.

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
2. **Pipecat carries the audio through the room pipeline.** Deepgram Flux produces the words and signals the end of your turn.
3. **The controller asks Jev to interpret the request.** The relevant results identify Theo as the addressee and `follow` as the requested movement.
4. **The controller applies its rules.** It checks the result against the hearing information and confidence thresholds, prepares Theo's speaking job and emits a `move` command for him.
5. **Theo's language model writes an acknowledgment.** Its context includes his persona, what he heard and a note about the movement request.
6. **Cartesia voices the text.** Pipecat schedules and sends Theo's audio to the game.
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
    B <-->|Service requests and responses| API[Hosted Jev, Deepgram, LLM and Cartesia]
```

**The Pixel Streaming arrangement is planned work.** The repository has Linux build support, but does not yet enable Pixel Streaming or implement the bridge from browser microphone audio into the Pipecat microphone interface. The existing Linux capture backend reads the server's default recording device. Running the game and bot on a GPU VM alone does not send the Mac's microphone to them.

The WebSocket deployment needs credentials for Jev, Deepgram, Cartesia and the selected language model provider. Daily credentials are needed only when using the Daily transport. The default language model service is OpenAI; the optional PhoneLLM configuration targets an OpenAI-compatible endpoint with provider-specific request fields that must be checked before substituting another provider.

See [README.md](README.md) for the existing build instructions and [CLOUD-PLAN.md](CLOUD-PLAN.md) for the proposed remote setup. Native Mac support for the Unreal project would require additional plugin and build work; it is separate from running the Python bot on the Mac.
