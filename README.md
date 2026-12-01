# COSC 329 — Bayesian Study Planner

A personalized study-planning prototype that uses a handcrafted Bayesian network, exact inference, an expected-utility decision rule, and a calendar integration. It is designed to be easy to run and demonstrate in VS Code.

## Project / bug status

- Project status: core prototype implemented.
- Bayesian network: implemented and validated using `pgmpy`.
- Expected utility and action selection: implemented.
- Demo calendar: implemented using a local JSON file.
- Google Calendar: optional OAuth integration implemented; requires personal Google Cloud credentials.
- Known limitations: CPTs are illustrative handcrafted assumptions, not learned from student data. Calendar scheduling currently selects a simple 9:00 AM start and does not inspect existing busy events or automatically find conflicts. Rest-day events are markers; existing calendar events are never deleted.

## Features completed

- Three concept difficulty variables (easy / medium / hard).
- Days remaining and current stress evidence.
- Three actions: intense 5-hour study, 1-hour review, and rest day.
- Three concept-success outcome variables and one post-action stress outcome.
- Built-in `pgmpy` Variable Elimination inference.
- Expected utility calculation for every action.
- Four demonstration student scenarios.
- Local JSON calendar for offline demonstration.
- Optional Google Calendar event creation.
- Unit tests.

## Bayesian network

The model contains 10 variables:

```mermaid
flowchart LR
  D1[Difficulty 1] --> S1[Concept success 1]
  D2[Difficulty 2] --> S2[Concept success 2]
  D3[Difficulty 3] --> S3[Concept success 3]
  T[Days remaining] --> S1
  T --> S2
  T --> S3
  A[Study action] --> S1
  A --> S2
  A --> S3
  C[Current stress] --> H[Stress after action]
  T --> H
  A --> H
```

### Variables and states

| Variable | States | Meaning |
|---|---|---|
| Difficulty 1–3 | easy, medium, hard | User's current estimate of each concept's difficulty |
| Days remaining | urgent, soon, plenty | 0–2 days, 3–7 days, or 8+ days |
| Current stress | low, medium, high | User's self-reported stress |
| Action | intense, review, rest | Candidate action evaluated by the planner |
| Concept success 1–3 | low, high | Whether the student is likely to master each concept |
| Stress after action | low, high | Whether stress is likely to remain high after the action |

The network has 10 variables: 3 difficulty, 1 days remaining, 1 current stress, 1 action, 3 concept success, and 1 stress-after-action.

### CPT parameter explanation

All CPTs are handcrafted and documented in `planner.py`.

- Difficulty prior: easy 0.30, medium 0.45, hard 0.25. These priors are only used if difficulty is not observed; the demo scenarios provide evidence for each concept.
- Days prior: urgent 0.25, soon 0.35, plenty 0.40. Scenarios provide observed days-remaining evidence.
- Stress prior: low 0.30, medium 0.45, high 0.25. Scenarios provide observed stress evidence.
- Action prior: uniform across the three actions. Each candidate action is then evaluated as evidence, rather than selected from this prior.
- Concept success: starts from easy 0.86, medium 0.66, hard 0.40. Intense study adds 0.17, review adds 0.09, and rest subtracts 0.06. Urgent timing adds 0.06 and soon adds 0.03. Probabilities are clipped to [0.05, 0.97].
- High stress after action: baseline high-stress probability is 0.12 / 0.42 / 0.72 for current low / medium / high stress. Intense adds 0.20, review adds 0.04, rest subtracts 0.27. Urgent timing adds 0.12 and soon adds 0.05. Probabilities are clipped to [0.03, 0.95].

These values are transparent model assumptions chosen to produce interpretable trade-offs. They should be calibrated with real data if the system were deployed beyond this course project.

## Inference task

For each candidate action, the program conditions on:

- Difficulty 1, 2, and 3
- Days remaining
- Current stress
- The candidate action

It uses `pgmpy.inference.VariableElimination` to query:

- `ConceptSuccess_1`
- `ConceptSuccess_2`
- `ConceptSuccess_3`
- `StressAfter`

The expected success score is the average probability of high success across the three concepts, converted to a percentage.

## Utility function

```text
Utility(action) =
    100 * average(P(ConceptSuccess_i = high))
    - 35 * P(StressAfter = high)
    - action burden
```

Action burden: intense = 8, review = 2, rest = 0 utility points.

The success term rewards preparation. The stress term penalizes the chance of high stress. The action burden represents the time and disruption associated with a long study block. The planner computes expected utility for all three actions and selects the maximum.

## File structure

```text
COSC329_Bayesian_Study_Planner/
├── main.py                 # CLI, scenarios, report, calendar handoff
├── planner.py              # Bayesian network, CPTs, inference, utility
├── calendar_service.py     # Demo JSON calendar + optional Google Calendar
├── scenarios.json          # Reproducible student scenario inputs
├── requirements.txt        # Python dependencies
├── tests/
│   └── test_planner.py     # Unit and model tests
├── README.md
└── .gitignore
```

## Setup in VS Code

Use Python 3.10+ (Python 3.13 is suitable if the installed dependencies support it).

1. Open this project folder in VS Code.
2. Open Terminal → New Terminal.
3. Create and activate an environment (optional but recommended):

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Run the planner

Run all scenarios and write events to the local demo calendar:

```bash
python main.py
```

Run one scenario:

```bash
python main.py --scenario struggling_student
```

Run without calendar output:

```bash
python main.py --calendar none
```

The default demo calendar writes to `demo_calendar.json`. It is safe to run offline and does not modify a real calendar.

## Google Calendar API setup (optional)

1. Create or select a project in Google Cloud Console.
2. Enable the Google Calendar API.
3. Configure the OAuth consent screen for testing.
4. Create an OAuth Client ID with application type **Desktop app**.
5. Download the client JSON and place it in this project folder as `credentials.json`.
6. Run:

```bash
python main.py --scenario struggling_student --calendar google
```

A browser opens for Google authorization on first run. The app uses the `calendar.events` scope and saves the token locally as `token.json`. Keep both files private and do not commit them. Add them to `.gitignore` (already included).

The Google option creates a new event. It does not delete existing events or inspect conflicts in this version.

## Testing

Run:

```bash
python -m unittest discover -s tests -v
```

Test criteria:

- The model has exactly 10 variables and all CPDs validate.
- Each action produces valid probability values.
- The selected action is one of the defined actions and has maximum expected utility.
- Invalid scenario data is rejected.
- Different student scenarios produce different action utility profiles.

Scenario test data is in `scenarios.json`. For demonstration, run `python main.py --calendar none` and show the printed utility table for each scenario.

## Reproducibility

- Install the dependencies from `requirements.txt`.
- Use the included `scenarios.json`.
- Run the command-line instructions above.
- No training dataset is needed because the model uses explicitly handcrafted CPTs.
- The Google Calendar demonstration additionally requires the user's own OAuth credentials and consent.
