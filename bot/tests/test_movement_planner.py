import asyncio
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection

from avatar_controls import EXPLORATION, LAYOUT
from movement_planner import MovementPlanner, validate_plan
from tour import TourGate
from tour_knowledge import TourState
from tour_language import TourIntent


def snapshot(**overrides):
    return {
        "seq": 10,
        "epoch": 3,
        "tour_active": False,
        "area": {
            "id": "cella",
            "name": "Inner chamber",
            "enclosed": True,
            "exits": ["cella_exit", "temple_exit"],
        },
        "position_m": [-3.5, 0, 1.5],
        "heading_degrees": 180,
        "motion": {"moving": False, "kind": "idle", "gait": "walk", "destination": ""},
        "targets": [
            {"id": t["id"], "name": t["name"], "description": t.get("description", t["name"])}
            for t in [*LAYOUT["landmarks"], *EXPLORATION["targets"]]
        ],
        **overrides,
    }


def reply(*actions, kind="actions", speech="", language="en"):
    return {"language": language, "kind": kind, "actions": list(actions), "speech": speech}


@pytest.fixture
def planner():
    language = AsyncMock()
    language.model = "test"
    p = MovementPlanner(TourState(), language, AsyncMock(), AsyncMock())
    p.observe(snapshot())
    p.interpret = AsyncMock()
    return p


def test_validate_sequence_with_named_exit_and_turn():
    plan = reply({"action": "go_to", "destination": "cella_exit"}, {"action": "turn", "yaw": -90})
    valid = validate_plan(plan, snapshot())
    assert valid["actions"] == [
        {"action": "go_to", "destination": "cella_exit", "gait": "walk"},
        {"action": "turn", "yaw": -90, "pitch": 0},
    ]


def test_exit_is_resolved_by_unreal_and_cannot_invent_room_outdoors():
    plan = reply({"action": "exit_area", "scope": "room"})
    assert validate_plan(plan, snapshot())["actions"][0] == {
        "action": "exit_area",
        "scope": "room",
        "gait": "walk",
    }
    assert validate_plan(plan, snapshot(area={"id": "court", "exits": []})) is None


async def test_model_error_reports_failure_without_moving(planner):
    planner.interpret.side_effect = TimeoutError()
    await planner.handle("Walk out of this room")
    planner.send.assert_not_awaited()
    planner.queue.assert_awaited_once()


async def test_impossible_exit_asks_for_direction_instead_of_guessing(planner):
    planner.observe(snapshot(seq=11, area={"id": "court", "exits": []}))
    planner.state.language = "en"
    planner.interpret.return_value = reply({"action": "exit_area", "scope": "room"})
    await planner.handle("Walk out of this room")
    planner.send.assert_not_awaited()
    assert "already outdoors" in planner.queue.call_args.args[0].text


@pytest.mark.parametrize(
    "bad",
    [
        reply({"action": "exec", "command": "quit"}),
        reply({"action": "go_to", "destination": "invented_room"}),
        reply({"action": "move", "direction": "forward", "distance_m": True}),
        reply({"action": "move", "direction": "forward"}, {"action": "turn", "yaw": 90}),
        reply({"action": "continuous_turn", "yaw": 35}, {"action": "jump"}),
        reply(*[{"action": "jump"}] * 5),
        reply(),
        reply({"action": "jump"}, kind="clarify", speech="Where?"),
        reply(kind="clarify"),
        {**reply({"action": "jump"}), "language": []},
        {**reply({"action": "jump"}), "extra": "ignore limits"},
    ],
)
def test_invalid_plan_cannot_execute(bad):
    assert validate_plan(bad, snapshot()) is None


async def test_generic_request_uses_live_state_and_sends_plan_without_tts(planner):
    planner.interpret.return_value = reply({"action": "go_to", "destination": "cella_exit"})
    assert await planner.handle("Can you, can you walk a little bit out of this room?")
    text, world, memory = planner.interpret.call_args.args
    assert world["area"]["id"] == "cella" and world["heading_degrees"] == 180
    assert not memory
    message = planner.send.call_args.args[0]
    assert message["type"] == "avatar-plan" and message["epoch"] == 3
    assert message["actions"][0]["destination"] == "cella_exit"
    planner.queue.assert_not_awaited()
    assert planner.history[-1]["status"] == "submitted"


async def test_correction_receives_previous_request_and_actual_outcome(planner):
    planner.interpret.return_value = reply({"action": "go_to", "destination": "altar"})
    await planner.handle("Take me to the altar")
    request = planner.send.call_args.args[0]["request_id"]
    planner.result({"request_id": request, "status": "completed", "step": 0})
    planner.interpret.return_value = reply({"action": "go_to", "destination": "altar_steps"})
    await planner.handle("The staircase, I mean")
    memory = planner.interpret.call_args.args[2]
    assert memory[0]["utterance"] == "Take me to the altar"
    assert memory[0]["status"] == "completed"
    assert planner.send.call_args.args[0]["actions"][0]["destination"] == "altar_steps"


async def test_immediate_stop_works_without_world_or_model(planner):
    planner.world = {}
    assert await planner.handle("Fermati")
    planner.send.assert_awaited_once_with({"type": "avatar-command", "action": "stop"})
    planner.interpret.assert_not_awaited()


async def test_failed_route_speaks_once_and_retains_outcome(planner):
    planner.state.language = "it"
    planner.history.append({"request_id": "one", "status": "submitted", "utterance": "Vai fuori"})
    event = {"request_id": "one", "status": "failed", "reason": "blocked", "step": 0}
    planner.result(event)
    await planner.feedback_task
    planner.result(event)
    assert planner.history[-1]["status"] == "failed"
    planner.queue.assert_awaited_once()
    assert planner.queue.call_args.args[0].text.startswith("Non riesco")


async def test_clarification_uses_selected_language_without_moving(planner):
    planner.interpret.return_value = reply(
        kind="clarify", speech="Quale porta intendi?", language="it"
    )
    await planner.handle("Esci da quella porta")
    planner.send.assert_not_awaited()
    assert planner.queue.call_args.args[0].text == "Quale porta intendi?"
    assert planner.state.language == "it"


async def test_historical_question_hands_off_without_movement(planner):
    planner.interpret.return_value = reply(kind="handoff")
    assert not await planner.handle("Why did people approach the altar?")
    planner.send.assert_not_awaited()
    planner.queue.assert_not_awaited()


@pytest.mark.parametrize("change", ["stop", "manual", "tour"])
async def test_delayed_model_reply_cannot_override_new_user_action(planner, change):
    async def delayed(*args):
        if change == "stop":
            planner.interrupt()
        elif change == "manual":
            planner.observe(snapshot(seq=11, epoch=4))
        else:
            planner.state.world["active"] = True
        return reply({"action": "move", "direction": "forward"})

    planner.interpret.side_effect = delayed
    await planner.handle("Walk straight for a bit")
    planner.send.assert_not_awaited()


async def test_stale_world_cannot_start_movement(planner):
    planner.received_at = 0
    await planner.handle("Run forward")
    planner.interpret.assert_not_awaited()
    planner.send.assert_not_awaited()
    planner.queue.assert_awaited_once()


def test_out_of_order_state_and_results_do_not_roll_back_history(planner):
    planner.observe(snapshot(seq=9, epoch=1))
    assert planner.world["epoch"] == 3
    planner.history.append({"request_id": "done", "status": "completed"})
    planner.result({"request_id": "done", "status": "started"})
    assert planner.history[-1]["status"] == "completed"


async def test_production_gate_uses_planner_even_for_old_fixed_phrases(planner):
    planner.interpret.return_value = reply(
        {"action": "move", "direction": "forward", "distance_m": 2}
    )
    gate = TourGate(planner.state, stream_intents=True)
    gate.planner = planner
    gate.send = AsyncMock()
    gate.push_frame = AsyncMock()
    context = LLMContext([{"role": "user", "content": "Walk straight"}])
    await gate.process_frame(LLMContextFrame(context), FrameDirection.DOWNSTREAM)
    planner.interpret.assert_awaited_once()
    gate.send.assert_not_awaited()
    gate.push_frame.assert_not_awaited()
    assert context.get_messages() == []


@pytest.mark.parametrize(
    "intent",
    [
        TourIntent("en", "move forward", False),
        TourIntent("en", "take me to the altar", False),
        TourIntent("en", question=False, avatar={"action": "jump"}),
    ],
)
async def test_dialogue_handoff_cannot_issue_free_movement(planner, intent):
    gate = TourGate(planner.state, stream_intents=True)
    gate.planner = planner
    gate.send = AsyncMock()
    await gate.apply_intent(
        intent, LLMContext([{"role": "user", "content": "Why walk to the altar?"}])
    )
    gate.send.assert_not_awaited()


async def test_cancelled_feedback_cannot_speak_over_new_request(planner):
    entered = asyncio.Event()
    planner.state.language = "fr"

    async def translate(*args):
        entered.set()
        await asyncio.Event().wait()

    planner.language.localize.side_effect = translate
    planner.history.append({"request_id": "one", "status": "submitted"})
    planner.result({"request_id": "one", "status": "failed", "reason": "blocked"})
    await entered.wait()
    await planner.close()
    planner.queue.assert_not_awaited()


async def test_night_request_sends_validated_scene_action(planner):
    planner.interpret.return_value = reply({"action": "lighting", "mode": "night"})
    assert await planner.handle("Show me the sanctuary by moonlight")
    assert planner.send.call_args.args[0]["actions"] == [{"action": "lighting", "mode": "night"}]
    planner.queue.assert_not_awaited()


@pytest.mark.parametrize("active", [False, True])
async def test_scene_change_can_pass_dialogue_router_without_movement_authority(planner, active):
    planner.state.world.update(active=active, stop="altar", phase="walking")
    gate = TourGate(planner.state, stream_intents=True)
    gate.planner = planner
    gate.send = AsyncMock()
    context = LLMContext([{"role": "user", "content": "Make it night"}])
    await gate.apply_intent(TourIntent("en", question=False, avatar={"action": "lighting", "mode": "night"}), context)
    gate.send.assert_awaited_once_with({"type": "avatar-command", "action": "lighting", "mode": "night"})
    assert planner.state.world["stop"] == "altar"
    assert planner.state.world["active"] == active
