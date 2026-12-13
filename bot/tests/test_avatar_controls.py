import json
from unittest.mock import AsyncMock

import pytest
from openai.types.chat import ChatCompletionChunk
from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.openrouter.llm import OpenRouterLLMService

from avatar_controls import AVATAR_SCHEMA, immediate_avatar, validate_avatar
from tour import TourGate
from tour_knowledge import ROOT, TourState
from tour_language import TourIntent, parse_intent
from tour_response import REPLY_SCHEMA, ResponseHeader, TourResponseService


@pytest.mark.parametrize(
    "phrase,expected",
    [
        (
            "Run forward!",
            {"action": "move", "direction": "forward", "gait": "run", "distance_m": 0},
        ),
        (
            "Please walk forward 2.5 metres",
            {"action": "move", "direction": "forward", "gait": "walk", "distance_m": 2.5},
        ),
        ("Step left", {"action": "move", "direction": "left", "gait": "walk", "distance_m": 0.6}),
        (
            "Run backward right",
            {"action": "move", "direction": "backward_right", "gait": "run", "distance_m": 0},
        ),
        ("Turn right 45 degrees", {"action": "turn", "yaw": 45, "pitch": 0}),
        ("Look a little left", {"action": "turn", "yaw": -15, "pitch": 0}),
        ("Keep looking up", {"action": "continuous_turn", "yaw": 0, "pitch": 20}),
        ("Run to the altar", {"action": "go_to", "destination": "altar", "gait": "run"}),
        (
            "Walk to the north colonnade",
            {"action": "go_to", "destination": "north", "gait": "walk"},
        ),
        ("Face the temple", {"action": "face", "destination": "temple"}),
        (
            "Corri avanti",
            {"action": "move", "direction": "forward", "gait": "run", "distance_m": 0},
        ),
        ("Corri all'altare", {"action": "go_to", "destination": "altar", "gait": "run"}),
        ("Portami al colonnato nord", {"action": "go_to", "destination": "north", "gait": "walk"}),
        ("Jump", {"action": "jump"}),
        ("Release the mouse", {"action": "pointer", "mode": "release"}),
        ("Resume mouse look", {"action": "pointer", "mode": "capture"}),
        ("Hide controls", {"action": "help", "mode": "hide"}),
        ("Next detail", {"action": "detail", "mode": "next", "index": 0}),
    ],
)
def test_fast_controls(phrase, expected):
    assert immediate_avatar(phrase)[0] == expected


@pytest.mark.parametrize(
    "phrase",
    [
        "Why did people run to the altar?",
        "Don't run forward",
        "Non correre avanti",
        'He said "run forward"',
        '"Run forward"',
        "'run forward'",
        "'run forward'.",
        "Run forward -5 metres",
        "Turn left -30 degrees",
        "If I run forward what happens?",
        "Walk to the altar and explain the ritual",
        "Run forward 900 metres",
        "Turn left 900 degrees",
        "Take me to the altar when I say so",
        "Look at the temple and tell me its history",
        "The first person I met",
        "Show me evidence about the temple",
    ],
)
def test_questions_negations_quotes_and_unsupported_requests_never_fast_route(phrase):
    assert immediate_avatar(phrase) is None


@pytest.mark.parametrize(
    "phrase",
    [
        "Stop",
        "fermati",
        "detente",
        "arrête",
        "stopp",
        "pare",
        "dur",
        "остановись",
        "توقف",
        "停下",
        "止まって",
        "멈춰",
        "रुको",
        "dừng lại",
    ],
)
def test_multilingual_stop_is_immediate(phrase):
    assert immediate_avatar(phrase) == ({"action": "stop"}, None)


def test_wire_contract_matches_native_test_cases():
    cases = json.loads((ROOT / "Source/PipecatRoom/Tests/AvatarCommandCases.json").read_text())
    for case in cases:
        assert (validate_avatar(case["command"]) is not None) == case["valid"], case
    assert REPLY_SCHEMA["properties"]["avatar"] == AVATAR_SCHEMA


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "45", -181, 181, 10**1000])
def test_invalid_rotation_never_reaches_unreal(bad):
    assert validate_avatar({"action": "turn", "yaw": bad}) is None


async def test_free_command_is_sent_once_without_llm_or_tts():
    state = TourState()
    gate = TourGate(state, AsyncMock(), stream_intents=True)
    gate.send = AsyncMock()
    gate.push_frame = AsyncMock()
    context = LLMContext([{"role": "user", "content": "Run forward 3 metres"}])
    await gate.process_frame(LLMContextFrame(context), FrameDirection.DOWNSTREAM)
    gate.send.assert_awaited_once_with(
        {
            "type": "avatar-command",
            "action": "move",
            "direction": "forward",
            "gait": "run",
            "distance_m": 3,
        }
    )
    gate.language.interpret.assert_not_awaited()
    gate.push_frame.assert_not_awaited()
    assert context.get_messages() == []


async def test_delayed_free_command_cannot_override_a_started_tour():
    state = TourState()
    state.world.update(active=True, stop="altar", leg=3)
    gate = TourGate(state)
    gate.send = AsyncMock()
    context = LLMContext([{"role": "user", "content": "run forward"}])
    await gate.apply_intent(
        TourIntent(
            "en", question=False, avatar={"action": "move", "direction": "forward", "gait": "run"}
        ),
        context,
    )
    gate.send.assert_not_awaited()
    assert state.world["stop"] == "altar" and state.world["leg"] == 3


def test_nested_avatar_metadata_streams_without_becoming_speech():
    data = {
        "language": "fr",
        "question": False,
        "action": "avatar",
        "confidence": 1,
        "destination": "",
        "avatar": {"action": "move", "direction": "forward", "gait": "run", "distance_m": 5},
        "speech": "",
    }
    parser = ResponseHeader()
    headers = []
    speech = []
    for c in json.dumps(data):
        header, body = parser.feed(c)
        if header is not None:
            headers.append(header)
        speech.append(body)
    intent = parse_intent(headers[0], "en")
    assert intent.language == "fr" and intent.avatar == data["avatar"]
    assert "".join(speech) == ""
    assert parse_intent({**data, "question": True}, "en").avatar is None
    assert parse_intent({**data, "confidence": 0.5}, "en").avatar is None
    assert parse_intent({**data, "confidence": True}, "en").avatar is None


@pytest.mark.parametrize("action", [None, [], {}, 1])
def test_malformed_action_is_rejected(action):
    assert validate_avatar({"action": action}) is None


async def test_streamed_multilingual_command_reaches_wire_once_without_tts(monkeypatch):
    state = TourState()
    gate = TourGate(state, stream_intents=True)
    gate.send = AsyncMock()
    service = TourResponseService(gate=gate, api_key="test")
    context = LLMContext([{"role": "user", "content": "Corri avanti per cinque metri."}])
    avatar = {"action": "move", "direction": "forward", "gait": "run", "distance_m": 5}
    payload = {
        "language": "it",
        "question": False,
        "action": "avatar",
        "confidence": 1,
        "destination": "",
        "avatar": avatar,
        "speech": "",
    }

    async def chunks():
        for char in json.dumps(payload):
            yield ChatCompletionChunk(
                id="test",
                created=0,
                model="test",
                object="chat.completion.chunk",
                choices=[{"index": 0, "delta": {"content": char}}],
            )

    service.get_chat_completions = AsyncMock(return_value=chunks())
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    try:
        await service._process_context(context)
        gate.send.assert_awaited_once_with({"type": "avatar-command", **avatar})
        spoken.assert_not_awaited()
        assert state.language == "it"
        assert context.get_messages() == []
    finally:
        await service._client.close()
