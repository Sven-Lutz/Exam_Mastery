"""Figure numbering and the bandit baseline axis (WP-UPLIFT). Public synthetic fixtures only; no model calls."""
import copy
import json
import re
from pathlib import Path

from exam_mastery import figures_svg
from exam_mastery.learning import experience_books as books

ROOT = Path(__file__).resolve().parents[1]


def unit(name):
    return json.loads((ROOT / "fixtures" / f"experience_{name}_reference.json").read_text(encoding="utf-8"))


def test_chapter_number_comes_from_the_unit_id():
    assert books.chapter_number("course/rl/05-policy-gradient") == 5
    assert books.chapter_number("course/lina1/15-lineare-abbildungen-darstellen") == 15
    assert books.chapter_number("math/binomial-geometry-reference") == 1
    u = unit("binomial")
    u["unit_id"] = "course/x/07-binomial"
    book = books.book_model(u)
    assert book["meta"]["chapter_no"] == 7
    body, _ = books._combined_workbook(book)
    assert "Abbildung 7.1" in body and "Abbildung 1.1" not in body


def test_a_figure_keeps_one_number_and_solutions_refer_back_to_it():
    # Two tasks bind the same keyframe; part II repeats both tasks as solutions.
    book = books.book_model(unit("binomial"))
    bound = [t["figure"] for s in book["stages"] for t in s["items"] if t.get("figure")]
    assert len(bound) == 2 and len(set(bound)) == 1
    body, _ = books._combined_workbook(book)
    part1, part2 = body.split('id="loesungen"', 1)
    assert re.findall(r"<b>Abbildung ([\d.]+)</b>", part1) == ["1.1", "1.1"]
    assert "<figure" not in part2
    assert part2.count("Zur Aufgabe gehört Abbildung 1.1.") == 2
    ids = re.findall(r'id="([^"]+)"', body)
    assert len(ids) == len(set(ids))


def test_distinct_figures_are_numbered_consecutively():
    book = books.book_model(unit("attention"))
    body, _ = books._combined_workbook(book)
    assert re.findall(r"<b>Abbildung ([\d.]+)</b>", body) == ["1.1"]
    assert "Zur Aufgabe gehört Abbildung 1.1." in body


def _tick_labels(svg):
    # Tick labels sit 15 px below the baseline axis at font size 10.5.
    return [(float(x), t) for x, t in re.findall(r'<text x="([\d.]+)"[^>]*font-size="10.5"[^>]*>([^<]*)</text>', svg)]


def test_bandit_axis_ticks_never_overlap_and_keep_zero():
    spec = {"type": "softmax_policy_gradient", "title": "t", "alt": "a",
            "parameters": {"theta": [0.0, 0.0, 0.0], "rewards": [2.0, 5.0, 8.0], "noise_sd": 0.0,
                           "baseline_mode": "expected", "batch": 1, "seed": 1, "step": 0.1}}
    for rewards in ([2.0, 5.0, 8.0], [0.0, 1.0, 9.0], [-3.0, 0.5, 20.0], [3.0, 1.0]):
        s = copy.deepcopy(spec)
        s["parameters"]["rewards"] = rewards
        s["parameters"]["theta"] = [0.0] * len(rewards)
        ticks = _tick_labels(figures_svg.render(s))
        assert len(ticks) >= 2, rewards
        xs = [x for x, _ in ticks]
        assert all(b - a >= 30 for a, b in zip(xs, xs[1:])), (rewards, ticks)
        assert "0" in [t for _, t in ticks], (rewards, ticks)
        assert "-0.5" not in [t for _, t in ticks]


def test_axis_ticks_helper():
    X = lambda v: 410 + 250 * (v + 0.5) / 9.0  # noqa: E731  range [-0.5, 8.5]
    ticks = figures_svg._axis_ticks(-0.5, 8.5, X)
    assert 0 in ticks and all(-0.5 <= t <= 8.5 for t in ticks)
    assert all(X(b) - X(a) >= 30 for a, b in zip(ticks, ticks[1:]))
