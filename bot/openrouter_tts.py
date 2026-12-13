"""OpenRouter speech streamed as 24 kHz, mono, signed 16-bit PCM for Unreal.

Use a model that supports this format, such as Grok Voice TTS 1.0. Provider voice
names are passed through; Pipecat's OpenAI TTS service restricts names to OpenAI's
own voices, so merely changing that service's base URL would not work here.
"""

from collections.abc import AsyncGenerator
from time import perf_counter

import httpx
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

from config import OPENROUTER_BASE_URL, VOICE_TIMEOUT_S

SAMPLE_RATE = 24000


class OpenRouterTTSService(TTSService):
    def __init__(self, *, api_key: str, model: str, voice: str, **kwargs):
        super().__init__(
            sample_rate=SAMPLE_RATE,
            push_start_frame=True,
            push_stop_frames=True,
            # HTTP synthesis can take longer than Pipecat's 3 s context-idle
            # default. Keep the context alive until the HTTP timeout can report
            # a real failure; otherwise late audio reopens an already-ended turn.
            stop_frame_timeout_s=VOICE_TIMEOUT_S + 5,
            settings=TTSSettings(model=model, voice=voice, language=None),
            **kwargs,
        )
        self._client = httpx.AsyncClient(
            base_url=OPENROUTER_BASE_URL + "/",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=VOICE_TIMEOUT_S,
        )

    def can_generate_metrics(self) -> bool:
        return True

    async def cleanup(self):
        try:
            await super().cleanup()
        finally:
            await self._client.aclose()

    # Own this generator directly: Pipecat 1.12's traced_tts generator wrapper
    # does not forward aclose(), leaving interrupted HTTP streams open until GC.
    # The service's TTFB/usage metrics below still work without that wrapper.
    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        started = perf_counter()
        audio_bytes = 0
        try:
            async with self._client.stream(
                "POST",
                "audio/speech",
                json={
                    "model": self._settings.model,
                    "input": text,
                    "voice": self._settings.voice,
                    "response_format": "pcm",
                },
            ) as response:
                if response.status_code != 200:
                    # Don't log response bodies: they can echo conversation content.
                    yield ErrorFrame(error=f"OpenRouter TTS returned HTTP {response.status_code}")
                    return
                content_type = response.headers.get("content-type", "").split(";")[0].strip()
                if content_type not in ("audio/pcm", "application/octet-stream"):
                    yield ErrorFrame(error="OpenRouter TTS did not return raw PCM audio")
                    return
                await self.start_tts_usage_metrics(text)
                pending = b""
                received_audio = False
                # Pipecat's default chunk_size holds 500 ms of PCM before the
                # first yield. Forward each network chunk immediately instead.
                async for chunk in response.aiter_bytes():
                    pending += chunk
                    length = len(pending) // 2 * 2
                    if not length:
                        continue
                    if not received_audio:
                        await self.stop_ttfb_metrics()
                        received_audio = True
                        logger.info("TTS first audio: {:.3f}s ({} characters)", perf_counter() - started, len(text))
                    audio_bytes += length
                    # Bound frame size without waiting to fill a frame. Preserve
                    # odd sample bytes across arbitrary HTTP chunk boundaries.
                    for offset in range(0, length, 4800):
                        yield TTSAudioRawFrame(pending[offset:min(offset + 4800, length)], SAMPLE_RATE, 1, context_id=context_id)
                    pending = pending[length:]
                if pending or not received_audio:
                    yield ErrorFrame(error="OpenRouter TTS returned incomplete or empty PCM audio")
                else:
                    logger.debug("TTS stream complete: {:.3f}s, {:.2f}s of audio", perf_counter() - started, audio_bytes / (SAMPLE_RATE * 2))
        except httpx.HTTPError as error:
            yield ErrorFrame(error=f"OpenRouter TTS request failed ({type(error).__name__})")
