"""Provider selection for Lagina's speech recognition and synthesis."""

from dataclasses import dataclass, field

from pipecat.services.assemblyai.stt import is_u3_pro_model
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.stt_service import STTService
from pipecat.services.tts_service import TTSService

from config import ASSEMBLYAI_MODEL, OPENROUTER_TTS_MODEL, env_value, provider, require
from openrouter_stt import OpenRouterSTTService
from openrouter_tts import OpenRouterTTSService
from services import FluxSTTService, RoomAssemblyAISTTService

STT_OPTIONS = {
    "openrouter": ("OPENROUTER_API_KEY", "LAGINA_STT_MODEL", "google/gemini-3.1-flash-lite"),
    "assemblyai": ("ASSEMBLYAI_API_KEY", "ASSEMBLYAI_MODEL", ASSEMBLYAI_MODEL),
    "deepgram": ("DEEPGRAM_API_KEY", "LAGINA_DEEPGRAM_MODEL", "flux-general-multi"),
}
TTS_OPTIONS = {
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_TTS_MODEL", OPENROUTER_TTS_MODEL),
    "cartesia": ("CARTESIA_API_KEY", "LAGINA_CARTESIA_MODEL", "sonic-3.6"),
}
KEYTERMS = ("Lagina", "Thaleia", "Hekate", "Stratonikeia", "kleidophoros", "pomegranate", "melagrana")


@dataclass(frozen=True)
class TourVoiceSettings:
    stt_provider: str
    stt_model: str
    stt_api_key: str = field(repr=False)
    tts_provider: str
    tts_model: str
    tts_api_key: str = field(repr=False)
    tts_voice: str

    @classmethod
    def from_env(cls):
        stt = provider("LAGINA_STT_PROVIDER", "openrouter", tuple(STT_OPTIONS))
        tts = provider("LAGINA_TTS_PROVIDER", "openrouter", tuple(TTS_OPTIONS))
        stt_key, stt_model_setting, stt_default = STT_OPTIONS[stt]
        tts_key, tts_model_setting, tts_default = TTS_OPTIONS[tts]
        stt_model = env_value(stt_model_setting, stt_default)
        if stt == "assemblyai" and not is_u3_pro_model(stt_model):
            raise RuntimeError("set ASSEMBLYAI_MODEL to a Universal-3 Pro streaming model for Lagina")
        return cls(
            stt_provider=stt,
            stt_model=stt_model,
            stt_api_key=require(stt_key),
            tts_provider=tts,
            tts_model=env_value(tts_model_setting, tts_default),
            tts_api_key=require(tts_key),
            tts_voice=(
                require("LAGINA_CARTESIA_VOICE_ID")
                if tts == "cartesia"
                else env_value("TTS_VOICE_GUIDE", "eve")
            ),
        )

    def build_stt(self) -> STTService:
        if self.stt_provider == "openrouter":
            return OpenRouterSTTService(api_key=self.stt_api_key, model=self.stt_model)
        if self.stt_provider == "assemblyai":
            return RoomAssemblyAISTTService(
                api_key=self.stt_api_key,
                sample_rate=16000,
                vad_force_turn_endpoint=False,
                settings=RoomAssemblyAISTTService.Settings(
                    model=self.stt_model, keyterms_prompt=list(KEYTERMS), format_turns=False,
                ),
            )
        return FluxSTTService(
            api_key=self.stt_api_key,
            sample_rate=16000,
            settings=FluxSTTService.Settings(model=self.stt_model, keyterm=list(KEYTERMS)),
        )

    def build_tts(self) -> TTSService:
        if self.tts_provider == "openrouter":
            return OpenRouterTTSService(
                api_key=self.tts_api_key, model=self.tts_model, voice=self.tts_voice,
            )
        return CartesiaTTSService(
            api_key=self.tts_api_key,
            sample_rate=24000,
            settings=CartesiaTTSService.Settings(
                model=self.tts_model, voice=self.tts_voice, language=None,
            ),
        )

    def voice_for(self, speaker: str, catalogue_voice: str) -> str:
        if speaker == "guide":
            return self.tts_voice
        if self.tts_provider == "cartesia":
            return env_value(f"LAGINA_CARTESIA_VOICE_{speaker.upper()}", self.tts_voice)
        return env_value(f"TTS_VOICE_{speaker.upper()}", catalogue_voice)
