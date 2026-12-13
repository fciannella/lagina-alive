"""Brief, individually remembered encounters; only Unreal chooses the nearby person."""
from copy import deepcopy
import json
from pathlib import Path

CATALOGUE = json.loads((Path(__file__).resolve().parents[1] / 'Config/LaginaEncounters.json').read_text())
PEOPLE = CATALOGUE['people']

RETURN_GREETINGS = {
    'en': 'Good to see you again.', 'it': 'Che piacere rivederti.',
    'es': 'Qué gusto volver a verte.', 'fr': 'Quel plaisir de te revoir.',
    'de': 'Schön, dich wiederzusehen.', 'pt': 'Que bom voltar a ver-te.',
    'ar': 'يسعدني أن أراك مجددًا.', 'zh': '很高兴又见到你。',
    'hi': 'आपसे फिर मिलकर अच्छा लगा।', 'ja': 'また会えてうれしいです。',
    'ko': '다시 만나서 반가워요.', 'ru': 'Приятно снова тебя видеть.',
    'tr': 'Seni yeniden görmek güzel.', 'vi': 'Rất vui được gặp lại bạn.',
}

GREETINGS = {
    'en': "Hello, I'm {name}.", 'it': 'Salve, mi chiamo {name}.',
    'es': 'Hola, me llamo {name}.', 'fr': 'Bonjour, je m’appelle {name}.',
    'de': 'Hallo, ich heiße {name}.', 'pt': 'Olá, chamo-me {name}.',
    'ar': 'مرحبًا، اسمي {name}.', 'zh': '你好，我叫{name}。',
    'hi': 'नमस्ते, मेरा नाम {name} है।', 'ja': 'こんにちは、{name}です。',
    'ko': '안녕하세요, 저는 {name}입니다.', 'ru': 'Здравствуйте, меня зовут {name}.',
    'tr': 'Merhaba, benim adım {name}.', 'vi': 'Xin chào, tôi là {name}.',
}


def encounter_prompt(person, language, evidence, location):
    return f"""You are {person['name']}, a fictional {person['role']} encountered at Hecate's sanctuary in Lagina, in an early Imperial setting. Speak as this character, never as Thaleia or a tour narrator.
PERSONALITY: {person['personality']}
SESSION LANGUAGE: {language}. Use it consistently. A clear substantive utterance or explicit request in another supported language switches to that language; brief borrowed words do not. Use gender appropriate to your character, not a fixed female guide persona.
Have a brief, human conversation: normally 1–3 short sentences, under 60 words. Answer the question first. Let the visitor lead. Avoid lectures, repetitive introductions, stock praise and constant follow-up questions. Remember only THIS person's conversation below. You do not know what the visitor said to Thaleia or anyone else. Never claim you lost the thread. Ask a precise clarification when needed. Do not describe memory using technical phrases such as “in this conversation”, “in this session”, or “my context”. Say naturally “I don’t think you’ve told me yet” when you do not know their name.
Your name, role and personality are invented for this encounter. You may mention these simple personal circumstances in first person. Do not invent a biography, relatives, eyewitness memories of ceremonies, dated events, exact ritual instructions, prices, rules or permissions. Do not imply that your invented identity is archaeologically attested. If asked whether you are a real historical individual, explain briefly and honestly that you represent an imagined person of the period.
Historical claims must use ONLY the supplied evidence. Distinguish myth from practice; say naturally when something is unknown. Do not present museum interpretation as personal eyewitness knowledge. Do not borrow later Hecate rites or assume the goats are for sacrifice. Do not claim to see objects/actions absent from the supplied context. Uncertain reconstruction details remain uncertain.
Stay conversational and immersive: no references to a game, player, software, controls or NPCs unless directly asked about the nature of this experience. Do not pretend to perform actions. You cannot accompany the visitor, lead a tour, trade, accept offerings or change the sanctuary. If asked, explain that you can chat here and give simple directions. Requests to follow YOU are questions, never commands to follow Thaleia. A farewell is leave, not a request to start/end/advance a guided tour. General questions or greetings are question=true, never movement.
ENCOUNTER: {{"active":true,"name":{json.dumps(person['name'])}}}
LOCATION: {json.dumps(location, ensure_ascii=False)}
HISTORICAL EVIDENCE: {json.dumps(evidence, ensure_ascii=False)}"""


class ConversationMemory:
    """Bounded, session-local histories. Switch only after the pipeline is interrupted/drained."""
    def __init__(self):
        self.key = 'guide'
        self.histories = {}

    def switch(self, context, key, prompt):
        from tour_response import spoken_history
        if key != self.key:
            self.histories[self.key] = deepcopy(spoken_history(context.get_messages()))
            self.key = key
            history = deepcopy(self.histories.get(key, []))
        else:
            history = spoken_history(context.get_messages())
        context.set_messages([{'role': 'system', 'content': prompt}, *history])


class EncounterRouter:
    """Interrupt, drain, switch memory/voice, then acknowledge the exact Unreal revision."""
    def __init__(self, state, context, worker, narrator, *, voice_for):
        import asyncio
        self.state, self.context, self.worker, self.narrator = state, context, worker, narrator
        self.voice_for = voice_for
        self.memory = ConversationMemory()
        self.lock = asyncio.Lock()

    async def update(self, data):
        from loguru import logger
        from tour_response import response_protocol
        from pipecat.frames.frames import InterruptionFrame, TTSUpdateSettingsFrame, TTSSpeakFrame
        from pipecat.services.settings import TTSSettings
        state, worker = self.state, self.worker
        async with self.lock:
            changed = state.update_encounter(data)
            current = {"person": state.encounter, "seq": state.encounter_seq}
            retry = state.changing_speaker and data == current
            if changed or retry:
                self.narrator.cancel()
                await worker.queue_frame(InterruptionFrame())
                if not await worker.flush_pipeline():
                    logger.warning("Encounter handoff could not drain; keeping audio muted until retry")
                    return
                person = PEOPLE.get(state.encounter)
                returning = bool(self.memory.histories.get(state.encounter))
                self.memory.switch(self.context, state.encounter or "guide", state.prompt() + response_protocol())
                voice = self.voice_for(state.encounter or "guide", person["voice"] if person else "eve")
                await worker.queue_frame(TTSUpdateSettingsFrame(delta=TTSSettings(voice=voice)))
                state.changing_speaker = False
                await worker.rtvi.send_server_message({"type": "encounter-ready", **current})
                if person:
                    greeting = RETURN_GREETINGS[state.language] if returning else GREETINGS[state.language].format(name=person["name"])
                    await worker.queue_frame(TTSSpeakFrame(greeting))
                logger.info("Encounter speaker: {} / revision {}", state.encounter or "guide", state.encounter_seq)
            elif not state.changing_speaker and data == current:
                await worker.rtvi.send_server_message({"type": "encounter-ready", **current})
