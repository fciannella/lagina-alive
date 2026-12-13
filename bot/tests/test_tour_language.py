import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection

from tour import TourGate
from tour_knowledge import TourState, TOUR, LANGUAGES, STOPS
from tour_language import TourLanguage, TourIntent, parse_intent, RETRY, ACTIONS
from tour_narration import TourNarrator
from tour_echo import sounds_like_echo


def state(language="it", **world):
    result = TourState()
    result.language = language
    result.world = dict(active=True, session=1, leg=2, stop="altar", phase="walking", paused=False, **world)
    return result


@pytest.mark.parametrize("language", LANGUAGES)
def test_entire_session_uses_one_language(language, monkeypatch):
    monkeypatch.setenv("TOUR_LANGUAGE", language)
    s = TourState()
    assert s.language == language
    assert f"SESSION LANGUAGE: {LANGUAGES[language]} ({language})" in s.prompt()
    assert "Match the visitor's language" not in s.prompt()
    assert language in RETRY
    assert "Keyboard T" not in s.prompt() and "placeholder guide body" not in s.prompt()
    # Instruction to stay in character remains in the prompt; scripts contain no UI tutorial.
    for script in [TOUR["welcome"], *[v["narration"] for v in STOPS.values()],
                   TOUR["translations"]["it"]["welcome"], *TOUR["translations"]["it"]["stops"].values()]:
        assert not any(word in script.lower() for word in ["virtual", "avatar", "game", "keyboard", "say next stop", "di' prossimo stop"])


@pytest.mark.parametrize("data", [
    {"action": "visit", "destination": "altar", "question": True, "confidence": 1},
    {"action": "visit", "destination": "secret_tunnel", "question": False, "confidence": 1},
    {"action": "skip", "question": False, "confidence": .7},
    {"action": "delete", "question": False, "confidence": 1},
    {"action": "next", "question": "false", "confidence": 1},
    {"action": "next", "question": False, "confidence": "1"},
])
def test_intent_cannot_bypass_command_validation(data):
    assert parse_intent(data, "it").command is None


def test_next_and_explicit_skip_are_distinct_intents():
    for action in ("next", "skip", "resume"):
        result = parse_intent(dict(language="fr", action=action, question=False, confidence=.99), "it")
        assert result.language == "fr" and result.command == ACTIONS[action]
    assert parse_intent(dict(language="arbitrary", action="language", question=False, confidence=1), "it").language == "it"


@pytest.mark.asyncio
async def test_borrowed_short_command_keeps_language_and_no_network():
    lang = TourLanguage(api_key="test", model="test")
    lang._complete = AsyncMock()
    try:
        assert (await lang.interpret("Next stop", "fr")) == TourIntent("fr", "Next stop", False)
        lang._complete.assert_not_awaited()
    finally:
        await lang.close()


@pytest.mark.asyncio
async def test_router_failure_cannot_move_visitor():
    lang = TourLanguage(api_key="test", model="test")
    lang._complete = AsyncMock(side_effect=TimeoutError)
    try:
        assert (await lang.interpret("Was würde man hier tun?", "de")) == TourIntent("de")
    finally:
        await lang.close()


@pytest.mark.asyncio
async def test_language_switch_reaches_question_prompt_and_keeps_pending_destination():
    s = state()
    lang = AsyncMock(); lang.interpret.return_value = TourIntent("fr")
    gate = TourGate(s, lang); gate.send = AsyncMock(); gate.push_frame = AsyncMock()
    ctx = LLMContext([{"role": "assistant", "content": "Una risposta in italiano."},
                      {"role": "user", "content": "Réponds en français. Pourquoi cet autel ?"}])
    await gate.process_frame(LLMContextFrame(ctx), FrameDirection.DOWNSTREAM)
    assert s.language == "fr" and s.world["stop"] == "altar" and s.world["leg"] == 2
    assert "SESSION LANGUAGE: French (fr)" in ctx.get_messages()[0]["content"]
    gate.send.assert_awaited_once_with({"type": "tour-question"})
    gate.push_frame.assert_awaited_once()


@pytest.mark.asyncio
async def test_compound_language_and_continue_updates_language_before_command():
    s = state("en")
    lang = AsyncMock(); lang.interpret.return_value = TourIntent("it", "continue the tour", False)
    gate = TourGate(s, lang); gate.send = AsyncMock(); gate.push_frame = AsyncMock()
    ctx = LLMContext([{"role": "user", "content": "Continuiamo in italiano"}])
    await gate.process_frame(LLMContextFrame(ctx), FrameDirection.DOWNSTREAM)
    assert s.language == "it"
    gate.send.assert_awaited_once_with({"type": "tour-command", "text": "continue the tour"})
    gate.push_frame.assert_not_awaited()


@pytest.mark.asyncio
async def test_every_automatic_message_is_localized_and_cached():
    lang = TourLanguage(api_key="test", model="test")
    lang._complete = AsyncMock(return_value="Paroles traduites.")
    try:
        for key in ("welcome", "blocked", "complete", "language_changed"):
            s = state("fr")
            text = s.narrative() if key == "welcome" else s.message(key)
            assert await lang.localize(text, "fr") == "Paroles traduites."
            assert await lang.localize(text, "fr") == "Paroles traduites."
        assert lang._complete.await_count == 4
    finally:
        await lang.close()


@pytest.mark.asyncio
async def test_delayed_translation_is_cancelled_by_question_or_language_change():
    s = state("fr"); s.world["phase"] = "arrived"
    started = asyncio.Event(); release = asyncio.Event()
    async def translate(*args):
        started.set(); await release.wait(); return "Voici l'autel."
    lang = AsyncMock(); lang.localize.side_effect = translate
    queue, send = AsyncMock(), AsyncMock()
    narrator = TourNarrator(s, lang, queue, send)
    narrator.say("The altar.", "arrived")
    await started.wait()
    narrator.cancel(); s.language = "de"; release.set()
    await narrator.close()
    queue.assert_not_awaited(); send.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_translation_never_completes_stop_or_falls_back_to_english():
    s = state("fr"); s.world["phase"] = "arrived"
    lang = AsyncMock(); lang.localize.side_effect = TimeoutError
    queue, send = AsyncMock(), AsyncMock()
    narrator = TourNarrator(s, lang, queue, send)
    narrator.say("The altar.", "arrived"); await narrator.pending
    assert queue.call_args.args[0].text == RETRY["fr"]
    send.assert_not_awaited()
    await narrator.close()


@pytest.mark.asyncio
async def test_introduction_tag_identifies_exact_visit_before_speech():
    s = state(); s.world["phase"] = "arrived"
    lang = AsyncMock(); lang.localize.return_value = "Questo è l'altare."
    queue, send = AsyncMock(), AsyncMock()
    narrator = TourNarrator(s, lang, queue, send)
    narrator.say(s.narrative("altar"), "replay"); await narrator.pending
    send.assert_awaited_once_with({"type": "tour-narration", "session": 1, "leg": 2})
    assert queue.call_args.args[0].text == "Questo è l'altare."
    await narrator.close()


def test_replay_uses_current_language_on_same_visit():
    s = state("en")
    data = dict(s.world, seq=1, event="arrived", phase="arrived")
    assert s.update(data) == STOPS["altar"]["narration"]
    s.set_language("it")
    assert s.update(dict(data, seq=2, event="question")) is None
    assert s.update(dict(data, seq=3, event="replay")) == TOUR["translations"]["it"]["stops"]["altar"]
    assert s.world["leg"] == 2


@pytest.mark.parametrize("question", ["Pourquoi les gens venaient ici", "Warum kamen die Menschen hierher",
    "¿Por qué venía la gente?", "Quem vinha aqui", "Burada kim yaşıyordu", "Что здесь происходило"])
def test_multilingual_questions_are_preserved_by_echo_guard(question):
    assert not sounds_like_echo(question, [question + " some more words"], interim=True)
