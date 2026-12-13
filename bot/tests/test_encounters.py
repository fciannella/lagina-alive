import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pipecat.frames.frames import LLMContextFrame, InterruptionFrame, TTSUpdateSettingsFrame, TTSSpeakFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.openrouter.llm import OpenRouterLLMService
from encounters import PEOPLE, GREETINGS, RETURN_GREETINGS, ConversationMemory, EncounterRouter
from tour_knowledge import TourState, LANGUAGES, ROOT
from tour import TourGate
from tour_language import parse_intent
from tour_response import TourResponseService
from test_tour_response import chunks, chunk


def active_person(state, person='goatherd', seq=1):
    assert state.update_encounter({'seq': seq, 'person': person})
    state.changing_speaker = False


def test_every_person_has_an_individual_identity_and_supported_greeting():
    population = json.loads((ROOT/'Config/LaginaPopulation.json').read_text())
    assert set(PEOPLE) == {p['id'] for p in population['people']}
    assert len({p['name'] for p in PEOPLE.values()}) == len(PEOPLE)
    assert set(GREETINGS) == set(RETURN_GREETINGS) == set(LANGUAGES)
    assert all(p['voice'] in ('ara', 'rex', 'leo') for p in PEOPLE.values())


def test_unreal_alone_selects_known_people_and_rejects_stale_events_and_active_tours():
    s=TourState()
    for event in ({'seq': True, 'person':'goatherd'}, {'seq': 1,'person':'invented'}, {'seq': 1.5,'person':'goatherd'}):
        assert not s.update_encounter(event)
    active_person(s)
    assert s.can_speak()
    token=s.response_token()
    assert not s.update_encounter({'seq':1,'person':'court_visitor'})
    assert s.response_token()==token
    s.world['active']=True
    assert not s.update_encounter({'seq':2,'person':'court_visitor'})
    assert s.update_encounter({'seq':2,'person':''})
    assert not s.can_speak() # no speech until the old pipeline is drained


def test_prompt_is_person_specific_and_keeps_historical_limits():
    s=TourState();s.language='it';active_person(s)
    prompt=s.prompt()
    assert 'Philinos' in prompt and 'SESSION LANGUAGE: Italian' in prompt
    assert 'You are Thaleia' not in prompt
    assert 'HISTORICAL EVIDENCE:' in prompt and 'fictional' in prompt
    assert 'You cannot accompany' in prompt and 'never as Thaleia' in prompt


def test_individual_memories_survive_revisiting_without_leaking_between_people():
    c=LLMContext([{'role':'user','content':'My guide question'}]);m=ConversationMemory()
    m.switch(c,'goatherd','goatherd prompt')
    assert c.get_messages()==[{'role':'system','content':'goatherd prompt'}]
    c.add_messages([{'role':'user','content':'My name is Alex'},{'role':'assistant','content':'Hello Alex'}])
    m.switch(c,'court_visitor','visitor prompt')
    assert 'Alex' not in str(c.get_messages())
    c.add_message({'role':'user','content':'What brings you here?'})
    m.switch(c,'goatherd','new prompt')
    assert 'Alex' in str(c.get_messages()) and 'brings' not in str(c.get_messages())
    m.switch(c,'guide','guide prompt')
    assert c.get_messages()[-1]['content']=='My guide question'
    assert 'Alex' not in str(c.get_messages())


@pytest.mark.asyncio
async def test_handoff_drains_before_saving_heard_text_and_queues_voice_before_greeting():
    s=TourState();s.language='it';c=LLMContext([])
    worker=SimpleNamespace(queue_frame=AsyncMock(),flush_pipeline=AsyncMock(),rtvi=SimpleNamespace(send_server_message=AsyncMock()))
    async def drained():
        assert s.changing_speaker
        c.add_message({'role':'assistant','content':'Final words from guide'})
        return True
    worker.flush_pipeline.side_effect=drained
    r=EncounterRouter(s,c,worker,Mock(),voice_for=lambda _, default: default)
    await r.update({'seq':1,'person':'goatherd'})
    frames=[x.args[0] for x in worker.queue_frame.await_args_list]
    assert [type(f) for f in frames]==[InterruptionFrame,TTSUpdateSettingsFrame,TTSSpeakFrame]
    assert frames[1].delta.voice=='leo' and 'Philinos' in frames[2].text and 'Salve' in frames[2].text
    assert 'Final words' not in str(c.get_messages())
    assert r.memory.histories['guide'][-1]['content']=='Final words from guide'
    worker.rtvi.send_server_message.assert_awaited_with({'type':'encounter-ready','seq':1,'person':'goatherd'})
    worker.queue_frame.reset_mock()
    await r.update({'seq':1,'person':'goatherd'})
    worker.queue_frame.assert_not_awaited() # periodic sync must not cut off speech/repeat greetings


@pytest.mark.asyncio
async def test_failed_drain_retries_same_revision_without_acknowledging_or_changing_memory():
    s=TourState();c=LLMContext([{'role':'user','content':'guide question'}])
    w=SimpleNamespace(queue_frame=AsyncMock(),flush_pipeline=AsyncMock(side_effect=[False,True]),rtvi=SimpleNamespace(send_server_message=AsyncMock()))
    r=EncounterRouter(s,c,w,Mock(),voice_for=lambda _, default: default);data={'seq':1,'person':'goatherd'}
    await r.update(data)
    w.rtvi.send_server_message.assert_not_awaited()
    assert not s.can_speak() and r.memory.key=='guide'
    await r.update(data)
    assert s.can_speak() and r.memory.key=='goatherd'
    w.rtvi.send_server_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_person_answers_without_an_active_tour_using_existing_streaming_gate(monkeypatch):
    s=TourState();active_person(s);g=TourGate(s,stream_intents=True);g.send=AsyncMock();g.push_frame=AsyncMock()
    c=LLMContext([{'role':'user','content':'What do you do here?'}])
    await g.process_frame(LLMContextFrame(c),FrameDirection.DOWNSTREAM)
    assert 'Philinos' in c.get_messages()[0]['content']
    g.push_frame.assert_awaited_once();g.send.assert_not_awaited()
    llm=TourResponseService(gate=g,api_key='test')
    llm.get_chat_completions=AsyncMock(return_value=chunks('{"language":"it","question":true}\nMi occupo delle capre qui fuori.'))
    spoken=AsyncMock();monkeypatch.setattr(OpenRouterLLMService,'_push_llm_text',lambda self,t:spoken(t))
    try:
        await llm._process_context(c)
        spoken.assert_awaited_once_with('Mi occupo delle capre qui fuori.')
        assert s.language=='it' and not s.world['active']
    finally: await llm._client.close()


@pytest.mark.asyncio
async def test_departing_person_cannot_finish_old_speech_or_execute_delayed_command(monkeypatch):
    s=TourState();active_person(s);g=TourGate(s,stream_intents=True);g.send=AsyncMock()
    c=LLMContext([{'role':'user','content':'Goodbye'}]);llm=TourResponseService(gate=g,api_key='test')
    async def delayed():
        yield chunk('{"language":"en","question":false,"action":')
        active_person(s,'court_visitor',2)
        yield chunk('"start","confidence":1,"destination":"","speech":"hello"}')
    llm.get_chat_completions=AsyncMock(return_value=delayed())
    spoken=AsyncMock();monkeypatch.setattr(OpenRouterLLMService,'_push_llm_text',lambda self,t:spoken(t))
    try:
        await llm._process_context(c)
        g.send.assert_not_awaited();spoken.assert_not_awaited()
    finally: await llm._client.close()


@pytest.mark.parametrize('language',LANGUAGES)
def test_multilingual_talk_leave_intents_are_allowlisted(language):
    for action,command in [('talk','talk to this person'),('leave','end conversation')]:
        i=parse_intent({'language':language,'question':False,'action':action,'confidence':.99},'en')
        assert i.language==language and i.command==command
        assert parse_intent({'question':True,'action':action,'confidence':1},language).command is None


@pytest.mark.asyncio
async def test_returning_to_person_uses_welcome_back_instead_of_reintroducing():
    s=TourState();s.language='it';c=LLMContext([])
    w=SimpleNamespace(queue_frame=AsyncMock(),flush_pipeline=AsyncMock(return_value=True),rtvi=SimpleNamespace(send_server_message=AsyncMock()))
    r=EncounterRouter(s,c,w,Mock(),voice_for=lambda _, default: default)
    await r.update({'seq':1,'person':'goatherd'})
    c.add_message({'role':'user','content':'Mi chiamo Alex'})
    await r.update({'seq':2,'person':''})
    w.queue_frame.reset_mock()
    await r.update({'seq':3,'person':'goatherd'})
    greeting=w.queue_frame.await_args_list[-1].args[0]
    assert isinstance(greeting,TTSSpeakFrame) and greeting.text==RETURN_GREETINGS['it']
    assert 'Alex' in str(c.get_messages())
