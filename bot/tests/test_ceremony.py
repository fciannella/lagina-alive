"""The interpreter can stage scenery without stealing the guide's pending stop."""
from unittest.mock import AsyncMock

import pytest
from pipecat.processors.aggregators.llm_context import LLMContext

from avatar_controls import validate_avatar
from movement_planner import validate_plan
from tour import TourGate
from tour_knowledge import TourState
from tour_language import TourIntent


@pytest.mark.parametrize('command', [
    {'action':'procession','mode':'start'},
    {'action':'procession','mode':'pause'},
    {'action':'procession','mode':'resume'},
    {'action':'procession','mode':'stop'},
    {'action':'place_pomegranate','mode':'there','count':3},
    {'action':'place_pomegranate','mode':'altar','count':12},
    {'action':'undo_placement'},
])
async def test_ceremony_can_run_during_tour_without_changing_pending_stop(command):
    state=TourState()
    state.world.update(active=True,phase='walking',stop='altar',leg=4)
    gate=TourGate(state,stream_intents=True)
    gate.send=AsyncMock()
    gate.planner=object()
    context=LLMContext([{'role':'user','content':'Ceremony instruction'}])
    await gate.apply_intent(TourIntent('en',question=False,avatar=command),context)
    gate.send.assert_awaited_once_with({'type':'avatar-command',**command})
    assert (state.world['stop'],state.world['phase'],state.world['leg'])==('altar','walking',4)

@pytest.mark.parametrize('command', [
    {'action':'procession','mode':'skip'},
    {'action':'place_pomegranate','mode':'altar','count':0},
    {'action':'place_pomegranate','mode':'altar','count':13},
    {'action':'place_pomegranate','mode':'altar','count':1.5},
    {'action':'place_pomegranate','mode':'altar','count':True},
    {'action':'place_pomegranate','mode':'altar','count':float('nan')},
    {'action':'place_pomegranate','mode':'sky','count':1},
    {'action':'place_pomegranate','mode':'there','count':1,'asset':'arbitrary'},
    {'action':'undo_placement','all':True},
])
def test_unsupported_mutations_rejected(command):
    assert validate_avatar(command) is None

def test_placement_does_not_require_a_navigation_destination():
    plan={'language':'it','kind':'actions','speech':'','actions':[{'action':'place_pomegranate','mode':'there','count':2}]}
    assert validate_plan(plan,{'targets':[]})==plan
