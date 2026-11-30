"""Optional authored `audio` section of an em-experience-v1 unit (backward compatible; absent = nothing to check).

Shape::

    "audio": {"episodes": [{
        "id": "audio/deep-dive-softmax", "format": "deep_dive|debate|research_podcast|case_study",
        "title": "…", "speakers": [{"id": "a", "label": "Moderation"}],          # speakers optional
        "segments": [
            {"kind": "narration|question|answer|explanation", "text": "…", "speaker": "a",
             "chapter": "optional new chapter title", "refs": {"claims": ["…"], "teaching": ["…"]}},
            {"kind": "pause", "seconds": 8, "prompt": "optional on-screen prompt", "stop": true}]}]}

The engine never writes this dialogue; it only validates and plays what an author (human or an authorised authoring
session) wrote. Grounded units need claim references on every spoken segment, like every other section.
"""
from __future__ import annotations

FORMATS = ("deep_dive", "debate", "research_podcast", "case_study")
SPOKEN = ("narration", "question", "answer", "explanation")
REF_KEYS = ("claims", "competencies", "cards", "assessments", "sources", "teaching", "misconceptions")
MAX_EPISODES, MAX_SEGMENTS, MAX_TEXT = 16, 200, 4000


def _text(value, limit):
    return isinstance(value, str) and value.strip() and len(value) <= limit


def validate_audio(unit, known):
    """Structural errors of unit['audio']. `known` maps ref kinds to sets of valid IDs."""
    from ..learning.experience import SEMANTIC_ID
    section = unit.get("audio")
    if not isinstance(section, dict) or set(section) - {"episodes"}:
        return ["audio: expected object with 'episodes'"]
    episodes = section.get("episodes")
    if not isinstance(episodes, list) or not 1 <= len(episodes) <= MAX_EPISODES:
        return [f"audio.episodes: list of 1..{MAX_EPISODES} episodes required"]
    errors, seen = [], set()
    grounded = unit.get("source_mode") == "grounded"
    for index, ep in enumerate(episodes):
        where = f"audio.episodes[{index}]"
        if not isinstance(ep, dict):
            errors.append(where + ": expected object")
            continue
        key = ep.get("id")
        if not isinstance(key, str) or not SEMANTIC_ID.fullmatch(key) or key in seen:
            errors.append(where + ": invalid or duplicate semantic ID")
        seen.add(key)
        if ep.get("format") not in FORMATS:
            errors.append(where + ": format must be one of " + ", ".join(FORMATS))
        if not _text(ep.get("title"), 120):
            errors.append(where + ": title required (at most 120 characters)")
        speakers = ep.get("speakers", [])
        if not isinstance(speakers, list) or len(speakers) > 6 or not all(
                isinstance(s, dict) and isinstance(s.get("id"), str) and _text(s.get("label"), 60) for s in speakers):
            errors.append(where + ": speakers must be at most 6 objects with id and label")
            speakers = []
        speaker_ids = {s["id"] for s in speakers}
        segments = ep.get("segments")
        if not isinstance(segments, list) or not 1 <= len(segments) <= MAX_SEGMENTS:
            errors.append(where + f": 1..{MAX_SEGMENTS} segments required")
            continue
        state = "none"
        for j, seg in enumerate(segments):
            at = f"{where}.segments[{j}]"
            if not isinstance(seg, dict):
                errors.append(at + ": expected object")
                continue
            kind = seg.get("kind")
            if kind == "pause":
                seconds = seg.get("seconds")
                if type(seconds) not in (int, float) or not 1 <= seconds <= 300:
                    errors.append(at + ": pause needs seconds between 1 and 300")
                if "prompt" in seg and not _text(seg["prompt"], 300):
                    errors.append(at + ": prompt must be a short nonempty string")
                if "stop" in seg and not isinstance(seg["stop"], bool):
                    errors.append(at + ": stop must be true or false")
                if state == "asked":
                    state = "paused"
            elif kind in SPOKEN:
                if not _text(seg.get("text"), MAX_TEXT):
                    errors.append(at + f": text required (at most {MAX_TEXT} characters)")
                if "speaker" in seg and seg["speaker"] not in speaker_ids:
                    errors.append(at + ": unknown speaker")
                if kind == "question":
                    state = "asked"
                elif kind in ("answer", "explanation") and state not in ("paused", "answered"):
                    errors.append(at + f": {kind} must follow a pause after its question (no answer before the pause)")
                if kind == "answer" and state == "paused":
                    state = "answered"
            else:
                errors.append(at + ": kind must be pause or one of " + ", ".join(SPOKEN))
                continue
            if "chapter" in seg and not _text(seg["chapter"], 120):
                errors.append(at + ": chapter title must be a short nonempty string")
            refs = seg.get("refs", {})
            if not isinstance(refs, dict) or set(refs) - set(REF_KEYS):
                errors.append(at + ": refs must map " + "|".join(REF_KEYS) + " to ID lists")
                continue
            for ref_kind, values in refs.items():
                if not isinstance(values, list) or any(v not in known.get(ref_kind, ()) for v in values):
                    errors.append(f"{at}.refs.{ref_kind}: unknown reference")
            if grounded and kind in SPOKEN and not refs.get("claims"):
                errors.append(at + ": grounded audio segment requires claim refs")
    return errors
