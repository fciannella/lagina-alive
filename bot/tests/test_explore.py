"""Exploration works with its one speech key, independent of NPC providers."""
import os

import pytest
from pipecat.services.assemblyai.stt import AssemblyAISTTService

from explore import speech_service


@pytest.fixture
def speech_only(monkeypatch):
    for name in list(os.environ):
        if name.startswith(("ASSEMBLYAI_", "OPENROUTER_", "OPENAI_", "JEV_", "TTS_", "LLM_")):
            monkeypatch.delenv(name)
    return monkeypatch


def test_exploration_needs_no_conversation_credentials(speech_only):
    speech_only.setenv("ASSEMBLYAI_API_KEY", "test-key")
    service = speech_service()
    assert isinstance(service, AssemblyAISTTService)
    terms = service._settings.keyterms_prompt
    assert isinstance(terms, list) and "Lagina" in terms


@pytest.mark.parametrize("key", ["", "   "])
def test_missing_speech_key_points_to_the_local_config(speech_only, key):
    speech_only.setenv("ASSEMBLYAI_API_KEY", key)
    with pytest.raises(ValueError, match=r"ASSEMBLYAI_API_KEY.*bot/\.env"):
        speech_service()
