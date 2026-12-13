import json
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection

from tour import TourGate
from tour_knowledge import ROOT, TOUR, STOPS, AVATAR_COMMANDS, TourState, control, canonical_control
from tour_echo import TourEchoGuard, sounds_like_echo


@pytest.fixture(autouse=True)
def narration_language(monkeypatch):
    monkeypatch.setenv("TOUR_LANGUAGE", "en")


def test_italian_narration_and_commands(monkeypatch):
    monkeypatch.setenv("TOUR_LANGUAGE", "it")
    state=TourState()
    assert state.narrative().startswith("Benvenuto")
    assert set(TOUR["translations"]["it"]["stops"]) == set(STOPS)
    assert canonical_control("Prossimo stop.") == "next stop"
    assert canonical_control("Sì, continua il tour in italiano. Andiamo al prossimo stop.") == "next stop"
    assert canonical_control("Portami all'altare") == "take me to the altar"
    assert canonical_control("Perché andavano al tempio?") is None
    assert canonical_control("Non andare al tempio") is None
    assert canonical_control("Portami alla porta sud") == "take me to the south gateway"
    assert canonical_control("Andiamo all'ingresso sud") == "take me to the south gateway"
    assert canonical_control("Perché la porta sud ha tre colonne?") is None


def test_south_gateway_is_a_visit_and_questions_keep_the_pending_stop():
    assert control("Take me to the south gateway")
    assert not control("Why does the south gateway have three columns?")
    state=TourState()
    state.update(event(event="started"))
    state.update(event(2,leg=6,stop="south_gate",event="departed"))
    assert state.world["stop"]=="south_gate"
    assert state.update(event(3,leg=6,stop="south_gate",event="sync",paused=True)) is None
    assert state.update(event(4,leg=6,stop="south_gate",event="arrived",phase="arrived"))==STOPS['south_gate']['narration']


@pytest.mark.parametrize("transcript", ["Start the guided tour.", "Could you begin the tour?"])
async def test_final_tour_start_transcript_bypasses_free_walk_planner(transcript):
    gate = TourGate(TourState(), stream_intents=True)
    gate.planner = AsyncMock()
    gate.send = AsyncMock()
    context = LLMContext([{"role": "user", "content": transcript}])

    await gate.process_frame(LLMContextFrame(context), FrameDirection.DOWNSTREAM)

    gate.send.assert_awaited_once_with({"type": "tour-command", "text": transcript})
    gate.planner.handle.assert_not_awaited()


def event(seq=1, **changes):
    return dict(seq=seq, session=1, leg=1, active=True, paused=False,
                stop="entrance", phase="walking", event="sync", **changes) if not changes else {
        **event(seq), **changes}


def test_route_and_evidence_contract():
    layout = json.loads((ROOT / "Config/LaginaLayout.json").read_text())
    assert len(STOPS) == 9
    assert set(STOPS) == {l["id"] for l in layout["landmarks"]}
    assert len(AVATAR_COMMANDS) > 40 and "first person" in AVATAR_COMMANDS
    for item in [*TOUR["notes"], *STOPS.values()]:
        assert item["sources"] and set(item["sources"]) <= TOUR["sources"].keys()


@pytest.mark.parametrize("text", ["Start the guided tour!", "Could you please follow the guide?",
    "Next stop", "Take me to the altar", "Please switch to first-person view", "Stop!", "Go to the inner chamber"])
def test_explicit_commands(text):
    assert control(text)


@pytest.mark.parametrize("text", ["Why did people go to the temple?", "Who could enter the cella?",
    "Do not take me to the altar", "Don't move forward", "The first person I met was a priest",
    "What happened at the next stop?", "Did they take offerings to the altar?", "What is the altar?",
    "Show me the evidence for the ritual", "Was Hecate a goddess of witchcraft?"])
def test_questions_are_not_locomotion(text):
    assert not control(text)


def test_narrates_only_acknowledged_arrival_once_and_rejects_stale_updates():
    s = TourState()
    assert s.update(event(event="departed")) is None
    assert s.update(event(2, event="arrived", phase="walking")) is None
    assert s.update(event(3, event="arrived", phase="arrived")) == STOPS["entrance"]["narration"]
    assert s.update(event(4, event="arrived", phase="arrived")) is None
    assert s.update(event(2, event="departed", stop="altar")) is None
    assert s.world["stop"] == "entrance"
    assert s.update(event(5, leg=2, stop="imaginary", event="arrived", phase="arrived")) is None
    assert s.update(event(6, active=False, event="arrived", phase="arrived", leg=2)) is None


def test_revisiting_and_new_tours_can_narrate_again():
    s = TourState()
    assert s.update(event(event="started")) == TOUR["welcome"]
    assert s.update(event(2, event="started")) is None
    assert s.update(event(3, event="arrived", phase="arrived"))
    assert s.update(event(4, leg=3, event="arrived", phase="arrived"))
    assert s.update(event(5, session=2, event="started")) == TOUR["welcome"]


@pytest.mark.asyncio
async def test_question_reaches_llm_with_authoritative_state_and_bounded_history():
    state = TourState(); state.update(event(near="altar", near_distance_m=22))
    gate = TourGate(state); gate.send = AsyncMock(); gate.push_frame = AsyncMock()
    context = LLMContext([{"role": "user", "content": "Who was Hecate?"} for _ in range(30)])
    frame = LLMContextFrame(context)
    await gate.process_frame(frame, FrameDirection.DOWNSTREAM)
    gate.send.assert_awaited_once_with({"type": "tour-question"})
    gate.push_frame.assert_awaited_once()
    messages = context.get_messages()
    assert len(messages) == 25
    assert '"near_distance_m": 22' in messages[0]["content"]
    assert "not an ancient eyewitness" in messages[0]["content"]


@pytest.mark.asyncio
@pytest.mark.parametrize("active,text,command", [(False,"Who was Hecate?",False),
    (False,"start the guided tour",True),(True,"next stop",True),(True,"switch to first person",True)])
async def test_commands_and_inactive_chat_do_not_spend_llm_tokens(active,text,command):
    state = TourState();state.world["active"] = active
    gate = TourGate(state);gate.send = AsyncMock();gate.push_frame = AsyncMock()
    context = LLMContext([{"role": "user", "content": text}])
    await gate.process_frame(LLMContextFrame(context),FrameDirection.DOWNSTREAM)
    gate.push_frame.assert_not_awaited()
    assert context.get_messages() == []
    assert gate.send.await_count == int(command)


def test_echo_guard_keeps_questions_corrections_and_stop_available():
    ref = [TOUR["welcome"], "Hecate was the goddess honored at Lagina."]
    assert sounds_like_echo("Welcome to", ref, interim=True)
    assert sounds_like_echo("Welcome to Lagina. I'm the maid.", ref)
    assert sounds_like_echo("Hecate was the goddess honored at Lagina", ref)
    for text in ("Stop", "Hang on", "Who was Hecate?", "Where are we now in this moment?",
                 "Was Hecate the goddess honored at Lagina?", "Hecate was not only honored at Lagina"):
        assert not sounds_like_echo(text,ref,interim=True)


def test_italian_greeting_echo_survives_asr_word_boundary_errors():
    ref = ["Benvenuto a Lagina. Sono Thaleia. Vieni con me: esploreremo insieme il santuario di Ecate."]
    assert sounds_like_echo("Benvenuto alla Gina", ref, interim=True)
    assert sounds_like_echo("Benvenuto alla Gina, sono Thaleia.", ref)
    assert not sounds_like_echo("Benvenuto alla Gina?", ref)
    assert not sounds_like_echo("Non ho detto benvenuto alla Gina", ref)
    assert not sounds_like_echo("Parlami della processione delle chiavi", ref)


@pytest.mark.asyncio
async def test_echo_filter_only_applies_during_playback_or_its_short_tail():
    from pipecat.frames.frames import BotStartedSpeakingFrame, InterimTranscriptionFrame
    guard = TourEchoGuard();guard.push_frame = AsyncMock();guard.expect(TOUR["welcome"])
    frame = InterimTranscriptionFrame("Welcome to Lagina", "visitor", "now")
    await guard.process_frame(frame, FrameDirection.DOWNSTREAM)
    assert guard.push_frame.await_count == 1  # No playing audio: real visitor is never filtered.
    await guard.process_frame(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)
    guard.push_frame.reset_mock()
    await guard.process_frame(frame, FrameDirection.DOWNSTREAM)
    guard.push_frame.assert_not_awaited()
    await guard.process_frame(InterimTranscriptionFrame("Who was Hecate?", "visitor", "now"), FrameDirection.DOWNSTREAM)
    guard.push_frame.assert_awaited_once()
