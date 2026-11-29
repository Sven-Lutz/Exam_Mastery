"""Which keyframe of a semantic graphic may stand inside a workbook task.

A graphic lists the tasks it supports (``assessment_ids``) and one or more
keyframes (interaction variants). A task that states its own model data
(for example ``r=(3,1)`` for the softmax bandit or a 2x2 matrix for the plane
map) may only show a keyframe that renders exactly that data; otherwise the
learner sees numbers that contradict the task. A task without own data (a
symbolic derivation, a reference to the textbook example) keeps the first
keyframe as an illustration. Mastery Motion keyframes are not checked.

Pure and deterministic: used by the workbook builder and by the quality gate
WB-FIGURE-DATA, so both read the same decision.
"""
import re

# Model parameter -> names under which a task prompt states that value.
_NAMED = {
    "softmax_policy_gradient": {"rewards": ("r",), "theta": ("theta", "θ")},
    "scaled_dot_product_attention": {"Q": ("Q",), "K": ("K",), "V": ("V",)},
    "binomial_area_partition": {"a": ("a",), "b": ("b",)},
    "finite_discounted_return": {"rewards": ("r",), "gamma": ("gamma", "γ")},
}
_NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")


def _normalise(prompt):
    text = str(prompt or "")
    for old, new in (("\\(", " "), ("\\)", " "), ("\\[", " "), ("\\]", " "), ("\\left", ""), ("\\right", ""),
                     ("{,}", "."), ("−", "-"), ("\\,", ""), ("\\!", ""), ("\\;", "")):
        text = text.replace(old, new)
    return text


def _number(token):
    token = token.strip().replace(" ", "")
    return float(token) if _NUMBER.fullmatch(token) else None


def _tuple_at(text, start):
    """Parse a (possibly nested) numeric tuple starting at text[start] == '(' or '['. Returns (value, end) or
    (None, end) if the bracket holds anything but numbers (symbols such as \\ln 3 are not compared)."""
    close = {"(": ")", "[": "]"}
    if start >= len(text) or text[start] not in close:
        return None, start
    depth, i = 0, start
    while i < len(text):
        if text[i] in "([":
            depth += 1
        elif text[i] in ")]":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth:
        return None, start
    inner, parts, level, current = text[start + 1:i], [], 0, ""
    for ch in inner:
        if ch in "([":
            level += 1
        elif ch in ")]":
            level -= 1
        if ch in ",;" and level == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    values = []
    for part in parts:
        part = part.strip()
        if part[:1] in "([":
            value, _end = _tuple_at(part, 0)
        else:
            value = _number(part)
        if value is None:
            return None, i + 1
        values.append(value)
    return values, i + 1


def _matrices(text):
    result = []
    for body in re.findall(r"\\begin\{[pbv]?matrix\}(.*?)\\end\{[pbv]?matrix\}", text, re.S):
        rows = [[_number(cell) for cell in row.split("&")] for row in body.split("\\\\") if row.strip()]
        if rows and all(None not in row for row in rows):
            result.append(rows)
    return result


def stated_values(prompt):
    """Named numeric values a prompt states: {name: number | nested list}, plus '__matrices__' and '__columns__'
    (images of e_1, e_2)."""
    text = _normalise(prompt)
    values = {}
    for match in re.finditer(r"(\\?[A-Za-zθ]+)\s*=\s*", text):
        name = match.group(1).lstrip("\\")
        if match.start() > 0 and text[match.start() - 1] in "_^":
            continue  # r_0=, b^*= : subscripted quantities are not the model parameter itself
        rest = match.end()
        if rest < len(text) and text[rest] in "([":
            value, _end = _tuple_at(text, rest)
        elif text.startswith("\\begin{", rest):
            found = _matrices(text[rest:])
            value = found[0] if found else None
        else:
            number = _NUMBER.match(text, rest)
            value = float(number.group()) if number and not re.match(r"[\w\\]", text[number.end():number.end() + 1]) \
                else None
        if value is not None:
            values.setdefault(name, value)
    values["__matrices__"] = _matrices(text)
    columns = {}
    for match in re.finditer(r"e_\{?([12])\}?\s*\\mapsto\s*", text):
        value, _end = _tuple_at(text, match.end())
        if value is not None:
            columns[int(match.group(1))] = value
    values["__columns__"] = columns
    return values


def _equal(a, b):
    if isinstance(a, list) or isinstance(b, list):
        return (isinstance(a, list) and isinstance(b, list) and len(a) == len(b)
                and all(_equal(x, y) for x, y in zip(a, b)))
    if isinstance(a, bool) or isinstance(b, bool) or not all(isinstance(v, (int, float)) for v in (a, b)):
        return False
    return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)))


def verdict(model_ref, parameters, prompt):
    """'match' (the task states this frame's data), 'mismatch' (the task states other data), 'illustration'
    (the task states no data of this model) or 'unchecked' (no rule for this model)."""
    stated = stated_values(prompt)
    if model_ref == "plane_linear_map":
        matrix = parameters.get("matrix")
        candidates = [m for m in stated["__matrices__"] if len(m) == 2 and all(len(row) == 2 for row in m)]
        columns = stated["__columns__"]
        if set(columns) == {1, 2}:
            candidates.append([[columns[1][0], columns[2][0]], [columns[1][1], columns[2][1]]]
                              if all(isinstance(c, list) and len(c) == 2 for c in columns.values()) else None)
        candidates = [c for c in candidates if c is not None]
        if not candidates:
            return "illustration"
        return "match" if any(_equal(c, matrix) for c in candidates) else "mismatch"
    rules = _NAMED.get(model_ref)
    if rules is None:
        return "unchecked"
    compared = False
    for key, names in rules.items():
        for name in names:
            if name in stated and key in parameters:
                compared = True
                if not _equal(stated[name], parameters[key]):
                    return "mismatch"
    return "match" if compared else "illustration"


def bind(graphic_frames, assessments):
    """Map task id -> figure id ('<graphic>-state-<frame>') and list the refused bindings.

    ``graphic_frames`` is experience_graphics.specifications(unit). For each task a graphic names, the first
    keyframe whose data the task states wins; without stated data the first keyframe illustrates; if the task
    states data no keyframe shows, the task gets no figure from this graphic (refusal recorded)."""
    prompts = {a["id"]: a.get("prompt", "") for a in assessments}
    task_figure, refused, by_graphic = {}, [], {}
    for graphic, frame, spec in graphic_frames:
        by_graphic.setdefault(graphic["id"], (graphic, []))[1].append((frame, spec))
    for graphic_id, (graphic, frames) in by_graphic.items():
        for task_id in graphic["assessment_ids"]:
            if task_id in task_figure:
                continue
            verdicts = [(frame, "unchecked" if isinstance(frame, str) else
                         verdict(spec["type"], spec.get("parameters") or {}, prompts.get(task_id, "")))
                        for frame, spec in frames]
            chosen = next((f for f, v in verdicts if v == "match"), None)
            if chosen is None:
                chosen = next((f for f, v in verdicts if v in ("illustration", "unchecked")), None)
            if chosen is None:
                refused.append({"task": task_id, "graphic": graphic_id, "frames": [f for f, _v in verdicts]})
                continue
            task_figure[task_id] = graphic_id + "-state-" + str(chosen)
    return task_figure, refused
