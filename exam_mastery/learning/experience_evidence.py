"""Local, evidence-honest learning-event audit for the four-product experience.

Events are generated in the existing offline interactive product, never
uploaded. They record actions, not the learner's response text. Free-text
work is always UNVERIFIED: no status here claims correctness, mastery or a
spaced-repetition schedule. Reuses semantic assessment IDs.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json

SCHEMA = "em-practice-evidence-v1"
MAX_EVENTS = 10000
MAX_RESPONSE_CHARS = 20000
TYPES = {"attempt", "hint", "solution_reveal", "tutor_brief", "guided_help"}  # a prepared tutor brief is help (CD-7);
# guided_help = a prerequisite lesson or a worked misconception example opened for this task (guided.py, R5-POL-04)
# Authored case practice (interactive_business.authored_case): a choice is practice, a justification stays UNVERIFIED.
# These events name an interaction instead of an assessment and never change an assessment's status.
CASE_TYPES = {"case_choice", "case_justification"}


def _cases(unit):
    """Authored case interactions of a unit: {interaction_id: [case parameters per variant]}."""
    return {i["id"]: [v.get("parameters") if isinstance(v, dict) else None for v in i.get("variants", [])]
            for i in unit.get("interactions", []) if isinstance(i, dict) and i.get("model_ref") == "authored_case"}


class EvidenceError(ValueError):
    """An invalid or ambiguous learner log must not produce a competence claim."""


def assessment_revision(unit):
    """Bind a local evidence log to the assessment wording and rubric version."""
    items = [{
        "id": t["id"], "prompt": t["prompt"], "solution": t["solution"],
        "rubric": t["rubric"], "hints": t.get("hints", []),
        "competency_ids": t["competency_ids"],
        "machine_check": t.get("machine_check"), "role": t.get("role", "core"),
    } for t in unit["assessments"]]
    payload = {"unit_id": unit["unit_id"],
               "assessments": sorted(items, key=lambda t: t["id"]),
               "misconceptions": sorted(unit.get("misconceptions", []),
                                        key=lambda t: t["id"])}
    cases = _cases(unit)
    if cases:   # only units with authored cases: every other revision stays byte-identical
        payload["cases"] = [{"id": k, "variants": cases[k]} for k in sorted(cases)]
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise EvidenceError("event.at must be an ISO-8601 UTC timestamp ending in Z")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceError("event.at must be valid ISO-8601 UTC") from exc
    if parsed.utcoffset().total_seconds() != 0:
        raise EvidenceError("event.at must be UTC")
    return parsed


def summarize(log, unit):
    """Strict audit and conservative per-assessment evidence summary.

    Only the *order* of events is used for assistance attribution. Timestamps
    are recorded for later analysis, but elapsed time or a delayed retest is
    not inferred from a browser clock. Real correctness needs independent
    grading and a distinct assessment protocol.
    """
    if not isinstance(log, dict) or set(log) != {"schema", "unit_id", "assessment_revision", "events"}:
        raise EvidenceError("expected exact schema, unit_id, assessment_revision, events keys")
    if log["schema"] != SCHEMA or log["unit_id"] != unit.get("unit_id"):
        raise EvidenceError("wrong event schema or learning unit")
    if log["assessment_revision"] != assessment_revision(unit):
        raise EvidenceError("assessment revision differs: never reuse progress on changed tasks")
    events = log["events"]
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise EvidenceError("events must be a bounded list")

    assessments = unit.get("assessments", [])
    tasks = {t["id"]: t for t in assessments}
    if len(tasks) != len(assessments):
        raise EvidenceError("duplicate assessment IDs make evidence attribution ambiguous")
    if not tasks:
        raise EvidenceError("learning unit has no assessments")
    evidence = {
        key: {
            "status": "NOT_ATTEMPTED", "attempts": 0, "hints": 0,
            "solutions_viewed": 0, "tutor_briefs": 0, "independent_attempts_before_help": 0,
            "assisted_attempts": 0, "ever_helped": False,
        }
        for key in tasks
    }
    cases = _cases(unit)
    case_state = {key: {"choices": 0, "paths_completed": 0, "justifications": 0, "status": "NOT_STARTED",
                        "evidence": "PRACTICE_ONLY"} for key in cases}
    position = {}
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise EvidenceError(f"events[{index}]: expected object")
        kind = event.get("type")
        if kind in CASE_TYPES:
            _case_event(index, event, cases, case_state, position)
            continue
        if kind not in TYPES:
            raise EvidenceError(f"events[{index}]: unknown event type")
        permitted = {"type", "task_id", "at"}
        if kind == "attempt":
            permitted.add("response_chars")
        if kind == "hint":
            permitted.add("hint_index")
        if kind == "guided_help":
            permitted.add("lesson_id")
        if set(event) != permitted:
            raise EvidenceError(f"events[{index}]: unknown or missing fields")
        task_id = event["task_id"]
        if not isinstance(task_id, str) or task_id not in tasks:
            raise EvidenceError(f"events[{index}]: unknown assessment ID")
        _timestamp(event["at"])
        state = evidence[task_id]
        if kind == "attempt":
            length = event["response_chars"]
            if type(length) is not int or not 1 <= length <= MAX_RESPONSE_CHARS:
                raise EvidenceError(f"events[{index}]: invalid response length")
            state["attempts"] += 1
            if state["ever_helped"]:
                state["assisted_attempts"] += 1
                state["status"] = "ASSISTED_ATTEMPT_UNVERIFIED"
            else:
                state["independent_attempts_before_help"] += 1
                state["status"] = "ATTEMPTED_UNVERIFIED"
            continue
        if state["attempts"] == 0:
            raise EvidenceError(f"events[{index}]: help or solution before an attempt")
        if kind == "hint":
            hints = tasks[task_id].get("hints") or []
            hint_index = event["hint_index"]
            if (
                type(hint_index) is not int
                or hint_index != state["hints"]
                or hint_index >= len(hints)
            ):
                raise EvidenceError(f"events[{index}]: hint index out of order")
            state["hints"] += 1
        elif kind == "tutor_brief":
            state["tutor_briefs"] += 1
        elif kind == "guided_help":
            lesson = event["lesson_id"]
            if not isinstance(lesson, str) or not 0 < len(lesson) <= 200:
                raise EvidenceError(f"events[{index}]: invalid lesson id")
            state["guided_helps"] = state.get("guided_helps", 0) + 1
        else:
            if state["solutions_viewed"]:
                raise EvidenceError(f"events[{index}]: solution already revealed")
            state["solutions_viewed"] += 1
        state["ever_helped"] = True
        state["status"] = (
            "SOLUTION_VIEWED" if kind == "solution_reveal"
            else "TUTOR_HELP_UNVERIFIED" if kind == "tutor_brief"
            else "GUIDED_HELP_USED" if kind == "guided_help"
            else "HINT_USED_UNVERIFIED"
        )

    summary = {
        "schema": "em-practice-summary-v1",
        "unit_id": unit["unit_id"],
        "events_checked": len(events),
        "assessments": evidence,
        "correctness": "NOT_EVALUATED",
        "mastery": "NOT_EVALUATED",
        "interpretation": (
            "Attempts and assistance are observations, not proof of "
            "correctness, transfer, retention or mastery."
        ),
        "review_scheduler": "ANKI_ONLY",
    }
    if cases:
        summary["cases"] = case_state
    return summary


def _case_event(index, event, cases, case_state, position):
    """Check one authored-case event: known case, option on the current path, justification only after a full path."""
    kind = event["type"]
    permitted = ({"type", "interaction_id", "variant", "node_id", "option_id", "at"} if kind == "case_choice"
                 else {"type", "interaction_id", "variant", "response_chars", "at"})
    if set(event) != permitted:
        raise EvidenceError(f"events[{index}]: unknown or missing fields")
    key, variant = event["interaction_id"], event["variant"]
    if not isinstance(key, str) or key not in cases:
        raise EvidenceError(f"events[{index}]: unknown authored case")
    if type(variant) is not int or not 0 <= variant < len(cases[key]) or not isinstance(cases[key][variant], dict):
        raise EvidenceError(f"events[{index}]: unknown case variant")
    _timestamp(event["at"])
    case = cases[key][variant]
    state, here = case_state[key], (key, variant)
    if kind == "case_choice":
        nodes = {n.get("id"): n for n in case.get("nodes", []) if isinstance(n, dict)}
        node = nodes.get(event["node_id"])
        option = next((o for o in (node or {}).get("options", [])
                       if isinstance(o, dict) and o.get("id") == event["option_id"]), None)
        if option is None:
            raise EvidenceError(f"events[{index}]: unknown case node or option")
        if event["node_id"] != case.get("start") and event["node_id"] != position.get(here):
            raise EvidenceError(f"events[{index}]: choice is not on the current case path")
        position[here] = option.get("next")
        state["choices"] += 1
        if option.get("next") is None:
            state["paths_completed"] += 1
        if state["status"] == "NOT_STARTED":
            state["status"] = "PRACTICE_ONLY"
        return
    length = event["response_chars"]
    if type(length) is not int or not 1 <= length <= MAX_RESPONSE_CHARS:
        raise EvidenceError(f"events[{index}]: invalid response length")
    if here not in position or position[here] is not None:
        raise EvidenceError(f"events[{index}]: justification before the case path is complete")
    state["justifications"] += 1
    state["status"] = "JUSTIFICATION_UNVERIFIED"
