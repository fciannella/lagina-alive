"""Lagina's guide and nearby conversations. uv run tour.py -t websocket --host localhost --port 7861

Configured ASR → Pipecat turn handling → command gate → OpenRouter LLM → configured TTS.
Unreal owns movement, arrival and tour progress. One selected speaker uses the connection at a time; no Jev key is needed.
"""
from __future__ import annotations

import os

from loguru import logger
from pipecat.frames.frames import (
    ErrorFrame,
    Frame,
    InterruptionFrame,
    LLMContextFrame,
    TTSSpeakFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.runner.types import RunnerArguments, WebSocketRunnerArguments
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.services.openrouter.llm import OpenRouterLLMService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.workers.runner import WorkerRunner

from avatar_controls import immediate_avatar
from config import (
    OPENROUTER_MODEL,
    env_value,
    load_environment,
    require,
)
from encounters import EncounterRouter
from movement_planner import MovementPlanner
from services import turn_strategies
from speech import speech_vad
from tour_echo import TourEchoGuard
from tour_knowledge import TOUR_COMMANDS, TourState, canonical_control, normalize
from tour_language import TourIntent, TourLanguage, immediate_intent
from tour_narration import TourNarrator
from tour_response import TourResponseService, response_protocol, spoken_history
from tour_voice import TourVoiceSettings

load_environment()


class TourGate(FrameProcessor):
    def __init__(self, state: TourState, language=None, *, stream_intents=False):
        super().__init__()
        self.state = state
        self.send = None
        self.language = language
        self.narrator = None
        self.planner = None
        self.stream_intents = stream_intents

    async def apply_intent(self, intent, context):
        """Apply validated routing once; Unreal still owns movement and progress."""
        changed = self.state.set_language(intent.language)
        if changed and self.narrator:
            self.narrator.cancel()
        if intent.avatar:
            # Recheck authoritative state when the response arrives; a tour may
            # have started while the model was interpreting a free-view request.
            scenery = intent.avatar.get("action") in {"lighting", "procession", "place_pomegranate", "undo_placement"}
            if self.send and (scenery or (not self.planner and not self.state.world.get("active"))):
                await self.send({"type": "avatar-command", **intent.avatar})
        elif intent.command:
            # Free locomotion has one owner. A dialogue handoff cannot fall back
            # to the older router and issue a contradictory movement command.
            command = normalize(intent.command)
            allowed = (not self.planner or self.state.world.get("active") or
                       command in TOUR_COMMANDS or command in ("talk to this person", "end conversation"))
            if self.send and allowed:
                await self.send({"type": "tour-command", "text": intent.command})
        elif not intent.question:
            if self.narrator and self.state.world.get("active") and not self.state.encounter:
                self.narrator.say(self.state.message("language_changed"), "language")
        elif self.state.can_speak():
            # Retain the selected language for subsequent narration and answers.
            messages = context.get_messages()
            context.set_messages([{"role": "system", "content": self.state.prompt() + response_protocol()},
                                  *[m for m in messages if m.get("role") != "system"]])
            return True
        messages = context.get_messages()
        if messages and messages[-1].get("role") == "user":
            context.set_messages(messages[:-1])
        return False

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM:
            messages = frame.context.get_messages()
            if self.state.changing_speaker:
                if messages and messages[-1].get("role") == "user":
                    frame.context.set_messages(messages[:-1])
                return
            last = messages[-1] if messages else {}
            text = last.get("content", "") if last.get("role") == "user" else ""
            if not isinstance(text, str) or not text.strip():
                return
            if self.planner and not self.state.world.get("active"):
                intent = immediate_intent(text, self.state.language)
                command = normalize(intent.command) if intent and intent.command else ""
                if intent and (TOUR_COMMANDS.get(command) in ("start", "end")
                               or command in ("talk to this person", "end conversation")):
                    await self.apply_intent(intent, frame.context)
                    return
                if await self.planner.handle(text):
                    frame.context.set_messages(messages[:-1])
                    return
            if not self.planner and not self.state.world.get("active") and (control := immediate_avatar(text)):
                payload, hint = control
                await self.apply_intent(TourIntent(hint or self.state.language, question=False, avatar=payload), frame.context)
                return
            if self.stream_intents:
                if intent := immediate_intent(text, self.state.language):
                    await self.apply_intent(intent, frame.context)
                    return
                if self.narrator:
                    self.narrator.cancel()
                if self.send and self.state.world.get("active"):
                    await self.send({"type": "tour-question"})
                history = spoken_history(messages)
                frame.context.set_messages([{"role": "system", "content": self.state.prompt() + response_protocol()}, *history])
                await self.push_frame(frame, direction)
                return
            command = canonical_control(text)
            language_changed = False
            language_only = False
            if self.language:
                intent = await self.language.interpret(text, self.state.language,
                                                       free_exploration=not self.state.world.get("active"))
                if intent.avatar:
                    await self.apply_intent(intent, frame.context)
                    return
                language_changed = self.state.set_language(intent.language)
                command = intent.command
                language_only = not intent.question and not command
                if language_changed and self.narrator:
                    self.narrator.cancel()
            if command:
                if self.send:
                    await self.send({"type": "tour-command", "text": command})
                frame.context.set_messages(messages[:-1])
                return
            if language_only:
                if self.narrator and self.state.world.get("active") and not self.state.encounter:
                    self.narrator.say(self.state.message("language_changed"), "language")
                frame.context.set_messages(messages[:-1])
                return
            if not self.state.can_speak():
                frame.context.set_messages(messages[:-1])
                return  # Inactive conversations stay quiet; only intent classification runs.
            if self.narrator:
                self.narrator.cancel()
            if self.send:
                await self.send({"type": "tour-question"})
            # Refresh authoritative position and keep a bounded conversational memory.
            history = spoken_history(messages)
            frame.context.set_messages([{"role": "system", "content": self.state.prompt()}, *history])
        elif isinstance(frame, ErrorFrame) and self.send:
            await self.send({"type": "tour-error"})
        await self.push_frame(frame, direction)


async def bot(runner_args: RunnerArguments):
    if not isinstance(runner_args, WebSocketRunnerArguments):
        raise ValueError("Lagina tour uses -t websocket")
    key = require("OPENROUTER_API_KEY")
    voice = TourVoiceSettings.from_env()
    state = TourState()
    transport = FastAPIWebsocketTransport(runner_args.websocket, FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, audio_out_sample_rate=24000,
        serializer=ProtobufFrameSerializer(),
    ))
    stt = voice.build_stt()
    model = env_value("OPENROUTER_MODEL", OPENROUTER_MODEL)
    language = TourLanguage(api_key=key, model=model)
    gate = TourGate(state, language, stream_intents=True)
    llm = TourResponseService(gate=gate, api_key=key, settings=OpenRouterLLMService.Settings(
        model=model, max_tokens=400,
        extra={"extra_body": {"reasoning": {"effort": "none"}}} if "luna" in model else {},
    ))
    tts = voice.build_tts()
    context = LLMContext([{"role": "system", "content": state.prompt()}])
    pair = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(
        user_turn_strategies=turn_strategies(), empty_user_turn=None))
    echo = TourEchoGuard()

    @tts.event_handler("on_tts_request")
    async def expected_speech(service, context_id, text):
        echo.expect(text)

    worker = PipelineWorker(Pipeline([
        transport.input(), VADProcessor(vad_analyzer=speech_vad()), stt, echo,
        pair.user(), gate, llm, tts, transport.output(), pair.assistant(),
    ]), params=PipelineParams(audio_in_sample_rate=16000, audio_out_sample_rate=24000, enable_metrics=True), idle_timeout_secs=None)
    gate.send = worker.rtvi.send_server_message
    planner = MovementPlanner(state, language, gate.send, worker.queue_frame)
    gate.planner = planner
    narrator = TourNarrator(state, language, worker.queue_frame, gate.send)
    gate.narrator = narrator
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    encounters = EncounterRouter(state, context, worker, narrator, voice_for=voice.voice_for)

    @pair.user().event_handler("on_user_turn_started")
    async def visitor_started(aggregator, strategy):
        # A recognized user turn interrupts narration and the pending journey.
        narrator.cancel()
        planner.interrupt()

    @worker.rtvi.event_handler("on_client_ready")
    async def ready(rtvi):
        await rtvi.send_server_message({"type": "tour-service", "version": 2})

    @worker.rtvi.event_handler("on_client_message")
    async def message(rtvi, message):
        if message.type == "avatar-state":
            planner.observe(message.data)
            return
        if message.type == "avatar-result":
            planner.result(message.data)
            return
        if message.type == "scenery-error" and isinstance(message.data, dict):
            action=message.data.get("action")
            texts={
                "place_pomegranate": ("I can't place them there. Look at a nearer level surface, or ask me to leave them on the altar.", "Non posso posarle lì. Guarda una superficie piana più vicina, oppure dimmi di lasciarle sull'altare."),
                "procession": ("The procession isn't ready for that action. Please try again in a moment.", "La processione non è pronta per questa azione. Attendi un momento e riprova."),
                "undo_placement": ("There isn't a placement to undo, or I couldn't save the change.", "Non c'è una posa da annullare, oppure non riesco a salvare la modifica."),
            }
            if action in texts:
                text=texts[action][state.language=="it"]
                if state.language not in ("en","it"):
                    text=await language.localize(text,state.language)
                await worker.queue_frame(TTSSpeakFrame(text))
            return
        if message.type == "encounter-state" and isinstance(message.data, dict):
            await encounters.update(message.data)
            return
        if message.type != "tour-state" or not isinstance(message.data, dict):
            return
        previous_seq = state.seq
        narration = state.update(message.data)
        if state.seq == previous_seq:
            return
        event = message.data.get("event")
        if event in ("ended", "paused", "question", "replay") or (event == "departed" and state.world["leg"] > 1):
            narrator.cancel()
        if event in ("ended", "paused") or (event == "departed" and state.world["leg"] > 1):
            await worker.queue_frame(InterruptionFrame())
        if narration:
            narrator.say(narration, event)

    @transport.event_handler("on_client_disconnected")
    async def disconnected(transport, client):
        await planner.close()
        await narrator.close()
        await runner.cancel()

    logger.info(
        "Lagina tour ready: {} ({}) / {} / {} ({})",
        voice.stt_provider, voice.stt_model, model, voice.tts_provider, voice.tts_model,
    )
    try:
        await runner.add_workers(worker)
        await runner.run()
    finally:
        await planner.close()
        await narrator.close()
        await language.close()


if __name__ == "__main__":
    configured = dict(os.environ)
    from pipecat.runner.run import main
    os.environ.update(configured)
    require("OPENROUTER_API_KEY")
    TourVoiceSettings.from_env()
    main()
