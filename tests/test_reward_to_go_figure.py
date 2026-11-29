"""Reward-to-go figure: a book/card figure for the trusted finite_discounted_return model (policy-gradient causality)."""
import re
import unittest

from exam_mastery import figures_svg
from exam_mastery.learning import experience_graphics, figure_binding
from exam_mastery.learning.interactive_reference import InteractionError


def _render(rewards, gamma):
    return figures_svg.render({'type': 'finite_discounted_return', 'parameters': {'rewards': rewards, 'gamma': gamma},
                               'title': 'Reward-to-go', 'alt': 'Kausalität'})


def _texts(svg):
    return re.findall(r'<text[^>]*>([^<]*)</text>', svg)


def _unit(model_ref='finite_discounted_return'):
    return {
        'interactions': [{'id': 'interaction/rtg', 'model_ref': 'finite_discounted_return',
                          'variants': [{'label': 'T = 2', 'parameters': {'rewards': [1, 0, 2], 'gamma': 0.9}}]}],
        'teaching': [{'id': 'teach/causality'}], 'assessments': [{'id': 'task/rtg'}],
        'claims': [{'id': 'claim/rtg'}], 'competencies': [{'id': 'pg/causality'}],
        'graphics': [{'id': 'graphic/rtg', 'model_ref': model_ref, 'interaction_id': 'interaction/rtg',
                      'teaching_id': 'teach/causality', 'assessment_ids': ['task/rtg'], 'claim_ids': ['claim/rtg'],
                      'competency_ids': ['pg/causality'], 'objects': {'grid': 'Score bei t mal Belohnung bei k'},
                      'keyframes': [0], 'alt': 'Oberes Dreieck bleibt', 'caption': 'Reward-to-go'}],
    }


class RewardToGoFigure(unittest.TestCase):
    def test_row_sums_are_the_reward_to_go(self):
        texts = _texts(_render([1, 0, 2], 0.9))
        for value in ('2.62', '1.8', '2', '1.62'):
            self.assertIn(value, texts)
        # T = 2: exactly the three products below the diagonal are dropped.
        self.assertEqual(texts.count('E = 0'), 3)

    def test_kept_cells_name_their_discount_weight(self):
        texts = _texts(_render([3, -1, 4, 1], 0.5))
        self.assertEqual(texts.count('E = 0'), 6)
        self.assertIn('γ³·r₃', texts)      # t = 0, k = 3
        self.assertIn('0.125', texts)      # 0.5^3 * 1
        q1 = -1 + 0.5 * 4 + 0.25 * 1
        self.assertIn(figures_svg._num(round(q1, 6)), texts)

    def test_bounds_come_from_the_trusted_model(self):
        with self.assertRaises(ValueError):
            _render([1, 2, 3, 4, 5, 6, 7], 0.9)   # more than six time steps do not fit the print measure
        with self.assertRaises(InteractionError):
            _render([1, 2], 1.0)                  # the trusted model requires 0 <= gamma < 1
        with self.assertRaises(InteractionError):
            _render([], 0.5)

    def test_semantic_graphic_accepts_the_model(self):
        frames = experience_graphics.specifications(_unit())
        self.assertEqual(len(frames), 1)
        self.assertIn('finite_discounted_return', experience_graphics.FIGURE_MODELS)
        with self.assertRaises(ValueError):
            experience_graphics.specifications(_unit(model_ref='softmax_policy_gradient'))

    def test_task_binding_compares_rewards_and_gamma(self):
        prm = {'rewards': [1, 0, 2], 'gamma': 0.9}
        self.assertEqual(figure_binding.verdict('finite_discounted_return', prm,
                                                r'Gegeben \(r=(1,0,2)\) und \(\gamma=0{,}9\).'), 'match')
        self.assertEqual(figure_binding.verdict('finite_discounted_return', prm,
                                                r'Gegeben \(r=(1,1,1)\) und \(\gamma=0{,}9\).'), 'mismatch')
        self.assertEqual(figure_binding.verdict('finite_discounted_return', prm,
                                                'Warum fallen frühere Belohnungen weg?'), 'illustration')


if __name__ == '__main__':
    unittest.main()
