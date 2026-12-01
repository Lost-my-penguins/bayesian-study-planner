
"""
Bayesian study decision model.

Network (10 variables):
  Difficulty_1, Difficulty_2, Difficulty_3, DaysRemaining, CurrentStress,
  Action, ConceptSuccess_1, ConceptSuccess_2, ConceptSuccess_3, StressAfter

The three ConceptSuccess variables and StressAfter are queried with
VariableElimination. Evidence is the student's observed concept difficulties,
days remaining, current stress, and a candidate action.

CPT parameters are handcrafted assumptions for a demonstrative decision
model, not empirical claims about real students.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Dict, List

import numpy as np
from pgmpy.models import DiscreteBayesianNetwork
from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination


DIFFICULTIES = ["easy", "medium", "hard"]
DAY_STATES = ["urgent", "soon", "plenty"]
STRESS_STATES = ["low", "medium", "high"]
ACTIONS = ["intense", "review", "rest"]
OUTCOME_STATES = ["low", "high"]

DIFFICULTY_VARS = [f"Difficulty_{i}" for i in range(1, 4)]
SUCCESS_VARS = [f"ConceptSuccess_{i}" for i in range(1, 4)]
DAYS_VAR = "DaysRemaining"
CURRENT_STRESS_VAR = "CurrentStress"
ACTION_VAR = "Action"
STRESS_AFTER_VAR = "StressAfter"


@dataclass
class Scenario:
    name: str
    concept_difficulties: List[str]
    days_until_exam: int
    current_stress: str
    description: str = ""

    def validate(self) -> None:
        if len(self.concept_difficulties) != 3:
            raise ValueError(
                "Exactly three concept difficulty values are required."
            )

        for difficulty in self.concept_difficulties:
            if difficulty not in DIFFICULTIES:
                raise ValueError(f"Invalid difficulty: {difficulty}")

        if self.days_until_exam < 0:
            raise ValueError("days_until_exam cannot be negative.")

        if self.current_stress not in STRESS_STATES:
            raise ValueError(f"Invalid stress level: {self.current_stress}")

    @property
    def days_state(self) -> str:
        if self.days_until_exam <= 2:
            return "urgent"
        if self.days_until_exam <= 7:
            return "soon"
        return "plenty"


@dataclass
class ActionResult:
    action: str
    expected_success_percent: float
    probability_high_stress: float
    expected_utility: float


class BayesianStudyPlanner:
    """
    Utility = 100 * expected fraction of concepts mastered
              - 60 * P(high stress after action)
              - action burden penalty

    Action burden penalty reflects the time cost / disruption of the action:
      intense = 8, review = 2, rest = 0 utility points.

    These are explicit design parameters and can be tuned.
    """

    STRESS_WEIGHT = 60.0
    ACTION_BURDEN = {
        "intense": 8.0,
        "review": 2.0,
        "rest": 0.0
    }

    def __init__(self) -> None:
        self.model = self._build_model()
        self.inference = VariableElimination(self.model)

    @staticmethod
    def _build_model() -> DiscreteBayesianNetwork:
        edges = []

        for i in range(1, 4):
            edges.append((f"Difficulty_{i}", f"ConceptSuccess_{i}"))
            edges.append((DAYS_VAR, f"ConceptSuccess_{i}"))
            edges.append((ACTION_VAR, f"ConceptSuccess_{i}"))

        edges.extend([
            (CURRENT_STRESS_VAR, STRESS_AFTER_VAR),
            (DAYS_VAR, STRESS_AFTER_VAR),
            (ACTION_VAR, STRESS_AFTER_VAR),
        ])

        model = DiscreteBayesianNetwork(edges)

        state_names = {}
        cpds = []

        # Difficulty priors: a generic starting distribution.
        for i in range(1, 4):
            var = f"Difficulty_{i}"
            state_names[var] = DIFFICULTIES

            cpds.append(TabularCPD(
                variable=var,
                variable_card=3,
                values=[[0.30], [0.45], [0.25]],
                state_names={var: DIFFICULTIES}
            ))

        # Days remaining prior.
        state_names[DAYS_VAR] = DAY_STATES

        cpds.append(TabularCPD(
            variable=DAYS_VAR,
            variable_card=3,
            values=[[0.25], [0.35], [0.40]],
            state_names={DAYS_VAR: DAY_STATES}
        ))

        # Current stress prior.
        state_names[CURRENT_STRESS_VAR] = STRESS_STATES

        cpds.append(TabularCPD(
            variable=CURRENT_STRESS_VAR,
            variable_card=3,
            values=[[0.30], [0.45], [0.25]],
            state_names={CURRENT_STRESS_VAR: STRESS_STATES}
        ))

        # Action prior.
        state_names[ACTION_VAR] = ACTIONS

        cpds.append(TabularCPD(
            variable=ACTION_VAR,
            variable_card=3,
            values=[[1 / 3], [1 / 3], [1 / 3]],
            state_names={ACTION_VAR: ACTIONS}
        ))

        # Handcrafted P(High concept success | difficulty, days, action).
        # Column order follows product(DIFFICULTIES, DAY_STATES, ACTIONS).

        base_by_difficulty = {
            "easy": 0.86,
            "medium": 0.66,
            "hard": 0.40
        }

        # Study actions have different effects depending on difficulty.
        action_effect = {
            "intense": {
                "easy": 0.05,
                "medium": 0.15,
                "hard": 0.25
            },
            "review": {
                "easy": 0.03,
                "medium": 0.10,
                "hard": 0.15
            },
            "rest": {
                "easy": 0.00,
                "medium": -0.05,
                "hard": -0.10
            }
        }

        # Time remaining affects the usefulness of each action.
        time_effect = {
            "urgent": {
                "intense": 0.06,
                "review": 0.02,
                "rest": -0.06
            },
            "soon": {
                "intense": 0.03,
                "review": 0.03,
                "rest": -0.02
            },
            "plenty": {
                "intense": 0.00,
                "review": 0.02,
                "rest": 0.02
            }
        }

        for i in range(1, 4):
            difficulty_var = f"Difficulty_{i}"
            success_var = f"ConceptSuccess_{i}"

            state_names[success_var] = OUTCOME_STATES
            p_high_values = []

            for difficulty, days, action in product(
                DIFFICULTIES, DAY_STATES, ACTIONS
            ):
                p = (
                    base_by_difficulty[difficulty]
                    + action_effect[action][difficulty]
                    + time_effect[days][action]
                )

                p_high_values.append(
                    float(np.clip(p, 0.05, 0.97))
                )

            cpds.append(TabularCPD(
                variable=success_var,
                variable_card=2,
                values=[
                    [1.0 - p for p in p_high_values],
                    p_high_values
                ],
                evidence=[difficulty_var, DAYS_VAR, ACTION_VAR],
                evidence_card=[3, 3, 3],
                state_names={
                    success_var: OUTCOME_STATES,
                    difficulty_var: DIFFICULTIES,
                    DAYS_VAR: DAY_STATES,
                    ACTION_VAR: ACTIONS,
                }
            ))

        # Handcrafted probability of high stress after the action.
        stress_base = {
            "low": 0.12,
            "medium": 0.42,
            "high": 0.72
        }

        action_stress = {
            "intense": 0.20,
            "review": 0.04,
            "rest": -0.27
        }

        urgent_stress = {
            "urgent": 0.12,
            "soon": 0.05,
            "plenty": 0.00
        }

        state_names[STRESS_AFTER_VAR] = OUTCOME_STATES
        p_high_stress_values = []

        for current_stress, days, action in product(
            STRESS_STATES, DAY_STATES, ACTIONS
        ):
            p = (
                stress_base[current_stress]
                + action_stress[action]
                + urgent_stress[days]
            )

            p_high_stress_values.append(
                float(np.clip(p, 0.03, 0.95))
            )

        cpds.append(TabularCPD(
            variable=STRESS_AFTER_VAR,
            variable_card=2,
            values=[
                [1.0 - p for p in p_high_stress_values],
                p_high_stress_values
            ],
            evidence=[
                CURRENT_STRESS_VAR,
                DAYS_VAR,
                ACTION_VAR
            ],
            evidence_card=[3, 3, 3],
            state_names={
                STRESS_AFTER_VAR: OUTCOME_STATES,
                CURRENT_STRESS_VAR: STRESS_STATES,
                DAYS_VAR: DAY_STATES,
                ACTION_VAR: ACTIONS,
            }
        ))

        model.add_cpds(*cpds)

        if not model.check_model():
            raise ValueError("Bayesian network failed validation.")

        return model

    def _evidence(
        self,
        scenario: Scenario,
        action: str
    ) -> Dict[str, str]:
        scenario.validate()

        if action not in ACTIONS:
            raise ValueError(f"Unknown action: {action}")

        evidence = {
            DAYS_VAR: scenario.days_state,
            CURRENT_STRESS_VAR: scenario.current_stress,
            ACTION_VAR: action,
        }

        for var, difficulty in zip(
            DIFFICULTY_VARS, scenario.concept_difficulties
        ):
            evidence[var] = difficulty

        return evidence

    def evaluate_action(
        self,
        scenario: Scenario,
        action: str
    ) -> ActionResult:
        evidence = self._evidence(scenario, action)

        # Built-in exact inference: query each concept success and stress.
        high_success_probabilities = []

        for variable in SUCCESS_VARS:
            factor = self.inference.query(
                variables=[variable],
                evidence=evidence,
                show_progress=False
            )

            p_high = float(
                factor.get_value(**{variable: "high"})
            )

            high_success_probabilities.append(p_high)

        stress_factor = self.inference.query(
            variables=[STRESS_AFTER_VAR],
            evidence=evidence,
            show_progress=False
        )

        p_high_stress = float(
            stress_factor.get_value(
                **{STRESS_AFTER_VAR: "high"}
            )
        )

        expected_success = (
            100.0 * sum(high_success_probabilities) / 3.0
        )

        utility = (
            expected_success
            - self.STRESS_WEIGHT * p_high_stress
            - self.ACTION_BURDEN[action]
        )

        return ActionResult(
            action=action,
            expected_success_percent=expected_success,
            probability_high_stress=p_high_stress,
            expected_utility=utility,
        )

    def recommend(
        self,
        scenario: Scenario
    ) -> tuple[ActionResult, List[ActionResult]]:
        results = [
            self.evaluate_action(scenario, action)
            for action in ACTIONS
        ]

        best = max(
            results,
            key=lambda result: result.expected_utility
        )

        return best, results
