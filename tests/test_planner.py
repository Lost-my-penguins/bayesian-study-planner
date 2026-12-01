import unittest

from planner import BayesianStudyPlanner, Scenario, ACTIONS


class TestBayesianStudyPlanner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planner = BayesianStudyPlanner()

    def test_model_has_ten_variables_and_valid_cpds(self):
        self.assertEqual(len(self.planner.model.nodes()), 10)
        self.assertTrue(self.planner.model.check_model())

    def test_all_actions_return_valid_probabilities(self):
        scenario = Scenario(
            "test", ["medium", "hard", "easy"], 3, "medium"
        )
        for action in ACTIONS:
            result = self.planner.evaluate_action(scenario, action)
            self.assertGreaterEqual(result.expected_success_percent, 0)
            self.assertLessEqual(result.expected_success_percent, 100)
            self.assertGreaterEqual(result.probability_high_stress, 0)
            self.assertLessEqual(result.probability_high_stress, 1)
            self.assertTrue(result.expected_utility == result.expected_utility)

    def test_recommendation_is_one_of_defined_actions(self):
        scenario = Scenario(
            "test", ["hard", "hard", "hard"], 1, "high"
        )
        best, results = self.planner.recommend(scenario)
        self.assertIn(best.action, ACTIONS)
        self.assertEqual(len(results), 3)
        self.assertEqual(best.expected_utility, max(r.expected_utility for r in results))

    def test_invalid_scenario_is_rejected(self):
        scenario = Scenario("bad", ["easy"], 1, "low")
        with self.assertRaises(ValueError):
            self.planner.recommend(scenario)

    def test_different_scenarios_are_evaluated(self):
        struggling = Scenario("struggling", ["hard"] * 3, 1, "high")
        advanced = Scenario("advanced", ["easy", "easy", "medium"], 14, "low")
        _, struggling_results = self.planner.recommend(struggling)
        _, advanced_results = self.planner.recommend(advanced)
        struggling_scores = [r.expected_utility for r in struggling_results]
        advanced_scores = [r.expected_utility for r in advanced_results]
        self.assertNotEqual(struggling_scores, advanced_scores)


if __name__ == "__main__":
    unittest.main()
