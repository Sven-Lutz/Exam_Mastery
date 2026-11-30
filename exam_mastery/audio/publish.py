"""Write audio episodes, transcripts, WebVTT chapters and the offline player into a build folder (…/build/Audio).

Incremental: an episode is rewritten only when its content hash or the synthesis settings changed; segment audio is
cached by hash(text, voice, backend, rate), so unchanged segments are never synthesised again.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from . import tts
from .episodes import EVIDENCE_NOTE, AudioError, build_episodes, canonical, unit_hash

MANIFEST_SCHEMA = "em-audio-manifest-v1"
BUILD_SCHEMA = "em-audio-build-v1"
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
PLAYER_ASSETS = ("em_tokens.css", "em_audio.css", "em_audio.js")
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; media-src 'self' blob:; img-src 'self' data:; "
       "font-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'")


def _write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = data.encode("utf-8") if isinstance(data, str) else data
    if path.is_file() and path.read_bytes() == data:
        return False
    fd, tmp = tempfile.mkstemp(prefix=".audio-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True


def _sha_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _slug(value):
    return re.sub(r"[^a-z0-9_-]", "-", value)


def derive_anchors(unit, build_dir):
    """Textbook/workbook page anchors from the built PDFs when present (same derivation as the Obsidian export)."""
    anchors = {"task_numbers": {t["id"]: i for i, t in enumerate(unit["assessments"], 1)},
               "textbook_pages": {}, "workbook_pages": {}}
    build_dir = Path(build_dir) if build_dir else None
    if not build_dir:
        return anchors
    try:
        import pymupdf
    except ImportError:
        return anchors
    try:
        if (build_dir / "Lehrbuch.pdf").is_file():
            with pymupdf.open(build_dir / "Lehrbuch.pdf") as doc:
                anchors["textbook_pages"] = {title.split(" ", 1)[-1].strip(): page for _, title, page in doc.get_toc()}
        if (build_dir / "Arbeitsbuch.pdf").is_file():
            with pymupdf.open(build_dir / "Arbeitsbuch.pdf") as doc:
                for number, page in enumerate(doc, 1):
                    for taskno in re.findall(r"^Aufgabe (\d+)\b", page.get_text(), re.M):
                        anchors["workbook_pages"].setdefault(int(taskno), number)
    except Exception:  # noqa: BLE001 - anchors are optional navigation; a damaged PDF must not block audio
        return {**anchors, "textbook_pages": {}, "workbook_pages": {}}
    return anchors


def _links(seg, build_dir):
    """Navigation from a segment into the four products; only to files that exist."""
    links = []
    anchor = seg.get("anchor") or {}
    has = (lambda name: bool(build_dir) and (Path(build_dir) / name).is_file())
    if anchor.get("textbook_page") and has("Lehrbuch.pdf"):
        links.append({"label": f"Lehrbuch S. {anchor['textbook_page']}: {anchor['section_title']}",
                      "href": f"../Lehrbuch.pdf#page={anchor['textbook_page']}"})
    elif anchor.get("teaching_id") and has("Interaktiv/index.html"):
        links.append({"label": "Abschnitt: " + anchor["section_title"],
                      "href": "../Interaktiv/index.html#teaching-" + _slug(anchor["teaching_id"])})
    for task in seg["refs"].get("assessments", []):
        if anchor.get("workbook_page") and anchor.get("assessment_id") == task and has("Arbeitsbuch.pdf"):
            links.append({"label": f"Arbeitsbuch, Aufgabe {anchor['task_number']}",
                          "href": f"../Arbeitsbuch.pdf#page={anchor['workbook_page']}"})
        if has("Interaktiv/index.html"):
            links.append({"label": "Aufgabe im Interaktiv lösen", "href": "../Interaktiv/index.html#exercise-" + _slug(task)})
    if seg["kind"] == "pause":
        return []
    for key in seg["refs"].get("cards", []) if seg["kind"] in ("question", "exam_question") else []:
        links.append({"label": "Anki-Karte " + key, "href": None})
    return links


def _clock(seconds):
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def _estimated_timeline(episode):
    t, out = 0.0, []
    for seg in episode["segments"]:
        start = t
        t += seg["duration_hint"] + (tts.GAP_SECONDS if seg["kind"] != "pause" and seg["text"] else 0)
        out.append((round(start, 3), round(t, 3)))
    return out


def chapters_vtt(episode):
    starts = {s["id"]: s["start"] for s in episode["segments"]}
    lines = ["WEBVTT", "", "NOTE Kapitel der Episode " + episode["episode_id"] + " (" + episode["content_hash"][:12] + ")", ""]
    chapters = episode["chapters"]
    for i, ch in enumerate(chapters):
        start = starts[ch["first_segment"]]
        end = starts[chapters[i + 1]["first_segment"]] if i + 1 < len(chapters) else episode["duration"]
        lines += [ch["id"], f"{_clock(start)} --> {_clock(max(end, start + 0.001))}", ch["title"].replace("-->", "→"), ""]
    return "\n".join(lines)


def transcript_md(episode, unit):
    claims = {c["id"]: c for c in unit.get("claims", [])}
    sources = {s["id"]: s for s in unit.get("sources", [])}
    first = {c["first_segment"]: c["title"] for c in episode["chapters"]}
    out = [f"# {episode['title']}", "", f"Kapitel: {episode['unit_title']}  ", f"Episode: `{episode['episode_id']}` · "
           f"Inhalt `{episode['content_hash'][:12]}` · ohne Modellaufrufe erzeugt", "", "> " + EVIDENCE_NOTE, ""]
    labels = {"question": "Frage", "exam_question": "Prüfungsfrage", "answer": "Antwort", "explanation": "Erklärung",
              "rubric": "Selbstkontrolle", "narration": "", "pause": "Pause"}
    for seg in episode["segments"]:
        if seg["id"] in first:
            out += [f"## {first[seg['id']]}", ""]
        stamp = _clock(seg["start"])[:8]
        if seg["kind"] == "pause":
            out += [f"*[{stamp}] Pause {seg['duration_hint']:g} s – {seg['display_text']}*", ""]
            continue
        label = labels[seg["kind"]]
        speaker = f"{seg['speaker']}: " if seg.get("speaker") else ""
        text = seg["display_text"] if not seg.get("speaker") else seg["display_text"][len(seg["speaker"]) + 2:]
        out.append(f"[{stamp}] " + (f"**{label}:** " if label else "") + speaker + text)
        refs = seg["refs"]
        cite = [sources[s].get("short") or s for s in refs.get("sources", []) if s in sources]
        extra = [f"Aussagen: {', '.join(refs['claims'])}"] if refs.get("claims") else []
        extra += [f"Quellen: {'; '.join(cite)}"] if cite else []
        extra += [f"Karten: {', '.join(refs['cards'])}"] if refs.get("cards") else []
        extra += [f"Aufgaben: {', '.join(refs['assessments'])}"] if refs.get("assessments") else []
        anchor = seg.get("anchor") or {}
        if anchor.get("section_title"):
            extra.append("Lehrbuch: " + anchor["section_title"] + (f", S. {anchor['textbook_page']}"
                                                                    if anchor.get("textbook_page") else ""))
        if extra:
            out.append("<small>" + " · ".join(html.escape(e, quote=False) for e in extra) + "</small>")
        out.append("")
    if episode["sources"]:
        out += ["## Quellen", ""]
        for s in episode["sources"]:
            out.append(f"- `{s['id']}` ({s.get('kind') or 'unbekannt'}): {s['locator']}")
        out.append("")
    used = sorted({c for seg in episode["segments"] for c in seg["refs"].get("claims", [])})
    if used:
        out += ["## Fachliche Aussagen", ""]
        out += [f"- `{c}` ({claims[c].get('evidence_status')}): {claims[c]['text']}" for c in used if c in claims]
        out.append("")
    return "\n".join(out)


def _player_html(title, home_href):
    nav = (f'<a class="au-home" href="{html.escape(home_href)}">Mastery – Startseite</a>' if home_href else "")
    return (
        '<!doctype html><html lang="de"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}"><meta name="referrer" content="no-referrer">'
        f'<title>Audio – {html.escape(title)}</title><link rel="stylesheet" href="em_tokens.css">'
        '<link rel="stylesheet" href="em_audio.css"></head><body>'
        f'<header class="au-top"><span class="au-brand">Mastery · Audio</span>{nav}</header>'
        '<main id="audio-app" class="au-shell" aria-live="off"><noscript><p>Der Player braucht JavaScript. Die '
        'Transkripte liegen als Markdown-Dateien in diesem Ordner.</p></noscript>'
        '<p class="au-loading">Audio wird geladen …</p></main>'
        '<script src="episodes.js"></script><script src="em_audio.js"></script></body></html>\n')


def _render_episode(episode, timeline, audio_name, backend, build_dir):
    rendered = json.loads(canonical(episode))
    for seg, (start, end) in zip(rendered["segments"], timeline):
        seg["start"], seg["end"] = start, end
        seg["links"] = _links(seg, build_dir)
    rendered["duration"] = timeline[-1][1] if timeline else 0.0
    rendered["render"] = {"audio": audio_name, "backend": backend.name, "voice": backend.voice, "rate": backend.rate,
                          "timing": "measured" if audio_name else "estimated"}
    return rendered


def publish(unit, out_dir, *, formats=None, backend="none", voice=None, rate=None, options=None, cache_dir=None,
            build_dir=None, home_href=None, log=None):
    """Build/refresh episodes in out_dir. Returns an em-audio-build-v1 report."""
    log = log or (lambda *_: None)
    out = Path(out_dir)
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise AudioError("Audio-Ordner ist umgeleitet oder keine Ordner")
    engine = tts.get_backend(backend, voice=voice, rate=rate, options=options)
    engine.check()        # an unavailable backend fails loudly; never a silent fallback to fake audio
    build_dir = Path(build_dir) if build_dir else (out.parent if (out.parent / "Lehrbuch.pdf").is_file() else None)
    anchors = derive_anchors(unit, build_dir)
    episodes, skipped = build_episodes(unit, formats, anchors)
    cache = Path(cache_dir) if cache_dir else out / ".segment-cache"
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != MANIFEST_SCHEMA or manifest.get("unit_id") != unit["unit_id"]:
            manifest = None
    except (OSError, ValueError):
        manifest = None
    manifest = manifest or {"schema": MANIFEST_SCHEMA, "unit_id": unit["unit_id"], "episodes": {}}
    settings = {"backend": engine.name, "identity": engine.identity(), "voice": engine.voice, "rate": engine.rate}
    report = {"schema": BUILD_SCHEMA, "unit_id": unit["unit_id"], "unit_hash": unit_hash(unit), "backend": engine.name,
              "model_calls": 0, "network_calls": 0, "competence_evidence": False, "episodes": [],
              "synthesized_segments": 0, "reused_segments": 0, "player": str(out / "index.html")}
    for fmt, reason in skipped.items():
        report["episodes"].append({"format": fmt, "status": "SKIPPED", "reason": reason})
        old = manifest["episodes"].pop(fmt, None)
        if old:
            for name in old.get("files", []):
                (out / name).unlink(missing_ok=True)
    if "authored" in (formats or ["authored"]):
        current = {e["slug"] for e in episodes}
        for slug in [s for s in manifest["episodes"] if s.startswith("authored-") and s not in current]:
            for name in manifest["episodes"].pop(slug).get("files", []):
                (out / name).unlink(missing_ok=True)
    for episode in episodes:
        slug = episode["slug"]
        old = manifest["episodes"].get(slug) or {}
        files = [slug + ".json", slug + ".md", slug + ".vtt"]
        same = (old.get("content_hash") == episode["content_hash"] and old.get("settings") == settings
                and all((out / f).is_file() for f in old.get("files", files))
                and (not old.get("audio") or (out / old["audio"]).is_file()
                     and _sha_file(out / old["audio"]) == old.get("audio_sha256")))
        if same:
            report["episodes"].append({"format": episode["format"], "slug": slug, "status": "UNCHANGED",
                                       "segments": len(episode["segments"]), "synthesized": 0,
                                       "audio": old.get("audio"), "duration": old.get("duration")})
            continue
        made = reused = 0
        audio_name = None
        if engine.produces_audio:
            texts = [s["text"] for s in episode["segments"] if s["text"]]
            paths, made, reused = tts.synthesize_segments(engine, texts, cache)
            wav = out / (slug + ".wav")
            timeline = tts.assemble(episode, paths, wav)
            audio_name = wav.name
            m4a = out / (slug + ".m4a")
            if tts.to_m4a(wav, m4a):
                wav.unlink()
                audio_name = m4a.name
            else:
                m4a.unlink(missing_ok=True)
        else:
            timeline = _estimated_timeline(episode)
            for stale in (slug + ".wav", slug + ".m4a"):
                (out / stale).unlink(missing_ok=True)
        rendered = _render_episode(episode, timeline, audio_name, engine, build_dir)
        _write(out / (slug + ".json"), json.dumps(rendered, ensure_ascii=False, indent=1) + "\n")
        _write(out / (slug + ".md"), transcript_md(rendered, unit))
        _write(out / (slug + ".vtt"), chapters_vtt(rendered))
        entry = {"episode_id": episode["episode_id"], "format": episode["format"], "title": episode["title"],
                 "content_hash": episode["content_hash"], "settings": settings, "files": files,
                 "audio": audio_name, "duration": rendered["duration"], "segments": len(episode["segments"])}
        if audio_name:
            entry["audio_sha256"] = _sha_file(out / audio_name)
            entry["files"] = files + [audio_name]
        manifest["episodes"][slug] = entry
        report["synthesized_segments"] += made
        report["reused_segments"] += reused
        report["episodes"].append({"format": episode["format"], "slug": slug, "status": "BUILT",
                                   "segments": len(episode["segments"]), "synthesized": made, "reused": reused,
                                   "math_fallbacks": episode["speech"]["math_fallbacks"], "audio": audio_name,
                                   "duration": rendered["duration"]})
        log(f"  {slug}: {len(episode['segments'])} Segmente, {made} neu synthetisiert, {reused} aus dem Cache")
    manifest["unit_hash"] = report["unit_hash"]
    _write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    _write_player(out, unit, manifest, home_href)
    return report


def _write_player(out, unit, manifest, home_href):
    order = ["preview", "recap", "misconceptions", "oral_exam"]
    slugs = sorted(manifest["episodes"], key=lambda s: (order.index(s) if s in order else len(order), s))
    data = {"schema": "em-audio-player-v1", "unit_id": unit["unit_id"], "title": unit["title"],
            "storage_key": "em-audio-v1", "evidence_note": EVIDENCE_NOTE, "episodes": []}
    for slug in slugs:
        ep = json.loads((out / (slug + ".json")).read_text(encoding="utf-8"))
        data["episodes"].append({
            "slug": slug, "episode_id": ep["episode_id"], "format": ep["format"], "title": ep["title"],
            "content_hash": ep["content_hash"], "audio": ep["render"]["audio"], "duration": ep["duration"],
            "vtt": slug + ".vtt", "transcript": slug + ".md", "timing": ep["render"]["timing"],
            "chapters": ep["chapters"],
            "segments": [{k: s.get(k) for k in ("id", "kind", "display_text", "start", "end", "stop", "speaker",
                                                "links", "duration_hint")} for s in ep["segments"]]})
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    _write(out / "episodes.js", "window.EM_AUDIO_DATA = " + payload + ";\n")
    for name in PLAYER_ASSETS:
        _write(out / name, (TEMPLATES / name).read_bytes())
    _write(out / "index.html", _player_html(unit["title"], home_href))

