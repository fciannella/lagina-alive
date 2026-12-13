"""Bounded free-exploration controls; no arbitrary Unreal console commands.

Exact English/Italian controls bypass model inference. Other natural phrasing
uses the existing multilingual response router and the same validation.
"""

from __future__ import annotations

import json
import re

from tour_knowledge import ITALIAN_PLACES, LAYOUT, ROOT, normalize

EXPLORATION = json.loads((ROOT / "Config/LaginaExploration.json").read_text())
PLACES = {p["id"] for p in [*LAYOUT["landmarks"], *EXPLORATION["targets"]]}
DIRECTIONS = (
    "forward",
    "backward",
    "left",
    "right",
    "forward_left",
    "forward_right",
    "backward_left",
    "backward_right",
)
MODES = {
    "procession": ("start", "pause", "resume", "stop"),
    "place_pomegranate": ("here", "there", "altar", "temple", "entrance"),
    "lighting": ("day", "night", "toggle"),
    "view": ("first_person", "third_person", "toggle", "map", "avatar"),
    "help": ("show", "hide", "toggle"),
    "pointer": ("release", "capture"),
    "detail": ("next", "previous", "index"),
}
FIELDS = {
    "stop": (),
    "jump": (),
    "level_view": (),
    "stop_looking": (),
    "undo_placement": (),
    "place_pomegranate": ("mode", "count"),
    "move": ("direction", "gait", "distance_m"),
    "pace": ("gait",),
    "turn": ("yaw", "pitch"),
    "continuous_turn": ("yaw", "pitch"),
    "go_to": ("destination", "gait"),
    "exit_area": ("scope", "gait"),
    "face": ("destination",),
    **{action: ("mode",) for action in ("view", "help", "pointer", "lighting", "procession")},
    "detail": ("mode", "index"),
}


def validate_avatar(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("action"), str)
        or data["action"] not in FIELDS
    ):
        return None
    action = data["action"]
    if set(data) - {"action", *FIELDS[action]}:
        return None
    out = {"action": action}
    for field in FIELDS[action]:
        defaults = {"gait": "walk", "distance_m": 0, "yaw": 0, "pitch": 0, "index": 0, "count": 1}
        value = data.get(field, defaults.get(field))
        options = {
            "scope": ("room", "building"),
            "direction": DIRECTIONS,
            "gait": ("walk", "run"),
            "destination": PLACES,
            "mode": MODES.get(action, ()),
        }
        if field in options:
            if not isinstance(value, str) or value not in options[field]:
                return None
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            bounds = {
                "distance_m": (0, 100),
                "yaw": (-180, 180),
                "pitch": (-75, 75),
                "index": (0, 13),
                "count": (1, 12),
            }
            lo, hi = bounds[field]
            if not lo <= value <= hi or (field in ("index", "count") and int(value) != value):
                return None
            if field == "distance_m" and 0 < value < 0.1:
                return None
            if action == "continuous_turn" and abs(value) > 60:
                return None
        out[field] = value
    if action in ("turn", "continuous_turn") and not (out["yaw"] or out["pitch"]):
        return None
    return out


def _schema(action):
    properties = {"action": {"type": "string", "enum": [action]}}
    for field in FIELDS[action]:
        choices = {
            "scope": ("room", "building"),
            "direction": DIRECTIONS,
            "gait": ("walk", "run"),
            "destination": sorted(PLACES),
            "mode": MODES.get(action, ()),
        }
        if field in choices:
            properties[field] = {"type": "string", "enum": list(choices[field])}
        else:
            properties[field] = {"type": "integer" if field in ("index", "count") else "number"}
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


AVATAR_SCHEMA = {"anyOf": [{"type": "null"}, *[_schema(a) for a in FIELDS]]}


def avatar_protocol():
    return f"""
CEREMONY AND OBJECTS: Explicit requests to start/pause/resume/end the key procession use avatar={{"action":"procession","mode":"start|pause|resume|stop"}} (choose one mode). Starting it also makes it night; never add movement. It is separate from the guided tour. 'Start the procession' / 'avvia la processione' is NOT start the tour. LOCATION.ceremony reports its actual state. Requests to place/leave pomegranates use avatar={{"action":"place_pomegranate","mode":"here|there|altar|temple|entrance","count":1}} (choose one mode, count 1..12). here means ground in front of visitor, there means the visible surface under the centre of the gaze within 15m, named modes mean the altar table/temple portico/entrance. No coordinates or arbitrary meshes. 'Leave three pomegranates on the altar' uses mode=altar, count=3. 'Annulla l'ultima posa' / 'undo the last placement' uses avatar={{"action":"undo_placement"}}; this removes only the last placed batch. Unsupported objects/quantities/locations need clarification, never silently substitute. Ceremony/placement actions are allowed during a tour and do not change its pending stop. Historical questions, negation, hypotheticals or reported requests do NOT perform actions. Use action=avatar, question=false, confidence>=.9, speech='' for these explicit commands.
SCENERY: An explicit request to change time of day, moonlight or torchlit night uses action="avatar", question=false, confidence>=.9, avatar={{"action":"lighting","mode":"day" or "night" or "toggle"}}, speech="". This single scenery action is allowed DURING a tour too, and never changes its stop or movement. 'Make it night', 'show me the temple by moonlight', 'accendi le torce', 'torna al giorno' are requests. Questions about ancient nighttime rites or whether people used torches are historical questions, not changes of lighting. Negated, hypothetical, quoted and reported requests must not change lighting. Do not add movement to a scenery request.
FREE EXPLORATION: Movement/view actions require LOCATION.active=false and an explicit request to control the visitor's own movement/view: use action="avatar", question=false, confidence>=.9, avatar={{...}}, speech="". In all other responses avatar=null. While a guided tour is active only lighting, procession, place_pomegranate and undo_placement are allowed as scenery actions. Do not turn a question, negation, hypothetical, quotation, or reported speech into a control. One action per request; do not invent a sequence. A stop is always available. Recognize equivalent requests in every supported session language.
During an active tour, do not substitute legacy forward/backward/left/right actions for a free-exploration request. Instead use action=question, question=true, and briefly explain in the session language that the visitor can end the tour to explore independently. During free exploration prefer avatar for all movement, gaze and view controls; preserve requested distances and running pace.
Avatar actions and fields: {json.dumps(FIELDS)}.
move: direction in {json.dumps(DIRECTIONS)}, gait walk/run, distance_m=0 for continuous motion or a requested distance from 0.1 to 100 metres. Directions are relative to the visitor's gaze; a step is 0.6m. run alone means move forward with gait=run. pace changes walk/run pace for current travel. turn uses relative yaw (-180..180 degrees, left negative) and pitch (-75..75, up positive). Default left/right turn is 90 degrees, a slight turn is 15. continuous_turn uses yaw/pitch rates at most 60 degrees/second; use 35 yaw or 20 pitch by default. level_view levels the gaze; stop_looking stops only view rotation. stop halts walking/running, navigation and voice turning. jump matches the jump key.
go_to walks/runs along a valid path to destination in {json.dumps(sorted(PLACES))}, with gait walk/run. face looks toward that destination without moving. Directional place names are local plan labels, not geographic compass bearings; do not invent compass headings.
view mode: first_person, third_person, toggle, map (show overhead view), avatar (return from map/detail). help mode: show/hide/toggle. pointer mode: release/capture. detail mode: next/previous/index, index=0 when not using index; views 0 temple architecture, 1 Corinthian capital, 2 ceiling, 3 altar, 4 west colonnade, 5 west frieze, 6 north frieze, 7 east frieze, 8 south frieze, 9 entrance, 10 gateway stairs, 11 west stoa, 12 south gateway, 13 entrance marble.
Keep historical questions and requests to explain sculpture as questions. Only explicit camera instructions such as 'show the west frieze close-up' use detail. Requests to speak with someone or start/end the tour still use the existing talk/leave/start/end actions. Never claim a control succeeded from model output alone.
"""


def immediate_avatar(text):
    """Return (validated command, language hint) only for whole clear phrases."""
    # Quoted and conditional instructions must never become fast-path movement.
    if any(c in text for c in ('"', "“", "”", "«", "»")) or re.search(
        r"(^|\s)['‘].+['’](?=\W|$)", text
    ):
        return None
    # Keep punctuation stripping from changing a negative number to positive.
    if re.search(r"[-−]\s*\d", text):
        return None
    words = normalize(text)
    if re.search(r"\b(dont|not|never|non|mai|if|se)\b", words):
        return None
    stops = {
        "stop",
        "stop here",
        "stop moving",
        "stop walking",
        "stop running",
        "stop now",
        "wait",
        "halt",
        "fermati",
        "ferma",
        "basta",
        "aspetta",
        "detente",
        "para",
        "arrête",
        "arrête toi",
        "stopp",
        "pare",
        "dur",
        "остановись",
        "توقف",
        "停下",
        "停止",
        "止まって",
        "멈춰",
        "रुको",
        "dừng lại",
    }
    if words in {normalize(phrase) for phrase in stops}:
        return ({"action": "stop"}, None)
    italian = {
        "corri": "run forward",
        "cammina": "walk forward",
        "vai avanti": "move forward",
        "cammina avanti": "walk forward",
        "corri avanti": "run forward",
        "corri indietro": "run backward",
        "vai indietro": "move backward",
        "cammina indietro": "move backward",
        "vai a sinistra": "move left",
        "vai a destra": "move right",
        "gira a sinistra": "turn left",
        "gira a destra": "turn right",
        "girati": "turn around",
        "guarda in alto": "look up",
        "guarda in basso": "look down",
        "guarda avanti": "look ahead",
        "salta": "jump",
        "prima persona": "first person",
        "terza persona": "third person",
        "cambia vista": "switch view",
        "mostra la mappa": "show map",
        "chiudi la mappa": "close map",
        "mostra i comandi": "show controls",
        "nascondi i comandi": "hide controls",
        "libera il mouse": "release mouse",
        "riprendi il controllo": "capture mouse",
        "più veloce": "faster",
        "più piano": "slower",
        "smetti di girare": "stop turning",
    }
    hint = "it" if words in italian else None
    words = italian.get(words, words)
    simple = {
        "run": {"action": "move", "direction": "forward", "gait": "run"},
        "jump": {"action": "jump"},
        "hop": {"action": "jump"},
        "faster": {"action": "pace", "gait": "run"},
        "run faster": {"action": "pace", "gait": "run"},
        "slower": {"action": "pace", "gait": "walk"},
        "slow down": {"action": "pace", "gait": "walk"},
        "walk instead": {"action": "pace", "gait": "walk"},
        "look ahead": {"action": "level_view"},
        "look straight ahead": {"action": "level_view"},
        "look forward": {"action": "level_view"},
        "stop turning": {"action": "stop_looking"},
        "stop looking": {"action": "stop_looking"},
        "turn around": {"action": "turn", "yaw": 180},
        "look behind me": {"action": "turn", "yaw": 180},
        "next detail": {"action": "detail", "mode": "next"},
        "next close up": {"action": "detail", "mode": "next"},
        "previous detail": {"action": "detail", "mode": "previous"},
    }
    for phrases, action, mode in [
        (
            ("first person", "first person view", "switch to first person", "see through my eyes"),
            "view",
            "first_person",
        ),
        (
            ("third person", "third person view", "switch to third person", "show my avatar"),
            "view",
            "third_person",
        ),
        (("switch view", "switch camera", "change view", "change camera"), "view", "toggle"),
        (("map", "show map", "show the map", "overview"), "view", "map"),
        (("hide map", "close map", "back to my avatar", "return to my avatar"), "view", "avatar"),
        (("show controls", "show help", "show interface"), "help", "show"),
        (("hide controls", "hide help", "hide interface"), "help", "hide"),
        (
            ("release mouse", "release the mouse", "show cursor", "show the cursor"),
            "pointer",
            "release",
        ),
        (
            ("capture mouse", "resume mouse look", "hide cursor", "hide the cursor"),
            "pointer",
            "capture",
        ),
    ]:
        for phrase in phrases:
            simple[phrase] = {"action": action, "mode": mode}
    if words in simple:
        return validate_avatar(simple[words]), hint
    move = re.fullmatch(
        r"(move|walk|go|run|step|strafe) (forward|forwards|ahead|straight|backward|backwards|back|left|right|forward left|forward right|backward left|backward right)(?: (?:for )?(\d+(?:\.\d+)?) (?:meters?|metres?))?",
        words,
    )
    # normalize() removes decimal points; parse numeric movement from a version
    # that retains them, while preserving the same whole-phrase restrictions.
    numeric = re.sub(r"(?<=\d)\.(?=\d)", "DECIMAL", text.lower())
    numeric = normalize(numeric).replace("decimal", ".")
    move = (
        re.fullmatch(
            r"(move|walk|go|run|step|strafe) (forward|forwards|ahead|straight|backward|backwards|back|left|right|forward left|forward right|backward left|backward right)(?: (?:for )?(\d+(?:\.\d+)?) (?:meters?|metres?))?",
            numeric,
        )
        or move
    )
    if move:
        verb, direction, distance = move.groups()
        direction = {
            "forwards": "forward",
            "ahead": "forward",
            "straight": "forward",
            "backwards": "backward",
            "back": "backward",
        }.get(direction, direction).replace(" ", "_")
        payload = validate_avatar(
            {
                "action": "move",
                "direction": direction,
                "gait": "run" if verb == "run" else "walk",
                "distance_m": float(distance) if distance else (0.6 if verb == "step" else 0),
            }
        )
        return (payload, hint) if payload else None
    turn = re.fullmatch(r"(?:turn|look) (left|right|up|down)(?: (\d+(?:\.\d+)?) degrees)?", numeric)
    turn = turn or re.fullmatch(r"(?:turn|look) (left|right|up|down)(?: (\d+) degrees)?", words)
    slight = re.fullmatch(r"(?:turn|look) (?:slightly|a little) (left|right|up|down)", words)
    matched_turn = turn or slight
    if matched_turn:
        direction = matched_turn[1]
        degrees = (
            float(turn[2])
            if turn and turn[2]
            else (15 if slight else (20 if direction in ("up", "down") else 90))
        )
        value = -degrees if direction in ("left", "down") else degrees
        payload = validate_avatar(
            {"action": "turn", "yaw" if direction in ("left", "right") else "pitch": value}
        )
        return (payload, hint) if payload else None
    continuous = re.fullmatch(r"keep (?:turning|looking) (left|right|up|down)", words)
    if continuous:
        direction = continuous[1]
        value = (35 if direction in ("left", "right") else 20) * (
            -1 if direction in ("left", "down") else 1
        )
        return validate_avatar(
            {
                "action": "continuous_turn",
                "yaw" if direction in ("left", "right") else "pitch": value,
            }
        ), hint
    # Exact destinations only: a location mentioned in a longer sentence is not
    # permission to move. Native navigation still decides reachability.
    aliases = {
        normalize(alias): place["id"] for place in LAYOUT["landmarks"] for alias in place["aliases"]
    }
    aliases.update({side + " colonnade": side for side in ("north", "east", "west")})
    place = re.fullmatch(
        r"(go to|walk to|run to|take me to|head to|visit|enter|face|look at) (?:the )?(.+)", words
    )
    if place and place[2] in aliases:
        action = "face" if place[1] in ("face", "look at") else "go_to"
        payload = {"action": action, "destination": aliases[place[2]]}
        if action == "go_to":
            payload["gait"] = "run" if place[1] == "run to" else "walk"
        return validate_avatar(payload), hint
    place = re.fullmatch(r"(corri|vai|portami|cammina) (?:al |alla |all ?)(.+)", words)
    if place and place[2] in ITALIAN_PLACES:
        destination = aliases.get(ITALIAN_PLACES[place[2]])
        if destination:
            return validate_avatar(
                {
                    "action": "go_to",
                    "destination": destination,
                    "gait": "run" if place[1] == "corri" else "walk",
                }
            ), "it"
    return None
