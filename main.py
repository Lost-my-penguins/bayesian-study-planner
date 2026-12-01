"""Run the Bayesian COSC 329 study planner from the VS Code terminal."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from planner import BayesianStudyPlanner, Scenario
from calendar_service import create_demo_event, create_google_calendar_event


def load_scenarios(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def print_results(scenario: Scenario, best, results) -> None:
    print("\n" + "=" * 72)
    print(f"SCENARIO: {scenario.name}")
    if scenario.description:
        print(scenario.description)
    print(f"Concept difficulties: {', '.join(scenario.concept_difficulties)}")
    print(f"Days until exam: {scenario.days_until_exam} ({scenario.days_state})")
    print(f"Current stress: {scenario.current_stress}")
    print("-" * 72)
    print(f"{'Action':<12}{'Success %':>13}{'P(high stress)':>17}{'Utility':>13}")
    for result in results:
        print(
            f"{result.action:<12}"
            f"{result.expected_success_percent:>12.2f}%"
            f"{result.probability_high_stress:>16.3f}"
            f"{result.expected_utility:>13.2f}"
        )
    print("-" * 72)
    print(f"RECOMMENDED ACTION: {best.action.upper()}")
    print(f"Expected utility: {best.expected_utility:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bayesian personalized study planner")
    parser.add_argument(
        "--scenario",
        default="all",
        help="Scenario name from scenarios.json, or 'all' (default)."
    )
    parser.add_argument(
        "--calendar",
        choices=["demo", "google", "none"],
        default="demo",
        help="Calendar destination. 'demo' writes local JSON; 'google' creates an event."
    )
    parser.add_argument("--scenarios-file", default="scenarios.json")
    args = parser.parse_args()

    scenarios_data = load_scenarios(args.scenarios_file)
    if args.scenario == "all":
        selected = scenarios_data.items()
    else:
        if args.scenario not in scenarios_data:
            parser.error(
                f"Unknown scenario '{args.scenario}'. Choose from: "
                + ", ".join(scenarios_data)
            )
        selected = [(args.scenario, scenarios_data[args.scenario])]

    planner = BayesianStudyPlanner()

    for name, data in selected:
        scenario = Scenario(
            name=name,
            concept_difficulties=data["concept_difficulties"],
            days_until_exam=int(data["days_until_exam"]),
            current_stress=data["current_stress"],
            description=data.get("description", ""),
        )
        best, results = planner.recommend(scenario)
        print_results(scenario, best, results)

        if args.calendar == "demo":
            event = create_demo_event(
                best.action, scenario.days_until_exam,
                title=f"COSC 329 — {best.action.title()} ({scenario.name})"
            )
            print(f"Demo calendar event saved: {event['summary']}")
        elif args.calendar == "google":
            event = create_google_calendar_event(
                best.action, scenario.days_until_exam,
                title=f"COSC 329 — {best.action.title()} ({scenario.name})"
            )
            print(f"Google Calendar event created: {event.get('htmlLink', '(no link)')}")
        else:
            print("Calendar integration skipped.")


if __name__ == "__main__":
    main()
