import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from openai.types.chat import ChatCompletionChunk
from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.openrouter.llm import OpenRouterLLMService

from tour import TourGate
from tour_knowledge import LANGUAGES, TourState
from tour_language import RETRY
from tour_response import ResponseHeader, TourResponseService, SpokenText, spoken_history


def make_gate():
    state = TourState()
    state.language = "it"
    state.world.update(active=True, session=1, leg=2, stop="altar", phase="walking")
    language = AsyncMock()
    gate = TourGate(state, language, stream_intents=True)
    gate.send = AsyncMock()
    gate.push_frame = AsyncMock()
    gate.narrator = type("Narrator", (), {"cancel": lambda self: None, "say": lambda *args: None})()
    context = LLMContext([{"role": "user", "content": "Pourquoi cet autel ?"}])
    return gate, context


def chunk(text):
    return ChatCompletionChunk(id="test", created=0, model="test", object="chat.completion.chunk",
                               choices=[{"index": 0, "delta": {"content": text}}])


async def chunks(*texts):
    for text in texts:
        yield chunk(text)


@pytest.mark.parametrize("language", LANGUAGES)
def test_header_survives_arbitrary_token_boundaries_without_leaking_metadata(language):
    text = json.dumps({"language": language, "question": True}) + "\nHello."
    parser = ResponseHeader()
    headers, speech = [], []
    for character in text:
        header, body = parser.feed(character)
        if header is not None:
            headers.append(header)
        speech.append(body)
    assert headers == [{"language": language, "question": True}]
    assert "".join(speech) == "Hello."


async def test_questions_start_one_stream_without_a_separate_classifier_call():
    gate, context = make_gate()
    await gate.process_frame(LLMContextFrame(context), FrameDirection.DOWNSTREAM)
    gate.language.interpret.assert_not_awaited()
    gate.push_frame.assert_awaited_once()
    gate.send.assert_awaited_once_with({"type": "tour-question"})
    assert "RESPONSE PROTOCOL" in context.get_messages()[0]["content"]


async def test_exact_command_remains_immediate_and_preserves_pending_stop():
    gate, context = make_gate()
    context.set_messages([{"role": "user", "content": "Continuiamo"}])
    await gate.process_frame(LLMContextFrame(context), FrameDirection.DOWNSTREAM)
    gate.language.interpret.assert_not_awaited()
    gate.push_frame.assert_not_awaited()
    gate.send.assert_awaited_once_with({"type": "tour-command", "text": "continue the tour"})
    assert gate.state.world["stop"] == "altar" and gate.state.world["leg"] == 2


async def test_answer_reaches_tts_before_model_finishes_in_selected_language(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    release, first_text = asyncio.Event(), asyncio.Event()
    spoken = []

    async def stream():
        yield chunk('{"language":"fr",')
        yield chunk('"question":true}\nVoici l’autel. ')
        await release.wait()
        yield chunk('Les offrandes étaient présentées ici.')

    async def speak(text):
        assert gate.state.language == "fr"
        spoken.append(text)
        first_text.set()

    service.get_chat_completions = AsyncMock(return_value=stream())
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: speak(text))
    task = asyncio.create_task(service._process_context(context))
    try:
        await asyncio.wait_for(first_text.wait(), 1)
        assert not task.done() and not release.is_set()
        assert spoken == ["Voici l’autel. "]
        assert gate.state.world["leg"] == 2 and gate.state.world["stop"] == "altar"
        release.set()
        await task
        assert "language" not in "".join(spoken)
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        await service._client.close()


@pytest.mark.parametrize("header,expected", [
    ({"language": "it", "question": False, "action": "resume", "confidence": .99}, "continue the tour"),
    ({"language": "it", "question": False, "action": "skip", "confidence": .99}, "skip this stop"),
    ({"language": "it", "question": True, "action": "skip", "confidence": 1}, None),
    ({"language": "it", "question": False, "action": "skip", "confidence": .5}, None),
    ({"language": "it", "question": False, "action": "visit", "destination": "unknown", "confidence": 1}, None),
    ({"language": "it", "question": "false", "action": "skip", "confidence": 1}, None),
    ({"language": "xx", "question": False, "action": "skip", "confidence": 1}, None),
])
async def test_only_validated_commands_execute_and_never_enter_spoken_history(monkeypatch, header, expected):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    # Even a command without a trailing newline must be consumed at EOF.
    service.get_chat_completions = AsyncMock(return_value=chunks(json.dumps(header)))
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    try:
        await service._process_context(context)
        if expected:
            gate.send.assert_awaited_once_with({"type": "tour-command", "text": expected})
            spoken.assert_not_awaited()
            assert context.get_messages() == []
        else:
            gate.send.assert_not_awaited()
            spoken.assert_awaited_once_with(RETRY["it"])
        assert gate.state.world["leg"] == 2
    finally:
        await service._client.close()


@pytest.mark.parametrize("text", ["{" + "x" * 2049, "[]\n", '{"language":"it"'])
async def test_malformed_metadata_never_becomes_speech_or_movement(monkeypatch, text):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    service.get_chat_completions = AsyncMock(return_value=chunks(text))
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    try:
        await service._process_context(context)
        gate.send.assert_not_awaited()
        spoken.assert_awaited_once_with(RETRY["it"])
    finally:
        await service._client.close()


async def test_interruption_closes_stream_and_drops_partial_old_command(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    entered, closed = asyncio.Event(), asyncio.Event()

    async def delayed():
        try:
            yield chunk('{"language":"it","question":false,"action":')
            entered.set()
            await asyncio.Event().wait()
            yield chunk('"skip","confidence":1}\n')
        finally:
            closed.set()

    service.get_chat_completions = AsyncMock(return_value=delayed())
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    task = asyncio.create_task(service._process_context(context))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert closed.is_set()
        gate.send.assert_not_awaited()
        spoken.assert_not_awaited()
        service.get_chat_completions.return_value = chunks('{"language":"it","question":true}\nEcate era venerata qui.')
        await service._process_context(context)
        spoken.assert_awaited_once_with("Ecate era venerata qui.")
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await service._client.close()


async def test_delayed_response_from_previous_visit_cannot_control_new_visit(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")

    async def stale():
        gate.state.world["leg"] = 3
        yield chunk('{"language":"it","question":false,"action":"skip","confidence":1}\n')

    service.get_chat_completions = AsyncMock(return_value=stale())
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    try:
        await service._process_context(context)
        gate.send.assert_not_awaited()
        spoken.assert_not_awaited()
    finally:
        await service._client.close()


@pytest.mark.parametrize("prefix", ["\n\n", "\ufeff", "```json\n", "```\n"])
async def test_header_format_variations_remain_streamable(monkeypatch, prefix):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    raw = prefix + '{\n  "language": "it",\n  "question": true\n}\n'
    if prefix.startswith("```"):
        raw += "```\n"
    raw += "Ecate era venerata qui."
    service.get_chat_completions = AsyncMock(return_value=chunks(*raw))
    spoken = []
    async def speak(text): spoken.append(text)
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: speak(text))
    try:
        await service._process_context(context)
        assert "".join(spoken).strip() == "Ecate era venerata qui."
        gate.send.assert_not_awaited()
        assert service.get_chat_completions.await_count == 1
    finally: await service._client.close()


async def test_plain_answer_is_not_discarded_and_cannot_authorize_movement(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    service.get_chat_completions = AsyncMock(return_value=chunks("Il fregio", " raffigura la Gigantomachia."))
    spoken = []
    async def speak(text): spoken.append(text)
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: speak(text))
    try:
        await service._process_context(context)
        assert "".join(spoken) == "Il fregio raffigura la Gigantomachia."
        assert gate.state.language == "it" and gate.state.world["stop"] == "altar"
        gate.send.assert_not_awaited()
        assert service.get_chat_completions.await_count == 1
    finally: await service._client.close()


async def test_invalid_header_silently_retries_same_question_without_losing_history(monkeypatch):
    gate, context = make_gate()
    context.set_messages([{"role":"user","content":"Parlami delle chiavi."},
                          {"role":"assistant","content":"Le portava una giovane donna."},
                          {"role":"user","content":"E dove le portava?"}])
    service = TourResponseService(gate=gate, api_key="test")
    service.get_chat_completions = AsyncMock(side_effect=[chunks('{"language":"it","question":'),
        chunks("La processione collegava ", "Lagina e Stratonicea.")])
    spoken = []
    async def speak(text): spoken.append(text)
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: speak(text))
    try:
        await service._process_context(context)
        assert "".join(spoken) == "La processione collegava Lagina e Stratonicea."
        retry = service.get_chat_completions.await_args_list[1].args[0].get_messages()
        assert retry[1:] == context.get_messages()
        assert '"stop": "altar"' in retry[0]["content"]
        assert gate.state.world["leg"] == 2
        gate.send.assert_not_awaited()
    finally: await service._client.close()


def test_routing_objects_never_enter_speech_or_conversation_memory():
    text = 'Qui siamo al tempio. {"language":"it","question":true} Il fregio mostra Ecate.'
    clean = SpokenText()
    assert "".join(clean.feed(c) for c in text) == "Qui siamo al tempio.  Il fregio mostra Ecate."
    messages = [{"role":"user","content":"Che cosa vedo?"},
                {"role":"assistant","content":text},
                {"role":"assistant","content":"Scusami, ho perso il filo del discorso. Possiamo riprovare?"}]
    history = spoken_history(messages)
    assert len(history) == 2 and "language" not in history[1]["content"]
    assert history[0] == messages[0]


@pytest.mark.parametrize("speech", ['Ecate proteggeva le soglie.', 'Lei disse: "Vieni".\nQui.', 'Ἑκάτη — Καλημέρα! 🌙'])
@pytest.mark.parametrize("ensure_ascii", [True, False])
def test_structured_speech_decodes_arbitrary_token_boundaries(speech, ensure_ascii):
    data = dict(language="it", question=True, action="question", confidence=1, destination="", speech=speech)
    parser = ResponseHeader()
    output, headers = [], []
    for character in json.dumps(data, ensure_ascii=ensure_ascii):
        header, text = parser.feed(character)
        output.append(text)
        if header is not None: headers.append(header)
    assert "".join(output) == speech
    assert headers == [{k:v for k,v in data.items() if k != "speech"}]


async def test_structured_answer_streams_before_the_closing_quote(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    release, first = asyncio.Event(), asyncio.Event()
    spoken = []
    async def stream():
        yield chunk('{"language":"it","question":true,"action":"question","confidence":1,"destination":"","speech":"Ecate proteggeva le soglie. ')
        await release.wait()
        yield chunk('Le chiavi erano un suo simbolo."}')
    async def speak(text):
        spoken.append(text); first.set()
    service.get_chat_completions = AsyncMock(return_value=stream())
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: speak(text))
    task = asyncio.create_task(service._process_context(context))
    try:
        await asyncio.wait_for(first.wait(), 1)
        assert not task.done()
        assert spoken == ["Ecate proteggeva le soglie. "]
        release.set(); await task
        assert "".join(spoken).endswith("un suo simbolo.")
        assert service.get_chat_completions.await_count == 1
        gate.send.assert_not_awaited()
    finally:
        release.set(); await asyncio.gather(task, return_exceptions=True)
        await service._client.close()


async def test_structured_visit_routes_south_gateway_without_speech(monkeypatch):
    gate, context = make_gate()
    service = TourResponseService(gate=gate, api_key="test")
    service.get_chat_completions = AsyncMock(return_value=chunks(json.dumps(dict(
        language="it", question=False, action="visit", confidence=1, destination="south_gate", speech=""))))
    spoken = AsyncMock()
    monkeypatch.setattr(OpenRouterLLMService, "_push_llm_text", lambda self, text: spoken(text))
    try:
        await service._process_context(context)
        gate.send.assert_awaited_once_with({"type":"tour-command", "text":"take me to the south gateway"})
        spoken.assert_not_awaited()
        assert service.get_chat_completions.await_count == 1
    finally: await service._client.close()
