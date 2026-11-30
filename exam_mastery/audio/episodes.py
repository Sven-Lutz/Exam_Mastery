"""Deterministic audio episodes from a verified em-experience-v1 unit (pure transformation, no model calls).

Generated formats reuse only content the unit already carries: section titles, definitions, summaries, cards,
misconception specs, assessments with rubric. Formats that need authored dialogue (deep dive, debate, research podcast,
case study) come only from the optional authored `audio` section of the unit (see `authored.py`); nothing here writes
dialogue. Listening to an episode is never competence evidence.
"""
from __future__ import annotations

import hashlib
import json
import re

from .speech import speakable

EPISODE_SCHEMA = "em-audio-episode-v1"
GENERATED = {
    "preview": {"title": "Vorschau: Begriffe und Leitfragen",
                "principles": ["multimedia"], "claims": ["mm.1"],
                "rationale": "Pre-Training und Segmentierung (Mayer): Begriffe vor dem Lesen, Kapitel in Abschnitten."},
    "recap": {"title": "Kapitelwiederholung mit Abrufpausen",
              "principles": ["retrieval_practice", "feedback"], "claims": [],
              "rationale": "Abruf vor der Antwort, danach unmittelbare Rückmeldung."},
    "misconceptions": {"title": "Fehlvorstellungen prüfen",
                       "principles": ["feedback", "retrieval_practice"], "claims": [],
                       "rationale": "Urteil vor der Korrektur; Korrektur mit Begründung statt bloßer Lösung."},
    "oral_exam": {"title": "Mündliche Prüfungssimulation",
                  "principles": ["retrieval_practice", "self_explanation"], "claims": [],
                  "rationale": "Gesprochene Antwort vor dem Lösungsumriss; Rubrik zur Selbstkontrolle."},
}
AUTHORED = {"deep_dive": "Vertiefung", "debate": "Wissenschaftliche Debatte",
            "research_podcast": "Forschungspodcast", "case_study": "Fallstudie"}
KINDS = ("narration", "question", "pause", "answer", "explanation", "exam_question", "rubric")
REF_KEYS = ("claims", "competencies", "cards", "assessments", "sources", "teaching", "misconceptions")
EVIDENCE_NOTE = ("Hören ist kein Kompetenznachweis. Pausen, Antworten im Kopf und die Selbstkontrolle an der Rubrik "
                 "sind Lernhandlungen; sie werden nicht in den Lernstand übernommen.")
WORDS_PER_SECOND = 2.4


class AudioError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(value):
    data = value if isinstance(value, bytes) else canonical(value).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def unit_hash(unit):
    return sha256(unit)


def _speech_seconds(text):
    return round(0.6 + len(text.split()) / WORDS_PER_SECOND, 1) if text else 0.0


def _clamp(value, low, high):
    return max(low, min(high, value))


def _label(key):
    return key.rsplit("/", 1)[-1].replace("-", " ").replace("_", " ")


class _Episode:
    def __init__(self, unit, fmt, title, anchors):
        self.unit, self.fmt, self.title, self.anchors = unit, fmt, title, anchors or {}
        self.segments, self.chapters = [], []
        self.claims = {c["id"]: c for c in unit.get("claims", [])}
        self.fallbacks = 0

    def chapter(self, title):
        self.chapters.append({"title": title, "first": len(self.segments)})

    def refs(self, item=None, **extra):
        refs = {k: [] for k in REF_KEYS}
        if item:
            refs["claims"] += item.get("claim_ids", [])
            refs["competencies"] += item.get("competency_ids", [])
        for key, values in extra.items():
            refs[key] += [v for v in values if v]
        refs["sources"] += [s for c in refs["claims"] for s in self.claims.get(c, {}).get("source_refs", [])]
        return {k: sorted(set(v)) for k, v in refs.items() if v}

    def add(self, kind, display, *, refs=None, section=None, spoken=None, prefix="", pause=None, stop=True,
            anchor=None):
        assert kind in KINDS
        seg = {"id": f"{self.fmt}-{len(self.segments) + 1:03d}", "kind": kind}
        if kind == "pause":
            seg.update(text="", display_text=display, duration_hint=float(pause), stop=bool(stop))
        else:
            speech = speakable(spoken if spoken is not None else display, unit=self.unit, section=section)
            self.fallbacks += len(speech.fallbacks)
            text = (prefix + " " + speech.text).strip() if prefix else speech.text
            seg.update(text=text, display_text=display, duration_hint=_speech_seconds(text))
        seg["refs"] = refs or {}
        if anchor:
            seg["anchor"] = anchor
        self.segments.append(seg)
        return seg

    def section_anchor(self, teaching):
        title = teaching.get("section_title") or _label(teaching["id"])
        anchor = {"teaching_id": teaching["id"], "section_title": title}
        page = self.anchors.get("textbook_pages", {}).get(title)
        if page:
            anchor["textbook_page"] = page
        return anchor

    def task_anchor(self, task):
        number = self.anchors.get("task_numbers", {}).get(task["id"])
        anchor = {"assessment_id": task["id"]}
        if number:
            anchor["task_number"] = number
            page = self.anchors.get("workbook_pages", {}).get(number)
            if page:
                anchor["workbook_page"] = page
        return anchor

    def result(self, extra=None):
        if not any(s["kind"] != "narration" for s in self.segments) and self.fmt not in ("preview",) and \
                self.fmt not in AUTHORED:
            return None
        chapters = [{"id": f"{self.fmt}-k{i + 1:02d}", "title": c["title"], "first_segment": self.segments[c["first"]]["id"]}
                    for i, c in enumerate(self.chapters) if c["first"] < len(self.segments)]
        meta = GENERATED.get(self.fmt) or {}
        episode = {
            "schema": EPISODE_SCHEMA, "episode_id": self.unit["unit_id"] + "/" + self.fmt, "unit_id": self.unit["unit_id"],
            "unit_title": self.unit["title"], "format": self.fmt, "slug": self.fmt, "title": self.title, "language": "de",
            "origin": "authored" if self.fmt in AUTHORED else "generated_from_unit",
            "generator": {"model_calls": 0, "network_calls": 0, "method": "deterministic_transformation"},
            "evidence": {"competence_evidence": False, "note": EVIDENCE_NOTE,
                         "design_basis": {"principles": meta.get("principles", []), "claims": meta.get("claims", []),
                                          "rationale": meta.get("rationale", ""),
                                          "audio_transfer": "DESIGN_HYPOTHESIS"}},
            "speech": {"math_fallbacks": self.fallbacks},
            "segments": self.segments, "chapters": chapters,
            "sources": [{"id": s["id"], "kind": s.get("kind"), "locator": s["locator"], "short": s.get("short")}
                        for s in self.unit.get("sources", [])
                        if any(s["id"] in seg["refs"].get("sources", []) for seg in self.segments)],
            **(extra or {}),
        }
        episode["content_hash"] = sha256(episode)
        return episode


def _section_for(unit, competency_ids):
    wanted = set(competency_ids or [])
    for teaching in unit["teaching"]:
        if wanted & set(teaching.get("competency_ids", [])):
            return teaching
    return None


def _section_title(teaching):
    return teaching.get("section_title") or _label(teaching["id"]) if teaching else None


def _card_qa(card):
    if card.get("kind") == "cloze":
        text = card.get("text") or ""
        gaps = re.findall(r"\{\{c\d+::(.*?)(?:::[^}]*)?\}\}", text)
        question = re.sub(r"\{\{c\d+::.*?\}\}", "[…]", text)
        spoken_q = re.sub(r"\{\{c\d+::.*?\}\}", " Lücke ", text)
        return question, spoken_q, "; ".join(gaps)
    return card.get("front") or "", None, card.get("answer") or ""


def preview(unit, anchors=None):
    ep = _Episode(unit, "preview", GENERATED["preview"]["title"], anchors)
    ep.chapter("Worum es geht")
    ep.add("narration", f"Vorschau auf das Kapitel: {unit['title']}.",
           spoken=f"Vorschau auf das Kapitel {unit['title']}. Sie hören die Abschnitte, die zentralen Begriffe "
                  "und die Fragen, auf die das Kapitel antwortet. Die Vorschau ersetzt nicht das Durcharbeiten.")
    titles = [_section_title(t) for t in unit["teaching"]]
    ep.add("narration", "Aufbau: " + "; ".join(f"{i}. {t}" for i, t in enumerate(titles, 1)),
           spoken=f"Das Kapitel hat {len(titles)} Abschnitte. " + " ".join(
               f"Abschnitt {i}: {t}." for i, t in enumerate(titles, 1)),
           refs=ep.refs(teaching=[t["id"] for t in unit["teaching"]]))
    terms = [(t, b) for t in unit["teaching"] for b in t.get("blocks", []) or [] if b.get("type") == "definition"]
    if terms:
        ep.chapter("Begriffe vorab")
        for teaching, block in terms:
            ep.add("narration", f"**{block['term']}**: {block['md']}", spoken=f"Begriff: {block['term']}. {block['md']}",
                   section=_section_title(teaching), refs=ep.refs(teaching, teaching=[teaching["id"]]),
                   anchor=ep.section_anchor(teaching))
    goals = [c for c in unit["competencies"] if c.get("description") or c.get("title")]
    if goals:
        ep.chapter("Ziele")
        ep.add("narration", "Am Ende sollen Sie können: " + "; ".join(c.get("description") or c["title"] for c in goals),
               spoken="Am Ende sollen Sie Folgendes können. " + " ".join(
                   (c.get("description") or c["title"]).rstrip(".") + "." for c in goals),
               refs=ep.refs(competencies=[c["id"] for c in goals]))
    questions, seen = [], set()
    for card in unit.get("cards", []):
        comps = tuple(card.get("competency_ids", []))
        if comps in seen or card.get("kind") == "cloze":
            continue
        seen.add(comps)
        questions.append(card)
    if questions:
        ep.chapter("Leitfragen für das Lesen")
        ep.add("narration", "Behalten Sie beim Lesen diese Fragen im Kopf. Die Antworten kommen im Kapitel, nicht hier.")
        for card in questions[:6]:
            section = _section_for(unit, card.get("competency_ids"))
            ep.add("question", card["front"], prefix="Leitfrage:", section=_section_title(section),
                   refs=ep.refs(card, cards=[card["key"]]),
                   anchor=ep.section_anchor(section) if section else None)
            ep.add("pause", "Kurz überlegen: Was wissen Sie schon darüber?", pause=3, stop=False)
    return ep.result()


def recap(unit, anchors=None):
    ep = _Episode(unit, "recap", GENERATED["recap"]["title"], anchors)
    cards = [c for c in unit.get("cards", []) if (c.get("front") or c.get("text")) and (c.get("answer") or c.get("text"))]
    if not cards:
        return None
    ep.chapter("Einstieg")
    ep.add("narration", f"Wiederholung: {unit['title']}.",
           spoken=f"Wiederholung zum Kapitel {unit['title']}. Nach jeder Frage folgt eine Pause. Antworten Sie in der "
                  "Pause laut oder in Gedanken, bevor Sie die Lösung hören.")
    used = set()
    groups = []
    for teaching in unit["teaching"]:
        comps = set(teaching.get("competency_ids", []))
        own = [c for c in cards if c["key"] not in used and comps & set(c.get("competency_ids", []))]
        used.update(c["key"] for c in own)
        summaries = [b for b in teaching.get("blocks", []) or [] if b.get("type") == "summary"]
        if own or summaries:
            groups.append((teaching, summaries, own))
    rest = [c for c in cards if c["key"] not in used]
    if rest:
        groups.append((None, [], rest))
    for teaching, summaries, own in groups:
        title = _section_title(teaching) if teaching else "Weitere Fragen"
        ep.chapter(title)
        anchor = ep.section_anchor(teaching) if teaching else None
        ep.add("narration", title, spoken=("Abschnitt: " + title + ".") if teaching else "Weitere Fragen.",
               refs=ep.refs(teaching, teaching=[teaching["id"]]) if teaching else {}, anchor=anchor)
        for block in summaries:
            ep.add("narration", block["md"], prefix="Kurz zusammengefasst:", section=title,
                   refs=ep.refs(teaching, teaching=[teaching["id"]]), anchor=anchor)
        for card in own:
            question, spoken_q, answer = _card_qa(card)
            refs = ep.refs(card, cards=[card["key"]])
            ep.add("question", question, spoken=spoken_q, prefix="Frage:", section=title, refs=refs, anchor=anchor)
            ep.add("pause", "Abrufpause – erst antworten, dann weiterhören.",
                   pause=_clamp(round(4 + 0.5 * len(answer.split())), 5, 15), refs=refs)
            ep.add("answer", answer, prefix="Antwort:", section=title, refs=refs, anchor=anchor)
            if card.get("explanation"):
                ep.add("explanation", card["explanation"], section=title, refs=refs, anchor=anchor)
    return ep.result()


def misconceptions(unit, anchors=None):
    specs = unit.get("misconceptions") or []
    if not specs:
        return None
    ep = _Episode(unit, "misconceptions", GENERATED["misconceptions"]["title"], anchors)
    ep.chapter("Einstieg")
    ep.add("narration", "Sie hören Aussagen. Entscheiden Sie in der Pause: Stimmt das? Begründen Sie kurz.")
    teaching = {t["id"]: t for t in unit["teaching"]}
    for spec in specs:
        section = teaching.get(spec.get("worked_example_id")) or _section_for(unit, spec.get("competency_ids"))
        title = _section_title(section)
        anchor = ep.section_anchor(section) if section else None
        refs = ep.refs(spec, misconceptions=[spec["id"]],
                       teaching=[section["id"]] if section else [],
                       assessments=[spec["contrast_task_id"]] if spec.get("contrast_task_id") else [])
        ep.chapter(spec["label"])
        ep.add("question", "Stimmt das? " + spec["wrong_example"], section=title, refs=refs, anchor=anchor)
        ep.add("pause", "Stimmt das? Urteil und Begründung, bevor die Korrektur kommt.", pause=8, refs=refs)
        ep.add("answer", spec["corrected_example"], prefix="Nein, das stimmt so nicht.", section=title, refs=refs,
               anchor=anchor)
        ep.add("explanation", spec["explanation"], prefix="Warum:", section=title, refs=refs, anchor=anchor)
    return ep.result()


def oral_exam(unit, anchors=None):
    tasks = [t for t in unit["assessments"] if t.get("role", "core") != "retest"]
    if not tasks:
        return None
    ep = _Episode(unit, "oral_exam", GENERATED["oral_exam"]["title"], anchors)
    ep.chapter("Einstieg")
    ep.add("narration", "Mündliche Prüfungssimulation. Nach jeder Frage haben Sie Zeit für eine gesprochene Antwort. "
                        "Danach hören Sie einen Lösungsumriss und die Punkte, an denen Sie Ihre Antwort selbst prüfen.")
    for number, task in enumerate(tasks, 1):
        section = _section_for(unit, task.get("competency_ids"))
        title = _section_title(section)
        refs = ep.refs(task, assessments=[task["id"]])
        anchor = ep.task_anchor(task)
        if section:
            anchor.update(ep.section_anchor(section))
        ep.chapter(task.get("title") or f"Prüfungsfrage {number}")
        ep.add("exam_question", task["prompt"], prefix=f"Prüfungsfrage {number}.", section=title, refs=refs,
               anchor=anchor)
        rubric = task.get("rubric") or []
        ep.add("pause", "Antworten Sie jetzt laut – wie in der Prüfung.",
               pause=_clamp(30 + 10 * len(rubric), 30, 180), refs=refs)
        outline = task.get("solution_approach") or task["solution"]
        ep.add("answer", outline, prefix="Lösungsumriss:", section=title, refs=refs, anchor=anchor)
        for row in rubric:
            points = row["points"]
            ep.add("rubric", f"{row['criterion']} ({points:g} P.)",
                   spoken=f"{row['criterion']}. {points:g} {'Punkt' if points == 1 else 'Punkte'}.",
                   prefix="Prüfen Sie:", section=title, refs=refs, anchor=anchor)
    ep.chapter("Abschluss")
    ep.add("narration", "Diese Selbstprüfung ist kein Kompetenznachweis. Den Nachweis liefert eine schriftliche "
                        "Lösung ohne Hilfe im Arbeitsbuch oder im Interaktiv, später an einem anderen Tag.")
    return ep.result()


def authored(unit, spec, anchors=None):
    """Turn one validated authored episode (unit['audio']['episodes'][i]) into the common episode JSON."""
    fmt = spec["format"]
    ep = _Episode(unit, fmt, spec["title"], anchors)
    ep.fmt = fmt
    teaching = {t["id"]: t for t in unit["teaching"]}
    speakers = {s["id"]: s["label"] for s in spec.get("speakers", [])}
    ep.chapter(spec["title"])
    for seg in spec["segments"]:
        if seg.get("chapter"):
            ep.chapter(seg["chapter"])
        refs_in = seg.get("refs", {})
        refs = ep.refs(None, **{k: refs_in.get(k, []) for k in REF_KEYS if k in refs_in})
        section = next((teaching[t] for t in refs_in.get("teaching", []) if t in teaching), None)
        if seg["kind"] == "pause":
            ep.add("pause", seg.get("prompt") or "Pause", pause=seg["seconds"], stop=seg.get("stop", True), refs=refs)
            continue
        label = speakers.get(seg.get("speaker"))
        added = ep.add(seg["kind"], seg["text"], section=_section_title(section), refs=refs,
                       anchor=ep.section_anchor(section) if section else None)
        if label:
            added["speaker"] = label
            added["display_text"] = f"{label}: {seg['text']}"
    result = ep.result({"authored_episode_id": spec["id"]})
    result["episode_id"] = unit["unit_id"] + "/" + spec["id"]
    result["slug"] = "authored-" + re.sub(r"[^a-z0-9_-]", "-", spec["id"])
    result.pop("content_hash")
    result["content_hash"] = sha256(result)
    return result


BUILDERS = {"preview": preview, "recap": recap, "misconceptions": misconceptions, "oral_exam": oral_exam}


def build_episodes(unit, formats=None, anchors=None):
    """All requested episodes in a fixed order. Returns (episodes, skipped{format: reason})."""
    from ..learning.experience import validate
    report = validate(unit)
    if not report["valid"]:
        raise AudioError("Ungültige Einheit: " + "; ".join(report["errors"][:6]))
    wanted = list(formats or [*BUILDERS, "authored"])
    unknown = [f for f in wanted if f not in BUILDERS and f != "authored"]
    if unknown:
        raise AudioError("Unbekanntes Format: " + ", ".join(unknown))
    episodes, skipped = [], {}
    for fmt in BUILDERS:
        if fmt not in wanted:
            continue
        episode = BUILDERS[fmt](unit, anchors)
        if episode is None:
            skipped[fmt] = {"preview": "keine Abschnitte", "recap": "keine Karten in der Einheit",
                            "misconceptions": "keine Fehlvorstellungen in der Einheit",
                            "oral_exam": "keine Aufgaben"}[fmt]
        else:
            episodes.append(episode)
    if "authored" in wanted:
        specs = (unit.get("audio") or {}).get("episodes", [])
        if not specs:
            skipped["authored"] = "keine verfassten Audio-Episoden (Abschnitt 'audio') in der Einheit"
        for spec in specs:
            episodes.append(authored(unit, spec, anchors))
    return episodes, skipped


def check_order(episode):
    """Invariant: every answer/explanation/rubric follows a pause that follows its question."""
    problems = []
    state = "none"
    for seg in episode["segments"]:
        kind = seg["kind"]
        if kind in ("question", "exam_question"):
            state = "asked"
        elif kind == "pause" and state == "asked":
            state = "paused"
        elif kind in ("answer", "explanation", "rubric") and state not in ("paused", "answered"):
            problems.append(f"{seg['id']}: {kind} ohne vorherige Pause nach der Frage")
        if kind == "answer" and state == "paused":
            state = "answered"
    return problems


def check_refs(episode, unit):
    known = {
        "claims": {c["id"] for c in unit.get("claims", [])},
        "competencies": {c["id"] for c in unit.get("competencies", [])},
        "cards": {c["key"] for c in unit.get("cards", [])},
        "assessments": {a["id"] for a in unit.get("assessments", [])},
        "sources": {s["id"] for s in unit.get("sources", [])},
        "teaching": {t["id"] for t in unit.get("teaching", [])},
        "misconceptions": {m["id"] for m in unit.get("misconceptions", []) or []},
    }
    return [f"{seg['id']}: {key} {ref!r} unbekannt" for seg in episode["segments"]
            for key, refs in seg["refs"].items() for ref in refs if ref not in known.get(key, ())]
