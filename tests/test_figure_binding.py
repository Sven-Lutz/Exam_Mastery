"""Workbook figure binding (WB-FIGURE-DATA): a task that states its own model data shows only a keyframe with exactly
that data; symbolic tasks keep an illustrating keyframe. Synthetic, public-safe data only; no model calls."""
import copy
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from exam_mastery.learning import figure_binding as B  # noqa: E402

BANDIT = {"theta": [0, 0, 0], "rewards": [2, 5, 8]}
SWAP = {"matrix": [[0, 1], [1, 0]], "vector": [1, 2], "t": 1}


def frames(model, *variants, graphic="graphic/g", tasks=("task/a",)):
    item = {"id": graphic, "assessment_ids": list(tasks)}
    return [(item, i, {"type": model, "parameters": p}) for i, p in enumerate(variants)]


class Verdict(unittest.TestCase):
    def test_bandit_rewards_must_match(self):
        self.assertEqual(B.verdict("softmax_policy_gradient", BANDIT,
                                   r"Drei Arme, \(\theta=(0,0,0)\), \(r=(2,5,8)\) ohne Rauschen."), "match")
        self.assertEqual(B.verdict("softmax_policy_gradient", BANDIT,
                                   r"Zwei Arme mit \(\theta=(0,0)\), Belohnungen \(r=(3,1)\)."), "mismatch")

    def test_theta_counts_when_numeric_and_symbols_are_not_compared(self):
        two = {"theta": [1.0986122886681098, 0], "rewards": [1, -1]}
        self.assertEqual(B.verdict("softmax_policy_gradient", two, r"für \(\theta=(1,0)\), \(r=(1,-1)\)"), "mismatch")
        self.assertEqual(B.verdict("softmax_policy_gradient", two, r"für \(\theta=(\ln 3,0)\), \(r=(1,-1)\)"), "match")

    def test_symbolic_task_is_an_illustration(self):
        self.assertEqual(B.verdict("softmax_policy_gradient", BANDIT,
                                   r"Leiten Sie \(b^*=\sum_a\pi_aw_ar_a\) mit \(w_a=\lVert e_a-\pi\rVert^2\) her."),
                         "illustration")
        self.assertEqual(B.verdict("binomial_area_partition", {"a": 2, "b": 3},
                                   "Leite (a+b)²=a²+2ab+b² für a,b>0 her."), "illustration")

    def test_decimal_comma_and_scalars(self):
        self.assertEqual(B.verdict("binomial_area_partition", {"a": 0.5, "b": 3}, r"mit \(a=0{,}5\) und \(b=3\)"),
                         "match")
        self.assertEqual(B.verdict("binomial_area_partition", {"a": 2, "b": 3}, r"mit \(a=2\) und \(b=4\)"),
                         "mismatch")

    def test_plane_matrix_by_pmatrix_or_columns(self):
        self.assertEqual(B.verdict("plane_linear_map", SWAP,
                                   r"Für \(S=\begin{pmatrix}-1&0\\0&1\end{pmatrix}\) sei \(M(t)=(1-t)I+tS\)."),
                         "mismatch")
        self.assertEqual(B.verdict("plane_linear_map", SWAP, r"\(A=\begin{pmatrix}0&1\\1&0\end{pmatrix}\)"), "match")
        shear = {"matrix": [[2, -1], [1, 1]]}
        self.assertEqual(B.verdict("plane_linear_map", shear, r"schickt \(e_1\mapsto(2,1)\) und \(e_2\mapsto(-1,1)\)."),
                         "match")
        self.assertEqual(B.verdict("plane_linear_map", shear, r"Konstruieren Sie eine Abbildung mit Kern span(1,1,1)."),
                         "illustration")

    def test_attention_matrices(self):
        p = {"Q": [[1, 0], [0, 1]], "K": [[1, 0], [0, 1], [-1, 0]], "V": [[2, 0], [0, 2], [2, 2]]}
        self.assertEqual(B.verdict("scaled_dot_product_attention", p, "Q=((0,0)), K=((1,2),(-3,4),(5,-6))."),
                         "mismatch")
        self.assertEqual(B.verdict("scaled_dot_product_attention", p, "K=((1,0),(0,1),(-1,0)), V=((2,0),(0,2),(2,2))"),
                         "match")

    def test_unknown_model_is_unchecked(self):
        self.assertEqual(B.verdict("some_future_model", {"x": 1}, "x=2"), "unchecked")


class Bind(unittest.TestCase):
    def test_matching_frame_wins_over_first_frame(self):
        fr = frames("softmax_policy_gradient", BANDIT, {"theta": [0, 0], "rewards": [3, 1]})
        bound, refused = B.bind(fr, [{"id": "task/a", "prompt": r"\(r=(3,1)\)"}])
        self.assertEqual(bound, {"task/a": "graphic/g-state-1"})
        self.assertEqual(refused, [])

    def test_contradicting_task_gets_no_figure(self):
        fr = frames("softmax_policy_gradient", BANDIT)
        bound, refused = B.bind(fr, [{"id": "task/a", "prompt": r"\(r=(3,1)\)"}])
        self.assertEqual(bound, {})
        self.assertEqual(refused, [{"task": "task/a", "graphic": "graphic/g", "frames": [0]}])

    def test_symbolic_task_keeps_first_frame(self):
        fr = frames("softmax_policy_gradient", BANDIT, {"theta": [0, 0], "rewards": [3, 1]})
        bound, _ = B.bind(fr, [{"id": "task/a", "prompt": "Leiten Sie den Gradienten her."}])
        self.assertEqual(bound, {"task/a": "graphic/g-state-0"})

    def test_motion_keyframe_is_not_checked(self):
        item = {"id": "graphic/m", "assessment_ids": ["task/a"]}
        bound, refused = B.bind([(item, "step-1", {"type": "mastery_motion"})],
                                [{"id": "task/a", "prompt": r"\(r=(3,1)\)"}])
        self.assertEqual(bound, {"task/a": "graphic/m-state-step-1"})
        self.assertEqual(refused, [])


class Fixtures(unittest.TestCase):
    def test_reference_fixtures_bind_without_refusal(self):
        from exam_mastery.learning.experience_graphics import specifications
        for name in ("experience_attention_reference.json", "experience_binomial_reference.json"):
            unit = json.loads((REPO / "fixtures" / name).read_text(encoding="utf-8"))
            bound, refused = B.bind(specifications(unit), unit["assessments"])
            self.assertEqual(refused, [], name)
            self.assertTrue(bound, name)

    def test_quality_gate_reports_refusal(self):
        from exam_mastery.mastery import quality as Q
        unit = json.loads((REPO / "fixtures" / "experience_binomial_reference.json").read_text(encoding="utf-8"))
        self.assertFalse([f for f in Q.check(unit)["findings"] if f["gate"] == "WB-FIGURE-DATA"])
        bad = copy.deepcopy(unit)
        task_id = bad["graphics"][0]["assessment_ids"][0]
        task = next(a for a in bad["assessments"] if a["id"] == task_id)
        task["prompt"] = r"Berechnen Sie die Teilflächen für \(a=7\) und \(b=1\)."
        found = [f for f in Q.check(bad)["findings"] if f["gate"] == "WB-FIGURE-DATA"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["severity"], "major")
        self.assertIn(task_id, found[0]["location"])


if __name__ == "__main__":
    unittest.main()
