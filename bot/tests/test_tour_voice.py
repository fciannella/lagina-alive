import os

import pytest
from pipecat.services.cartesia.tts import CartesiaTTSService

from openrouter_stt import OpenRouterSTTService
from openrouter_tts import OpenRouterTTSService
from services import FluxSTTService, RoomAssemblyAISTTService
from tour_voice import TourVoiceSettings


@pytest.fixture
def voice_env(monkeypatch):
    prefixes = ("LAGINA_", "OPENROUTER_", "ASSEMBLYAI_", "DEEPGRAM_", "CARTESIA_", "TTS_VOICE_")
    for name in list(os.environ):
        if name.startswith(prefixes):
            monkeypatch.delenv(name)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter")
    return monkeypatch


def test_current_guide_defaults(voice_env):
    settings = TourVoiceSettings.from_env()
    assert (settings.stt_provider, settings.stt_model) == (
        "openrouter", "google/gemini-3.1-flash-lite",
    )
    assert (settings.tts_provider, settings.tts_model, settings.tts_voice) == (
        "openrouter", "x-ai/grok-voice-tts-1.0", "eve",
    )
    assert "test-openrouter" not in repr(settings)


@pytest.mark.parametrize(
    ("stt", "stt_key", "stt_type"),
    [
        ("openrouter", "OPENROUTER_API_KEY", OpenRouterSTTService),
        ("assemblyai", "ASSEMBLYAI_API_KEY", RoomAssemblyAISTTService),
        ("deepgram", "DEEPGRAM_API_KEY", FluxSTTService),
    ],
)
@pytest.mark.parametrize(
    ("tts", "tts_type"), [("openrouter", OpenRouterTTSService), ("cartesia", CartesiaTTSService)],
)
async def test_mixing_providers_only_requires_selected_credentials(
    voice_env, stt, stt_key, stt_type, tts, tts_type,
):
    voice_env.setenv("LAGINA_STT_PROVIDER", stt)
    voice_env.setenv("LAGINA_TTS_PROVIDER", tts)
    voice_env.setenv(stt_key, "test-selected-asr")
    if tts == "cartesia":
        voice_env.setenv("CARTESIA_API_KEY", "test-cartesia")
        voice_env.setenv("LAGINA_CARTESIA_VOICE_ID", "test-cartesia-guide")
    settings = TourVoiceSettings.from_env()
    stt_service, tts_service = settings.build_stt(), settings.build_tts()
    try:
        assert isinstance(stt_service, stt_type)
        assert isinstance(tts_service, tts_type)
        assert stt_service._settings.model == settings.stt_model
        assert tts_service._settings.voice == settings.tts_voice
    finally:
        await stt_service.cleanup()
        await tts_service.cleanup()


@pytest.mark.parametrize(
    ("setting", "value", "missing"),
    [
        ("LAGINA_STT_PROVIDER", "typo", "LAGINA_STT_PROVIDER"),
        ("LAGINA_TTS_PROVIDER", "typo", "LAGINA_TTS_PROVIDER"),
        ("LAGINA_STT_PROVIDER", "assemblyai", "ASSEMBLYAI_API_KEY"),
        ("LAGINA_STT_PROVIDER", "deepgram", "DEEPGRAM_API_KEY"),
        ("LAGINA_TTS_PROVIDER", "cartesia", "CARTESIA_API_KEY"),
    ],
)
def test_configuration_errors_name_the_setting(voice_env, setting, value, missing):
    voice_env.setenv(setting, value)
    with pytest.raises(RuntimeError, match=missing):
        TourVoiceSettings.from_env()


def test_encounter_voices_belong_to_selected_provider(voice_env):
    voice_env.setenv("TTS_VOICE_GOATHERD", "rex")
    assert TourVoiceSettings.from_env().voice_for("goatherd", "leo") == "rex"
    voice_env.setenv("LAGINA_TTS_PROVIDER", "cartesia")
    voice_env.setenv("CARTESIA_API_KEY", "test-cartesia")
    with pytest.raises(RuntimeError, match="LAGINA_CARTESIA_VOICE_ID"):
        TourVoiceSettings.from_env()
    voice_env.setenv("LAGINA_CARTESIA_VOICE_ID", "test-cartesia-guide")
    assert TourVoiceSettings.from_env().voice_for("goatherd", "leo") == "test-cartesia-guide"
    voice_env.setenv("LAGINA_CARTESIA_VOICE_GOATHERD", "test-cartesia-goatherd")
    assert TourVoiceSettings.from_env().voice_for("goatherd", "leo") == "test-cartesia-goatherd"
