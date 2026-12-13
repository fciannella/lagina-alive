"""Explicit live-provider regression check; no Unreal movement or TTS is sent.

uv run evaluate_movement_planner.py --world /tmp/lagina-planner-world.json
Uses bot/.env. Results contain test utterances and decisions, never credentials.
"""

import argparse
import asyncio
import copy
import json
import time
from pathlib import Path

from avatar_controls import EXPLORATION, LAYOUT
from config import OPENROUTER_MODEL, env_value, load_environment, require
from movement_planner import MovementPlanner, validate_plan
from tour_knowledge import TourState
from tour_language import TourLanguage


def world_for(scene, native=None):
    world = (
        copy.deepcopy(native)
        if native
        else {
            "seq": 1,
            "epoch": 0,
            "tour_active": False,
            "heading_degrees": 180,
            "view": "first_person",
            "position_m": [-3.5, 0, 1.5],
            "navigation_ready": True,
            "targets": [
                {"id": t["id"], "name": t["name"], "description": t.get("description", t["name"])}
                for t in [*LAYOUT["landmarks"], *EXPLORATION["targets"]]
            ],
        }
    )
    world["motion"] = {
        "moving": scene == "moving",
        "kind": "navigation" if scene == "moving" else "idle",
        "destination": "altar" if scene == "moving" else "",
        "gait": "walk",
    }
    world["area"] = {
        "id": "cella",
        "name": "Inner chamber",
        "enclosed": True,
        "exits": ["cella_exit", "temple_exit"],
    }
    if scene in ("court", "altar"):
        world["area"] = {
            "id": "court",
            "name": "Open sanctuary court",
            "enclosed": False,
            "exits": [],
        }
        world["position_m"] = [35, -6, 0] if scene == "altar" else [25, 10, 0]
    return world


async def evaluate(args):
    load_environment()
    language = TourLanguage(
        api_key=require("OPENROUTER_API_KEY"), model=env_value("OPENROUTER_MODEL", OPENROUTER_MODEL)
    )
    cases = json.loads(
        (Path(__file__).parent / "tests/fixtures/movement_requests.json").read_text()
    )
    if args.only:
        cases = [case for i, case in enumerate(cases) if i in args.only]
    native = json.loads(Path(args.world).read_text()) if args.world else None
    semaphore = asyncio.Semaphore(3)

    async def check(case):
        async with semaphore:
            state = TourState()
            state.language = case["language"]
            planner = MovementPlanner(state, language, None, None)
            world = world_for(case["scene"], native)
            started = time.monotonic()
            raw = await planner.interpret(case["text"], world, case["memory"])
            plan = validate_plan(raw, world)
            ok = bool(
                plan and plan["kind"] == case["kind"] and plan["language"] == case["language"]
            )
            if ok and case["kind"] == "actions":
                ok = len(plan["actions"]) == len(case["expected"]) and all(
                    all(actual.get(k) == v for k, v in expected.items())
                    for actual, expected in zip(plan["actions"], case["expected"], strict=True)
                )
            result = {
                "utterance": case["text"],
                "passed": ok,
                "seconds": round(time.monotonic() - started, 3),
                "expected": case["expected"],
                "decision": plan or raw,
            }
            print(json.dumps(result, ensure_ascii=False), flush=True)
            return result

    try:
        results = await asyncio.gather(*(check(case) for case in cases))
    finally:
        await language.close()
    Path(args.output).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(f"{sum(r['passed'] for r in results)}/{len(results)} live cases passed")
    return all(r["passed"] for r in results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--world", help="Optional snapshot exported by Lagina.Controls.MovementPlanner"
    )
    parser.add_argument("--only", type=int, nargs="+", help="Fixture indices to rerun")
    parser.add_argument("--output", default="/tmp/lagina-movement-evaluation.json")
    raise SystemExit(0 if asyncio.run(evaluate(parser.parse_args())) else 1)
