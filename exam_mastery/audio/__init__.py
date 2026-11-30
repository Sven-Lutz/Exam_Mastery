"""Audio learning as a modality of the four existing products (docs/AUDIO.md), not a fifth product.

Episodes are deterministic transformations of an already verified em-experience-v1 unit (no model calls); authored
dialogue formats come only from the unit's optional `audio` section. Listening is never competence evidence.
"""
from .episodes import AUTHORED, GENERATED, AudioError, build_episodes, check_order, check_refs
from .publish import publish
from .speech import Unspeakable, speak_latex, speakable
from .tts import BACKENDS, TTSUnavailable

FORMATS = (*GENERATED, "authored")
__all__ = ["AUTHORED", "BACKENDS", "FORMATS", "GENERATED", "AudioError", "TTSUnavailable", "Unspeakable",
           "build_episodes", "check_order", "check_refs", "publish", "speak_latex", "speakable"]
