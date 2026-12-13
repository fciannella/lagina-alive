"""Speech recognition for controlling the Lagina avatar.

Run: uv run explore.py -t websocket --host localhost --port 7861
Only ASSEMBLYAI_API_KEY is required. Final transcripts go through RTVI to
Unreal's destination controller; there is no NPC, LLM, Jev, or TTS loop.
"""
from __future__ import annotations

import os

from loguru import logger
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.runner.types import RunnerArguments, WebSocketRunnerArguments
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.services.assemblyai.stt import AssemblyAISTTService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.workers.runner import WorkerRunner

from config import ASSEMBLYAI_MODEL, load_environment
from speech import SpeechGate

load_environment()
KEYTERMS = ["Lagina", "Hecate", "Hekate", "altar", "propylon", "pronaos", "portico", "cella", "naos", "colonnade", "stoa"]


def speech_service() -> AssemblyAISTTService:
    key = os.environ.get("ASSEMBLYAI_API_KEY", "").strip()
    if not key:
        raise ValueError("Add ASSEMBLYAI_API_KEY to bot/.env to enable avatar voice commands")
    return AssemblyAISTTService(
        api_key=key,
        vad_force_turn_endpoint=False,
        settings=AssemblyAISTTService.Settings(
            model=os.environ.get("ASSEMBLYAI_MODEL", ASSEMBLYAI_MODEL),
            keyterms_prompt=KEYTERMS,
            format_turns=False,
        ),
    )


async def bot(runner_args: RunnerArguments) -> None:
    if not isinstance(runner_args, WebSocketRunnerArguments):
        raise ValueError("Lagina exploration uses -t websocket")
    transport = FastAPIWebsocketTransport(
        runner_args.websocket,
        FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=False,
            serializer=ProtobufFrameSerializer(),
        ),
    )
    worker = PipelineWorker(
        Pipeline([transport.input(), SpeechGate(), speech_service(), transport.output()]),
        params=PipelineParams(audio_in_sample_rate=16000),
        idle_timeout_secs=None,
    )
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)

    @transport.event_handler("on_client_disconnected")
    async def disconnected(transport, client):
        await runner.cancel()

    logger.info("Lagina: avatar speech commands connected (AssemblyAI → Unreal)")
    await runner.add_workers(worker)
    await runner.run()


if __name__ == "__main__":
    configured = dict(os.environ)
    from pipecat.runner.run import main

    os.environ.update(configured)
    if not os.environ.get("ASSEMBLYAI_API_KEY", "").strip():
        raise SystemExit("Add ASSEMBLYAI_API_KEY to bot/.env")
    main()
