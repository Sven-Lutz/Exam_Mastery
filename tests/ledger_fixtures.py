"""Synthetic learner stores and a catalog for the Mastery evidence ledger tests (no private data, no real Anki)."""
import copy
import json
from pathlib import Path

from exam_mastery.learning import diagnose as D, tracks as TR
from exam_mastery.learning.experience_adaptation import track_for_unit
from exam_mastery.learning.experience_evidence import assessment_revision

REPO = Path(__file__).resolve().parents[1]
UNIT = json.loads((REPO / "fixtures" / "experience_attention_reference.json").read_text(encoding="utf-8"))
ML = next(t for t in TR.all_tracks() if t["id"] == "ml/backprop-track")
NOW = "2026-11-28T12:00:00.000Z"
KEY = "mastery|ml/backprop-track"


def _unit_entry(unit, slug, course=None, chapter=None):
    entry = {"slug": slug, "title": unit["title"], "unit_id": unit["unit_id"],
             "practice_store": {"key": "em-practice-v1", "unit_id": unit["unit_id"],
                                "assessment_revision": assessment_revision(unit)},
             "competencies": [{"id": c["id"], "label": c.get("description", c["id"])} for c in unit["competencies"]],
             "assessments": [{"id": a["id"], "role": a.get("role", "core"), "competency_ids": a["competency_ids"],
                              "anchor": "exercise-x", "title": a["id"]} for a in unit["assessments"]],
             "adaptive_track": track_for_unit(unit), "tracks": []}
    if course:
        entry["course"], entry["chapter"] = course, chapter
    return entry


def catalog():
    attention = _unit_entry(UNIT, "attention")
    attention["tracks"] = [{"id": ML["id"], "title": ML["title"], "label": "Backpropagation", "relation": "prerequisite",
                            "href": "units/attention/tracks/x.html", "json": "units/attention/tracks/x.json",
                            "store_key": KEY, "data": ML}]
    chapter_unit = copy.deepcopy(UNIT)
    chapter_unit["unit_id"] = "course/la/ch1"
    chapter = _unit_entry(chapter_unit, "la-ch1", course={"slug": "la", "title": "Lineare Algebra"},
                          chapter={"id": "ch1", "order": 1, "title": "Lineare Abbildungen"})
    return {"schema": "mastery-library-v1", "units": [attention, chapter],
            "motion_demos": [{"id": "plane-map", "title": "Ebene", "claim": "x", "href": "motion/plane-map.html"}]}


def _task(tid):
    return next(t for t in ML["tasks"] if t["id"] == tid)


def _att(tid, answer, t):
    return {"type": "attempt", "task": tid, "diagnosis": D.diagnose(_task(tid), answer), "t": t}


def backprop_history():
    """Day 1: prerequisite wrong then right, core with a hint (assisted), similar right; day 2 (> 20 h): transfer-like
    retest right without help. Engine decisions and an unknown event type are interleaved."""
    pre, core = _task("ml-pre"), _task("ml-core")
    ev = [
        _att("ml-pre", "0,5", "2026-11-26T09:00:00.000Z"),
        {"type": "decision", "task": "ml-pre", "decision": {"rule": "RB"}, "t": "2026-11-26T09:00:01.000Z"},
        _att("ml-pre", str(TR._answer_for(pre)).replace(".", ","), "2026-11-26T09:02:00.000Z"),
        {"type": "hint", "task": "ml-core", "level": 1, "assist_level": "hint_1", "source": "deterministic", "t": "2026-11-26T09:05:00.000Z"},
        _att("ml-core", TR._answer_for(core), "2026-11-26T09:06:00.000Z"),
        {"type": "tutor", "task": "ml-core", "assist_level": "tutor", "source": "agent_judgement", "channel": "copy", "t": "2026-11-26T09:07:00.000Z"},
        {"type": "legacy_note", "t": "2026-11-26T09:08:00.000Z"},
        _att("ml-core", TR._answer_for(core), "2026-11-26T09:09:00.000Z"),
    ]
    for task in ML["tasks"]:
        if task["role"] in ("similar", "retest") and task["kc_id"] == pre["kc_id"]:
            ev.append(_att(task["id"], TR._answer_for(task), "2026-11-27T10:00:00.000Z"))
    pre2 = next((t for t in ML["tasks"] if t["kc_id"] == pre["kc_id"] and t["id"] != "ml-pre"), None)
    if pre2:
        ev.append(_att(pre2["id"], TR._answer_for(pre2), "2026-11-27T10:30:00.000Z"))
    ev.append(_att("ml-pre", "1", "2099-01-01T00:00:00.000Z"))               # future clock: never evidence
    ev.append({"type": "hint", "task": "ml-core", "t": "gestern"})            # unreadable time: timeline only
    return ev


def _sub(sid, unit_slug, task_id, started, submitted=None, **layers):
    """One em-submission-v1 record as the local server stores it (submissions.py); files are metadata only."""
    task = next(a for a in UNIT["assessments"] if a["id"] == task_id)
    rev = assessment_revision(UNIT) if unit_slug == "attention" else catalog()["units"][1]["practice_store"]["assessment_revision"]
    base = {"transcription": {"source": "none", "final_result": None, "steps": [], "uncertainty": "not_transcribed"},
            "math_check": {"source": "deterministic", "status": "NOT_TESTED", "final_result": None, "steps": []},
            "self_assessment": None, "model_review": None, "human_review": None}
    base.update(layers)
    return {"schema": "em-submission-v1", "id": sid, "unit": unit_slug, "task": task_id, "task_role": task.get("role", "core"),
            "competency_ids": task["competency_ids"], "assessment_revision": rev,
            "status": "submitted" if submitted else "started", "started_at": started, "submitted_at": submitted,
            "revealed_at": submitted, "files": [{"sha256": "0" * 64, "ext": "pdf", "mime": "application/pdf", "bytes": 10,
                                                 "pages": 2, "name": "loesung.pdf"}], "layers": base}


def submissions():
    """Written submissions: an unassisted first submission with all layers, a resubmission after its revealed model
    solution (assisted), a submission after an explorable hint on the same task (assisted), an open attempt and a
    malformed record."""
    fail = {"source": "deterministic", "status": "FAIL", "steps": [],
            "final_result": {"verdict": "FAIL", "observed": "0,280058", "result": "incorrect",
                             "error_category": "attention/softmax-normaliser-ignored", "detail": ""}}
    sa = {"source": "self_report", "at": "2026-11-27T08:50:00Z", "confidence": "medium",
          "criteria": [{"index": 0, "criterion": "a", "rating": "met"}, {"index": 1, "criterion": "b", "rating": "not_met"},
                       {"index": 2, "criterion": "c", "rating": "partial"}]}
    return {"schema": 1, "submissions": {
        "s20261127t080000-aaaaaaaa": _sub("s20261127t080000-aaaaaaaa", "attention", "task/backprop-numeric", "2026-11-27T08:00:00Z",
                                          "2026-11-27T08:40:00Z", math_check=fail, self_assessment=sa,
                                          model_review={"source": "agent_judgement", "label": "FEEDBACK_UNVERIFIED",
                                                        "at": "2026-11-27T09:00:00Z", "text": "private reply"},
                                          human_review={"at": "2026-11-27T10:00:00Z", "reviewer": "Tutorin", "result": "partial"}),
        "s20261127t090000-bbbbbbbb": _sub("s20261127t090000-bbbbbbbb", "attention", "task/backprop-numeric", "2026-11-27T09:10:00Z",
                                          "2026-11-27T09:30:00Z"),
        "s20261127t113000-cccccccc": _sub("s20261127t113000-cccccccc", "la-ch1", "task/dimensions", "2026-11-27T11:30:00Z",
                                          "2026-11-27T11:45:00Z"),
        "s20261128t090000-dddddddd": _sub("s20261128t090000-dddddddd", "attention", "task/variance", "2026-11-28T09:00:00Z"),
        "broken": 5}}


def storage():
    rev = assessment_revision(UNIT)
    rev_ch1 = catalog()["units"][1]["practice_store"]["assessment_revision"]
    return {
        "em-tutor-v1": {"schema": 1, "tracks": {KEY: {"events": backprop_history()},
                                                "standalone|other-track": {"events": [{"type": "hint", "task": "x", "t": "2026-11-20T08:00:00Z"}]}}},
        "em-practice-v1": {"schema": 1, "units": {
            UNIT["unit_id"]: {"assessment_revision": rev, "events": [], "policy": []},   # owner case: explorable empty
            "course/la/ch1": {"assessment_revision": rev_ch1, "events": [
                {"type": "attempt", "task_id": "task/dimensions", "response_chars": 20, "at": "2026-11-27T11:00:00.100Z"},
                {"type": "hint", "task_id": "task/dimensions", "hint_index": 0, "at": "2026-11-27T11:01:00.000Z"},
                {"type": "solution_reveal", "task_id": "task/dimensions", "at": "2026-11-20T11:01:00.000Z"}],
                "policy": [
                {"type": "attempt", "task": "task/dimensions", "t": "2026-11-27T11:00:00.300Z",
                 "diagnosis": {"task_id": "task/dimensions", "result": "unverified", "error_category": None, "method": "open", "evidence": "UNVERIFIED"},
                 "observed": "private text"},
                {"type": "hint", "task": "task/dimensions", "t": "2026-11-27T11:01:00.200Z"}]}},
            "archived": {UNIT["unit_id"] + "@old-revision": {"assessment_revision": "old-revision", "events": [],
                                                              "policy": [{"type": "hint", "task": "task/dimensions", "t": "2026-11-01T10:00:00Z"}]}}},
        "em-motion-v1": {"schema": 1, "scenes": {"plane-map": {"revision": "r1", "events": [
            {"type": "predict", "step": "s1", "question": "q1", "answer": "a", "correct": True, "t": "2026-11-27T12:00:00.000Z"},
            {"type": "predict", "step": "s2", "question": "q2", "answer": "b", "correct": False, "t": "2026-11-27T12:01:00.000Z"},
            {"type": "reveal", "step": "s2", "t": "2026-11-27T12:01:05.000Z"},
            {"type": "task_attempt", "mission": "m1", "met": True, "t": "2026-11-27T12:05:00.000Z"}]}}},
        "em-learn-v2": {"schema": 2, "created": "2026-11-01T00:00:00Z", "prefs": {}, "events": [
            {"t": "2026-11-25T08:00:00.000Z", "chapter": "c1", "type": "section_open", "section": "s1", "kc_ids": ["k"]},
            {"t": "2026-11-25T08:01:00.000Z", "chapter": "c1", "type": "hint", "item": "i1", "n": 1},
            {"t": "2026-11-25T08:02:00.000Z", "chapter": "c1", "type": "attempt", "item": "i1", "result": "correct", "mode": "number"},
            {"t": "2026-11-25T08:03:00.000Z", "chapter": "c1", "type": "attempt", "item": "i2", "result": "partial", "mode": "self"},
            {"t": "2026-11-25T08:04:00.000Z", "chapter": "c1", "type": "card", "card": "k1", "rating": "ja"},
            {"t": "2026-11-25T08:05:00.000Z", "chapter": "c1", "type": "mystery"}]},
        "em-submission-v1": submissions(),
    }
