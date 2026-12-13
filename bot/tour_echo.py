"""A conservative transcript safeguard alongside the Mac's acoustic echo cancellation.

It suppresses recognizable copies of currently playing speech before they reach
Pipecat's turn-start detector. This is not a replacement for acoustic cancellation.
Questions, corrections and stop requests remain available for interruption.
"""
from collections import deque
from difflib import SequenceMatcher
import re
import time

from pipecat.frames.frames import BotStartedSpeakingFrame, BotStoppedSpeakingFrame, Frame, InterimTranscriptionFrame, TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


def words(text):
    return re.sub(r"[^\w\s]", " ", text.lower().replace("’", "'").replace("'", "")).split()


def sounds_like_echo(text, references, *, interim=False):
    tokens = words(text)
    if len(tokens) < 2:
        return False
    # Preserve questions, explicit corrections and the visitor's emergency stop.
    if tokens[0] in {"who", "what", "why", "where", "when", "how", "can", "could", "would", "did", "do", "does", "is", "are", "was", "were", "tell", "explain", "stop", "wait", "pause", "chi", "cosa", "perché", "perche", "dove", "quando", "come", "puoi", "potresti", "spiega", "fermati", "aspetta", "pausa"}:
        return False
    if tokens[0] in {"qui", "quoi", "pourquoi", "où", "quand", "comment", "arrête", "attends",
                     "quién", "qué", "por", "dónde", "cuándo", "cómo", "para", "espera",
                     "wer", "was", "warum", "wo", "wann", "wie", "halt", "stopp", "warte",
                     "quem", "qual", "onde", "quando", "como", "pare", "espere",
                     "кто", "что", "почему", "где", "когда", "как", "стой", "подожди",
                     "kim", "ne", "neden", "nerede", "nasıl", "dur", "bekle"}:
        return False
    if "?" in text or "？" in text or "؟" in text:
        return False
    # Interrogatives need not be the first word (e.g. Turkish "Burada kim...").
    if any(t in tokens for t in ("kim", "neden", "nerede", "nasıl", "pourquoi", "quién", "qué", "dónde", "warum", "кто", "почему")):
        return False
    if any(t in tokens for t in ("not", "dont", "never", "non", "no", "ne", "pas", "nicht", "não", "не")) or tokens in (["hold", "on"], ["hang", "on"]):
        return False
    for reference in references:
        reference_tokens = words(reference)
        match = SequenceMatcher(None, tokens, reference_tokens, autojunk=False).find_longest_match()
        if interim and len(tokens) <= 3 and match.size == len(tokens):
            return True
        if match.size >= 3 and match.size / len(tokens) >= .65:
            return True
        # ASR sometimes splits proper names differently: "a Lagina" becomes
        # "alla Gina". Compare short contiguous phrases without word boundaries
        # so the guide's greeting cannot interrupt itself. The question/stop/
        # correction protections above still take precedence over this check.
        compact = "".join(tokens)
        if len(tokens) >= 3 and len(compact) >= 14:
            for start, first in enumerate(reference_tokens):
                if first[:3] != tokens[0][:3]:
                    continue
                for count in range(max(2,len(tokens)-1),len(tokens)+2):
                    candidate = "".join(reference_tokens[start:start+count])
                    if SequenceMatcher(None,compact,candidate,autojunk=False).ratio() >= .92:
                        return True
    return False


class TourEchoGuard(FrameProcessor):
    def __init__(self):
        super().__init__()
        self.references = deque(maxlen=4)
        self.playing = False
        self.tail_until = 0

    def expect(self, text):
        self.references.append((time.monotonic(), text))

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        now = time.monotonic()
        if isinstance(frame, BotStartedSpeakingFrame):
            self.playing = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self.playing = False
            self.tail_until = now + 2
        elif isinstance(frame, (InterimTranscriptionFrame, TranscriptionFrame)) and direction == FrameDirection.DOWNSTREAM:
            if self.playing or now < self.tail_until:
                references = [text for when, text in self.references if now-when < 60]
                if sounds_like_echo(frame.text, references, interim=isinstance(frame, InterimTranscriptionFrame)):
                    return
        await self.push_frame(frame, direction)
