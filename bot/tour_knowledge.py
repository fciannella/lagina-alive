"""Shared tour route, source notes, conservative command routing and world acknowledgements."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from encounters import PEOPLE, encounter_prompt

ROOT = Path(__file__).resolve().parent.parent
TOUR = json.loads((ROOT / "Config/LaginaTour.json").read_text())
LAYOUT = json.loads((ROOT / "Config/LaginaLayout.json").read_text())
STOPS = {stop["id"]: stop for stop in TOUR["stops"]}
TOUR_COMMANDS = {phrase: action for action, phrases in TOUR["commands"].items() for phrase in phrases}

# Languages documented by both our streaming recognizer and the selected voice.
# Keep one session choice for narration, Q&A, acknowledgements and recovery speech.
LANGUAGES = {"en": "English", "it": "Italian", "es": "Spanish", "fr": "French",
             "de": "German", "pt": "Portuguese", "ar": "Arabic", "zh": "Chinese",
             "hi": "Hindi", "ja": "Japanese", "ko": "Korean", "ru": "Russian",
             "tr": "Turkish", "vi": "Vietnamese"}

# Canonical native commands keep the server's language independent of the game controller.
ITALIAN_CONTROLS = {
    "inizia il tour": "start the guided tour", "inizia la visita guidata": "start the guided tour",
    "prossimo stop": "next stop", "prossima tappa": "next stop", "andiamo al prossimo stop": "next stop",
    "andiamo alla prossima tappa": "next stop", "continua il tour": "continue the tour",
    "continuiamo": "continue the tour", "andiamo": "continue the tour", "riprendi il tour": "resume tour",
    "fermati": "stop", "aspetta": "stop", "pausa": "pause tour", "pausa il tour": "pause tour",
    "fine del tour": "end tour", "termina il tour": "end tour", "seguo la guida": "follow the guide",
    "segui la guida": "follow the guide", "lasciami camminare": "let me walk",
    "prima persona": "first person", "terza persona": "third person",
    "salta questa tappa": "skip this stop",
}
ITALIAN_PLACES = {"tempio": "temple", "altare": "altar", "ingresso": "entrance", "portico": "portico",
                  "pronao": "portico", "porta sud": "south gateway", "ingresso sud": "south gateway", "propileo sud": "south gateway", "cella": "cella", "camera interna": "cella",
                  "colonnato nord": "north colonnade", "colonnato est": "east colonnade", "colonnato ovest": "west colonnade"}


def canonical_control(text: str) -> str | None:
    phrase = normalize(text)
    if re.fullmatch(r"(?:s[iì] )?(?:continua|riprendi) il tour(?: in italiano)?(?: andiamo al prossimo stop)?", phrase):
        return "next stop" if phrase.endswith("prossimo stop") else "continue the tour"
    if phrase in ITALIAN_CONTROLS:
        return ITALIAN_CONTROLS[phrase]
    for prefix in ("portami alla ", "portami al ", "portami all ", "portami all", "andiamo alla ", "andiamo al ", "andiamo all ", "andiamo all", "vai alla ", "vai al ", "vai all ", "vai all"):
        if phrase.startswith(prefix) and phrase[len(prefix):] in ITALIAN_PLACES:
            return "take me to the " + ITALIAN_PLACES[phrase[len(prefix):]]
    return text if control(text) else None


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("'", "")
    text = " ".join(re.sub(r"[^\w\s]", " ", text).split())
    for prefix in ("please ", "can you ", "could you ", "would you "):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.removeprefix("please ").removesuffix(" please")


def control(text: str) -> bool:
    """Only explicit requests become locomotion. Historical questions stay questions."""
    words = normalize(text)
    if re.search(r"\b(dont|not|never)\b", words):
        return False
    if words in TOUR_COMMANDS:
        return True
    # Read the canonical native phrase list: no separately drifting Python movement vocabulary.
    # The file is shipped with this source checkout, just like the shared Config files.
    if words in AVATAR_COMMANDS:
        return True
    if re.match(r"^(go to|go into|walk to|walk into|take me to|head to|return to|visit|move to|enter|approach|show me) ", words):
        return any(f" {alias} " in f" {words} " for landmark in LAYOUT["landmarks"] for alias in landmark["aliases"])
    return False


# Native direct commands are deliberately declared as whole TEXT("...") phrases in Parse().
# Keep this extraction covered by a contract test; a packaged bot should ship this source file.
_native = (ROOT / "Source/PipecatRoom/LaginaCommands.cpp").read_text().split("ELaginaCommand LaginaCommands::Parse", 1)[1]
AVATAR_COMMANDS = set(re.findall(r'TEXT\("([^"\n]+)"\)', _native))


class TourState:
    def __init__(self):
        self.language = os.getenv("TOUR_LANGUAGE", "en").lower().split("-")[0]
        if self.language not in LANGUAGES:
            self.language = "en"
        self.world = {"active": False, "phase": "walking", "stop": "", "session": 0, "leg": 0}
        self.seq = -1
        self.encounter = ""
        self.encounter_seq = -1
        self.changing_speaker = False
        self.narrated: set[tuple[int, int]] = set()
        self.started: set[int] = set()

    def can_speak(self):
        return not self.changing_speaker and bool(self.encounter or self.world.get("active"))

    def response_token(self):
        return (self.encounter, self.encounter_seq, self.world.get("session"), self.world.get("leg"))

    def update_encounter(self, data):
        seq, person = data.get("seq"), data.get("person")
        if type(seq) is not int or seq <= self.encounter_seq or person not in ("", *PEOPLE):
            return False
        if person and self.world.get("active"):
            return False
        self.encounter_seq, self.encounter = seq, person
        self.changing_speaker = True
        return True

    def narrative(self, stop=None):
        translated = TOUR.get("translations", {}).get(self.language, {})
        return translated.get("stops", {}).get(stop, STOPS[stop]["narration"]) if stop else translated.get("welcome", TOUR["welcome"])

    def message(self, name):
        return TOUR.get("translations", {}).get(self.language, {}).get("messages", {}).get(name, TOUR["messages"][name])

    def set_language(self, language):
        if language not in LANGUAGES or language == self.language:
            return False
        self.language = language
        return True

    def update(self, data: dict) -> str | None:
        """Only actual Unreal arrival events trigger narration; duplicates/stale events do not."""
        seq = data.get("seq")
        if not isinstance(seq, int) or seq <= self.seq:
            return None
        if data.get("stop", "") not in ("", *STOPS):
            return None
        if not all(isinstance(data.get(k), int) for k in ("session", "leg")):
            return None
        self.seq = seq
        self.world = {k: data.get(k) for k in (
            "active", "paused", "following", "stop", "phase", "session", "leg", "near", "near_distance_m", "explained", "lighting", "ceremony"
        )}
        event = data.get("event")
        session = data["session"]
        if event == "started" and data.get("active") and session not in self.started:
            self.started.add(session)
            return self.narrative()
        if event in ("arrived", "replay") and data.get("active") and data.get("phase") == "arrived":
            token = (session, data["leg"])
            if event == "replay":
                self.narrated.discard(token)
            if token not in self.narrated and data["stop"] in STOPS:
                self.narrated.add(token)
                return self.narrative(data["stop"])
        if event == "blocked":
            return self.message("blocked")
        if event == "complete":
            return self.message("complete")
        return None

    def prompt(self) -> str:
        evidence = {"sources": TOUR["sources"], "notes": TOUR["notes"],
                    "reconstruction_limits": TOUR.get("reconstruction_limits", []),
                    "places": [{"id": s["id"], "title": s["title"], "facts": s["narration"]} for s in STOPS.values()]}
        if self.encounter:
            return encounter_prompt(PEOPLE[self.encounter], LANGUAGES[self.language], evidence, self.world)
        return f"""You are Thaleia, a warm, knowledgeable guide accompanying one visitor through Hecate's sanctuary at Lagina. Speak naturally as their guide: 'come with me', 'here at the entrance', 'we can continue when you're ready'. You are not an ancient eyewitness; never invent memories of ancient events.
SESSION LANGUAGE: {LANGUAGES[self.language]} ({self.language}). This is the default for every answer, invitation and clarification, regardless of the language of older conversation or source notes. The visitor's LATEST explicit request to change language overrides this default immediately; when routing a response, its language field and speech must agree. A clear substantive utterance in another supported language also changes it. Do not switch for a borrowed short word such as 'okay' or 'stop'. Never tell a visitor that the session language prevents switching.
Answer the actual question conversationally in 2–4 short sentences, usually under 90 words. No markdown, URLs read aloud, stage directions or invented dialogue. If asked for sources, name the excavation team or ancient author.
Listen across turns: resolve 'that', 'those figures', and follow-up questions using the recent exchange. If corrected, acknowledge the correction briefly and answer it; do not restart your introduction or say you lost the conversation. If a reference is genuinely ambiguous, ask one specific clarification about that reference. Be attentive and quietly enthusiastic, with occasional concrete invitations to notice a detail. Avoid stock praise, repeated greetings, and a question at the end of every reply. Let the visitor's interests shape the explanation. Never invent what the visitor said or what you remember.
Keep the experience immersive. Do not refer to a game, player, avatar, virtual guide, software, simulation, controls, keyboard, placeholder body or development work. Do not explain interface commands during historical answers. Invite naturally: 'Shall we continue toward the altar?' If directly asked about your identity, answer honestly and briefly; do not claim to be a real human or ancient priestess.
Use ONLY the historical evidence below. Explain uncertainty in ordinary historical terms: 'we don't know exactly', 'the evidence suggests'. Distinguish myth from attested practice. Do not conflate all Hecate cults with Lagina or project later practices into its early Imperial period. The precise appearance of sculpture, furnishings, colours, clothing and ritual sequences is uncertain. Do not claim visible details are authenticated ancient originals. Access to the cella does not prove unrestricted ancient public access. The sacred grove's location is unknown. Direction labels are local route labels, not surveyed geography.
ENCOUNTER: {{"active":false}}
DAILY LIFE AROUND US: The sanctuary includes anonymous visitors gathering near the entrance, temple and colonnades, attendants walking through the court, pottery beside activity areas, and a small group of goats browsing by the outer approach. These are plausible illustrations of daily life, not identified historical people or evidence for exact ancient routines and animal locations. Some people have fictional names and roles for individual conversations. They are not identified historical individuals. Do not invent their conversations, biographies or a sacrifice in progress. The nearby olive planting does not establish the location of the ancient sacred grove. This is general scene context, not live vision; do not claim to observe an individual's current action or position.
LOCATION.lighting is the current illumination: night means moonlight and lit torches, day means daylight. Avoid describing sunlight during night. Torch stands and their placement illustrate a possible atmosphere, not authenticated archaeological fixtures.
LOCATION.ceremony describes the key procession's current state and visitor-placed pomegranate count. The kleidos pompe connected Lagina and Stratonikeia and featured the kleidophoros, a prestigious female office often held within priestly families. The exact key type, meaning and full itinerary are uncertain; do not claim a proven key of the Underworld. Published epigraphic research supports public celebrations and the key-bearing office, not this specific torchlit night choreography. Our visible sanctuary arrival, costumes, key shape and torch arrangement are evocative choices. Explain this naturally if asked, without calling the experience a game. Do not claim all ancient participants carried torches, or that these pomegranates were an attested Lagina offering. Pomegranates here have been placed by the visitor. Pausing/starting the procession never advances or replaces the guide's pending tour stop.
LOCATION below is authoritative. While phase='walking', stop is our STILL PENDING destination, never a completed visit. Answering a question does not advance it. While phase='arrived', we have reached it. 'near' and its distance do not prove arrival or entry. Do not claim movement or arrival occurred unless LOCATION confirms it. We pause to answer questions; refer to continuing toward that same pending destination, not the following stop. Do not claim you have resumed walking just by speaking. Suggest continuing only when helpful, not after every answer.
LOCATION: {json.dumps(self.world, ensure_ascii=False)}
HISTORICAL EVIDENCE: {json.dumps(evidence, ensure_ascii=False)}"""
