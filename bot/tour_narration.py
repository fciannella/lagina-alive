"""Cancel stale translations before they can speak over a question or a new visit."""
import asyncio

from loguru import logger
from pipecat.frames.frames import TTSSpeakFrame

from tour_language import RETRY


class TourNarrator:
    def __init__(self, state, language, queue, send):
        self.state, self.language, self.queue, self.send = state, language, queue, send
        self.pending = None
        self.generation = 0

    def cancel(self):
        self.generation += 1
        if self.pending and not self.pending.done():
            self.pending.cancel()

    async def close(self):
        self.cancel()
        if self.pending:
            await asyncio.gather(self.pending, return_exceptions=True)

    def say(self, text, event):
        self.cancel()
        self.pending = asyncio.create_task(self._say(text, event, self.generation))

    async def _say(self, text, event, generation):
        world = dict(self.state.world)
        language = self.state.language
        try:
            text = await self.language.localize(text, language)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.warning("Tour translation unavailable ({})", type(error).__name__)
            # Never mark a failed introduction as explained or speak English as fallback.
            text = RETRY[language]
            event = "retry"
        current = self.state.world
        if generation != self.generation or language != self.state.language:
            return
        if not current.get("active") or current.get("session") != world.get("session"):
            return
        if event == "started":
            if current.get("leg", 0) > 1 or current.get("paused"):
                return
        elif current.get("leg") != world.get("leg"):
            return
        if event in ("arrived", "replay"):
            if current.get("phase") != "arrived" or current.get("paused"):
                return
            await self.send({"type": "tour-narration", "session": world["session"], "leg": world["leg"]})
        await self.queue(TTSSpeakFrame(text))
        logger.info("Tour speech: {} / {} / {}", event, world.get("stop"), language)
