"""Provider selection, real request construction, and streamed PCM without network calls."""

import json
import os

import httpx
import pytest
from openai import NOT_GIVEN
from pipecat.frames.frames import ErrorFrame, TTSAudioRawFrame
from pipecat.services.openrouter.llm import OpenRouterLLMService

import services
from config import OPENROUTER_BASE_URL, Settings, load_cast
from openrouter_tts import OpenRouterTTSService


@pytest.fixture
def configured(monkeypatch):
    # Never pick up a developer's real credentials or provider choices.
    prefixes = (
        "OPENAI_",
        "OPENROUTER_",
        "PHONELLM_",
        "LLM_",
        "STT_",
        "TTS_",
        "CARTESIA_",
        "DEEPGRAM_",
        "ASSEMBLYAI_",
        "JEV_",
    )
    for name in list(os.environ):
        if name.startswith(prefixes):
            monkeypatch.delenv(name)
    for name in ("OPENROUTER_API_KEY", "ASSEMBLYAI_API_KEY", "JEV_API_KEY"):
        monkeypatch.setenv(name, "test-" + name)
    return monkeypatch


def test_three_keys_select_requested_providers_without_legacy_keys(configured):
    settings = Settings.from_env()
    assert (settings.llm_provider, settings.stt_provider, settings.tts_provider) == (
        "openrouter",
        "assemblyai",
        "openrouter",
    )
    assert not settings.phonellm
    assert not settings.cartesia_api_key and not settings.deepgram_api_key
    assert settings.llm_api_key == settings.tts_api_key == "test-OPENROUTER_API_KEY"
    assert "test-" not in repr(settings)


def test_explicit_provider_does_not_silently_use_another_key(configured):
    configured.setenv("LLM_PROVIDER", "openrouter")
    configured.setenv("OPENAI_API_KEY", "test-openai")
    configured.delenv("OPENROUTER_API_KEY")
    with pytest.raises(RuntimeError, match="set OPENROUTER_API_KEY"):
        Settings.from_env()


@pytest.mark.parametrize("name", ["LLM_PROVIDER", "STT_PROVIDER", "TTS_PROVIDER"])
def test_invalid_provider_fails_at_startup(configured, name):
    configured.setenv(name, "typo")
    with pytest.raises(RuntimeError, match=name):
        Settings.from_env()


def test_existing_env_configuration_still_works(configured):
    configured.delenv("OPENROUTER_API_KEY")
    configured.delenv("ASSEMBLYAI_API_KEY")
    for name in ("OPENAI_API_KEY", "CARTESIA_API_KEY", "DEEPGRAM_API_KEY"):
        configured.setenv(name, "test-key")
    settings = Settings.from_env()
    assert (settings.llm_provider, settings.stt_provider, settings.tts_provider) == (
        "openai",
        "deepgram",
        "cartesia",
    )
    configured.setenv("PHONELLM_API_KEY", "test-phone")
    configured.setenv("PHONELLM_BASE_URL", "https://example.invalid/v1")
    configured.setenv("LLM_MODEL", "phone")
    assert Settings.from_env().phonellm


def test_openrouter_uses_its_endpoint_and_no_phonellm_parameters(configured):
    llm = services.llm(Settings.from_env(), "You are Maya.")
    assert isinstance(llm, OpenRouterLLMService)
    assert str(llm._client.base_url).rstrip("/") == OPENROUTER_BASE_URL
    params = llm.build_chat_completion_params(
        {
            "messages": [{"role": "user", "content": "Hi"}],
            "tools": NOT_GIVEN,
            "tool_choice": NOT_GIVEN,
        }
    )
    assert params["model"] == "openai/gpt-6-luna"
    assert params["max_tokens"] == 200
    assert params["extra_body"] == {"reasoning": {"effort": "none"}}
    assert "reasoning_effort" not in params


def test_other_openrouter_models_do_not_receive_luna_reasoning_settings(configured):
    configured.setenv("OPENROUTER_MODEL", "openai/gpt-4.1-mini")
    llm = services.llm(Settings.from_env(), "You are Maya.")
    params = llm.build_chat_completion_params(
        {
            "messages": [{"role": "user", "content": "Hi"}],
            "tools": NOT_GIVEN,
            "tool_choice": NOT_GIVEN,
        }
    )
    assert "extra_body" not in params


async def test_openrouter_preserves_individual_voices_and_destinations(configured):
    configured.setenv("TTS_VOICE_MAYA", "sal")
    settings = Settings.from_env()
    voices = [services.tts(settings, character) for character in load_cast()]
    try:
        assert all(isinstance(voice, OpenRouterTTSService) for voice in voices)
        assert [voice._transport_destination for voice in voices] == ["maya", "theo", "juno"]
        assert len({voice._settings.voice for voice in voices}) == 3
        assert voices[0]._settings.voice == "sal"
    finally:
        for voice in voices:
            await voice.cleanup()


class AudioStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        # Odd network boundaries must not drop half of a 16-bit sample.
        for chunk in (b"\x01", b"\x02\x03", b"\x04\x05\x06"):
            yield chunk


async def test_tts_delivers_first_samples_before_provider_finishes_and_closes_on_cancel(monkeypatch):
    import asyncio

    release = asyncio.Event()
    closed = asyncio.Event()

    class DelayedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"\x01\x02\x03\x04"
            await release.wait()
            yield b"\x05\x06"

        async def aclose(self):
            closed.set()

    client = httpx.AsyncClient(base_url=OPENROUTER_BASE_URL + "/", transport=httpx.MockTransport(
        lambda request: httpx.Response(200, headers={"content-type": "audio/pcm"}, stream=DelayedStream())))
    monkeypatch.setattr("openrouter_tts.httpx.AsyncClient", lambda **kwargs: client)
    tts = OpenRouterTTSService(api_key="test", model="test/model", voice="eve")
    tts._sample_rate = 24000
    audio = tts.run_tts("A streamed reply.", "stream-test")
    try:
        frame = await asyncio.wait_for(anext(audio), .5)
        assert isinstance(frame, TTSAudioRawFrame)
        assert frame.audio == b"\x01\x02\x03\x04"
        assert not release.is_set()  # The remaining audio has not been generated.
        await audio.aclose()
        assert closed.is_set()  # An interruption releases the provider connection.
    finally:
        release.set()
        await audio.aclose()
        await tts.cleanup()


async def test_slow_http_synthesis_does_not_end_before_first_audio(monkeypatch):
    """Regression for the 3-second idle timer closing a still-generating HTTP request."""
    import asyncio
    from pipecat.frames.frames import TTSSpeakFrame, TTSStartedFrame, TTSStoppedFrame
    from pipecat.tests.utils import run_test

    async def handle(request):
        await asyncio.sleep(3.3)
        return httpx.Response(200, headers={"content-type": "audio/pcm"}, content=b"\x01\x02" * 480)

    client = httpx.AsyncClient(base_url=OPENROUTER_BASE_URL + "/", transport=httpx.MockTransport(handle))
    monkeypatch.setattr("openrouter_tts.httpx.AsyncClient", lambda **kwargs: client)
    tts = OpenRouterTTSService(api_key="test-key", model="test/model", voice="eve")
    down, up = await run_test(tts, frames_to_send=[TTSSpeakFrame("A delayed narrated sentence.")])
    assert not any(isinstance(f, ErrorFrame) for f in [*down, *up])
    relevant = [type(f) for f in down if isinstance(f, (TTSStartedFrame, TTSAudioRawFrame, TTSStoppedFrame))]
    assert relevant == [TTSStartedFrame, TTSAudioRawFrame, TTSStoppedFrame]


async def synthesize(monkeypatch, response):
    requests = []

    def handle(request):
        requests.append(request)
        return response

    client = httpx.AsyncClient(
        base_url=OPENROUTER_BASE_URL + "/", transport=httpx.MockTransport(handle)
    )
    monkeypatch.setattr("openrouter_tts.httpx.AsyncClient", lambda **kwargs: client)
    tts = OpenRouterTTSService(api_key="test-key", model="test/model", voice="provider-voice")
    # Isolate synthesis from pipeline setup and its background tasks.
    tts._sample_rate = 24000
    try:
        frames = [frame async for frame in tts.run_tts("Hello Maya", "test-context")]
    finally:
        await tts.cleanup()
    return frames, requests


async def test_tts_stream_has_correct_request_audio_rate_and_context(monkeypatch):
    frames, requests = await synthesize(
        monkeypatch,
        httpx.Response(200, headers={"content-type": "audio/pcm"}, stream=AudioStream()),
    )
    assert len(requests) == 1
    assert str(requests[0].url) == OPENROUTER_BASE_URL + "/audio/speech"
    assert json.loads(requests[0].content) == {
        "model": "test/model",
        "input": "Hello Maya",
        "voice": "provider-voice",
        "response_format": "pcm",
    }
    assert all(isinstance(frame, TTSAudioRawFrame) for frame in frames)
    assert b"".join(frame.audio for frame in frames) == b"\x01\x02\x03\x04\x05\x06"
    assert all(
        (frame.sample_rate, frame.num_channels, frame.context_id) == (24000, 1, "test-context")
        for frame in frames
    )


@pytest.mark.parametrize(
    "status,content_type,body",
    [
        (401, "application/json", b'{"error":"private content"}'),
        (200, "application/json", b'{"error":"private content"}'),
        (200, "audio/mpeg", b"mp3 bytes"),
        (200, "audio/pcm", b""),
        (200, "audio/pcm", b"\x01"),
    ],
)
async def test_tts_rejects_errors_empty_or_non_pcm_output(monkeypatch, status, content_type, body):
    frames, _ = await synthesize(
        monkeypatch, httpx.Response(status, headers={"content-type": content_type}, content=body)
    )
    assert len(frames) == 1 and isinstance(frames[0], ErrorFrame)
    assert "private content" not in frames[0].error
