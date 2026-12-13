# Conversational tour

Thaleia accompanies the visitor through nine sanctuary stops. Questions pause the
walk; they do not consume a stop. Her spoken scripts and answer prompt use a
guide's voice, without software tutorials or references to a game, avatar or
virtual guide. Historical uncertainty stays explicit in ordinary language.

## Speech providers

Set `LAGINA_STT_PROVIDER` and `LAGINA_TTS_PROVIDER` independently in `bot/.env`
or the guide server's environment, then restart the bot. Replies and decisions
use `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` for every combination.

| Setting | Provider | Credentials and options |
| --- | --- | --- |
| `LAGINA_STT_PROVIDER` | `openrouter` (default) | `OPENROUTER_API_KEY`. `LAGINA_STT_MODEL` defaults to Gemini 3.1 Flash Lite. |
| `LAGINA_STT_PROVIDER` | `assemblyai` | `ASSEMBLYAI_API_KEY`. `ASSEMBLYAI_MODEL` selects a Universal-3 Pro streaming model. |
| `LAGINA_STT_PROVIDER` | `deepgram` | `DEEPGRAM_API_KEY`. `LAGINA_DEEPGRAM_MODEL` defaults to `flux-general-multi`. |
| `LAGINA_TTS_PROVIDER` | `openrouter` (default) | `OPENROUTER_API_KEY`. `OPENROUTER_TTS_MODEL` defaults to Grok Voice and `TTS_VOICE_GUIDE` defaults to `eve`. |
| `LAGINA_TTS_PROVIDER` | `cartesia` | `CARTESIA_API_KEY` and `LAGINA_CARTESIA_VOICE_ID`. `LAGINA_CARTESIA_MODEL` defaults to `sonic-3.6`. |

For Cartesia, encounters use the configured guide voice unless you set a
character-specific ID such as `LAGINA_CARTESIA_VOICE_GOATHERD`. For OpenRouter,
`TTS_VOICE_GOATHERD` and the other existing overrides apply.

## Language

`TOUR_LANGUAGE` in `bot/.env` sets the initial session language. The same choice
governs the welcome, stop introductions, answers, completion, acknowledgements
and recovery speech. A direct request such as “Continuiamo in italiano” changes
the language before executing the command. A clear substantive utterance in a
different supported language also changes it; borrowed short commands such as
“stop” do not. The choice lasts for the connection; reconnecting starts with the
configured default.

Tour language codes are `en it es fr de pt ar zh hi ja ko ru tr vi` (English, Italian,
Spanish, French, German, Portuguese, Arabic, Chinese, Hindi, Japanese, Korean,
Russian, Turkish and Vietnamese). Check language coverage for the ASR and TTS
models you select.

English and Italian scripts live in `Config/LaginaTour.json`. Other narration is
translated through the configured OpenRouter LLM and cached per connection.
Translation preserves the source facts and uncertainty. If translation fails,
the guide gives a short recovery line in the selected language; she does not
fall back to an English introduction or mark that stop complete. Grok detects
the language from the speech text through OpenRouter's speech endpoint.

Natural multilingual requests are classified into an allowlist of commands and
destinations. Questions, negated movement, reported speech and uncertain intent
do not authorize movement. A mixed question and route request answers the
question first and leaves the route pending. Classification failure also leaves
movement untouched. Common exact commands bypass model inference entirely.

## Response latency and streaming

`TourResponseService` combines language selection, intent routing and the answer
in one streamed Luna request. A bounded JSON prefix is validated against the
language/command allowlists and stripped before speech and assistant history.
Remaining answer tokens immediately flow into Pipecat's sentence aggregation and
Grok TTS. Questions and mixed requests retain the pending destination. Interrupted
or stale replies cannot dispatch a delayed command for another visit. Malformed
metadata produces a localized retry without movement or spoken JSON.

OpenRouter returns an [audio byte stream](https://openrouter.ai/docs/api/api-reference/tts/create-speech).
The TTS adapter forwards PCM as network chunks arrive, preserving 16-bit sample
boundaries and capping frame size without waiting to fill a frame. It no longer
waits for Pipecat's default 500 ms PCM chunk. Unreal continuously queues small
audio blocks for playback; no completed audio file is required. This is streamed
audio from sentence-sized HTTP requests, not bidirectional token-in/audio-out TTS.
The separate intent model call remains available to non-streaming callers of
`TourGate`; the running tour uses `stream_intents=True`.

On 2026-10-27, two sequential live checks (Italian and English) measured 7.34/6.69
seconds from a ready transcript to first PCM with the previous path, versus
4.30/2.87 seconds with the combined path. These small samples are not a latency
guarantee and exclude recognition/end-of-turn and device playback delay. A 15.35
second narration produced its first audio at 1.55 seconds and finished downloading
at 4.03 seconds, confirming that playback can start before synthesis completes.
After restart, a separate cold WebSocket session received first PCM at 5.49
seconds and all 26.84 seconds of the answer, with no spoken routing metadata or
movement command. Startup/provider variance therefore remains noticeable.
Logs now report routing latency, first answer text, TTS first audio and stream
completion. Provider latency and the wait for a first complete sentence remain.

## Questions and route continuity

Unreal owns the route, path, current destination, visit identity and arrival.
Pipecat cannot increment a route index. The native controller pauses both the
guide and automatic following when the visitor's speaking turn starts, before
the final transcript and answer arrive. It retains the same path and visit.

“Continue”, “next stop” and N finish the pending journey first; resuming with T
follows the same rule. At an arrived
stop, they replay an interrupted introduction. Once that introduction has
finished, they can proceed to the following stop. “Skip this stop” explicitly
bypasses the pending destination or unfinished introduction. A direct destination
request still deliberately changes the route.

The bot tags each stop introduction with its `(session, leg)`. Unreal only marks
it explained after speech starts and stops without an interruption. Questions,
interruptions and pauses clear that pending speech marker, so an answer cannot
accidentally count as the introduction. Tags for a previous visit are rejected.
An interrupted introduction currently restarts from its beginning.

Translation runs outside the incoming world-message handler. A question,
language change, new destination or tour end cancels pending translation. Before
speaking, the narrator rechecks language, session, leg, arrival and pause state.
This prevents a slow translation from speaking over a question or at another stop.

## Validation

Run Python checks from `bot` with `uv run pytest -q`. Native navigation and
interruption checks run from the repository root after an Editor target build:

```sh
bash run-lagina.sh -LaginaNoVoice -nullrhi -unattended \
  '-ExecCmds=Automation RunTests Lagina.Tour.' \
  '-TestExit=Automation Test Queue Empty'
```

On 2026-10-27: 246 Python tests passed, including incremental audio before HTTP
completion, connection cleanup on cancellation, fragmented routing headers,
language selection before speech, interrupted/stale commands, and metadata
rejection. Live checks of the combined request covered French language switching,
Italian continuation, German negation and English quoted commands. The earlier
native tour walked all eight stops and
checked pending-destination retention, repeated question/resume, interrupted
introductions, stale speech tags, and explicit skipping. Live Luna checks covered
commands in eight languages, negation/reported speech, and source-based narration
and answers in Italian, French and German. A real AssemblyAI → Luna → Grok
WebSocket smoke test checked spoken questions, PCM output and switching a later
stop introduction into French. These checks are not a pronunciation evaluation
of every supported language.
