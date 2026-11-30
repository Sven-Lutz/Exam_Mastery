"""Audio for one course chapter of the Mastery library: courses/<slug>/chapters/<id>/build/Audio (player + episodes).

The segment cache lives next to the build (chapters/<id>/audio-cache), so a rebuilt chapter re-synthesises only
segments whose text changed. Works without a prior build-chapter (the player then links nowhere into the products).
"""
from __future__ import annotations

import json

from .episodes import AudioError
from .publish import publish
from .tts import TTSUnavailable

HOME_FROM_AUDIO = "../../../../../../index.html"   # Audio -> build -> <id> -> chapters -> <slug> -> courses -> home


def chapter_audio(slug, cid, home=None, *, formats=None, backend="none", voice=None, rate=None, options=None, log=None):
    from ..mastery import MasteryError, resolve_home
    from ..mastery.courses import _chapter, load_course
    root = resolve_home(home)
    cdir, course = load_course(slug, root)
    _chapter(course, cid)
    chdir = cdir / "chapters" / cid
    if chdir.is_symlink() or (chdir / "build").is_symlink():
        raise MasteryError("Umgeleiteter Kapitelordner")
    unit_path = chdir / "unit.json"
    if not unit_path.is_file():
        raise MasteryError(f"{unit_path} fehlt. Erst erarbeiten, dann bauen: mastery build-chapter {slug} {cid}")
    try:
        unit = json.loads(unit_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise MasteryError(f"unit.json ist kein gültiges JSON: {exc}") from exc
    build = chdir / "build"
    try:
        report = publish(unit, build / "Audio", formats=formats, backend=backend, voice=voice, rate=rate,
                         options=options, cache_dir=chdir / "audio-cache",
                         build_dir=build if (build / "Lehrbuch.pdf").is_file() else None,
                         home_href=HOME_FROM_AUDIO, log=log)
    except TTSUnavailable:
        raise
    except AudioError as exc:
        raise MasteryError(str(exc)) from exc
    report["url_path"] = f"courses/{slug}/chapters/{cid}/build/Audio/index.html"
    return report
