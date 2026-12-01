"""Demo JSON calendar and optional Google Calendar event creation."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, time
from pathlib import Path
from typing import Optional

DEMO_FILE = Path("demo_calendar.json")


def _event_start_for_action(action: str, days_until_exam: int) -> datetime:
    # Study today unless it is already late; otherwise start tomorrow.
    now = datetime.now().astimezone()
    target_date = now.date()
    if now.hour >= 17:
        target_date += timedelta(days=1)

    # Avoid scheduling a long block on the exam day.
    if days_until_exam == 0:
        target_date = now.date()
    return datetime.combine(target_date, time(9, 0), tzinfo=now.astimezone().tzinfo)


def create_demo_event(action: str, days_until_exam: int, title: str) -> dict:
    """Add a planned action to a local JSON calendar for reproducible demos."""
    start = _event_start_for_action(action, days_until_exam)
    if action == "intense":
        end = start + timedelta(hours=5)
        event = {
            "summary": title or "COSC 329 — Focused 5-hour study block",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "kind": "study",
            "note": "Mandatory focused study block selected by expected utility."
        }
    elif action == "review":
        end = start + timedelta(hours=1)
        event = {
            "summary": title or "COSC 329 — Light review",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "kind": "study",
            "note": "One-hour review selected by expected utility."
        }
    else:
        # A rest-day marker is added; the demo does not delete other events.
        event = {
            "summary": title or "COSC 329 — Protected rest day",
            "start": start.date().isoformat(),
            "end": (start.date() + timedelta(days=1)).isoformat(),
            "kind": "rest",
            "note": "Rest recommendation. Existing calendar events are not deleted."
        }

    events = []
    if DEMO_FILE.exists():
        try:
            events = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            events = []
    events.append(event)
    DEMO_FILE.write_text(json.dumps(events, indent=2), encoding="utf-8")
    return event


def create_google_calendar_event(action: str, days_until_exam: int, title: str):
    """
    Create a real Google Calendar event.

    Requires credentials.json from a Google Cloud Desktop OAuth client.
    On first run, opens a browser for user consent and saves token.json.
    """
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Google Calendar packages missing. Run: pip install -r requirements.txt"
        ) from exc

    scopes = ["https://www.googleapis.com/auth/calendar.events"]
    token_path = Path("token.json")
    credentials_path = Path("credentials.json")
    creds = None

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not credentials_path.exists():
                raise FileNotFoundError(
                    "credentials.json not found. Download a Desktop OAuth client "
                    "from Google Cloud and place it in the project folder."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path), scopes
            )
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    service = build("calendar", "v3", credentials=creds)
    start = _event_start_for_action(action, days_until_exam)

    if action == "rest":
        body = {
            "summary": title or "COSC 329 — Protected rest day",
            "start": {"date": start.date().isoformat()},
            "end": {"date": (start.date() + timedelta(days=1)).isoformat()},
            "description": (
                "Bayesian study planner recommended a rest day. "
                "This creates a marker; it does not delete existing events."
            ),
        }
    else:
        hours = 5 if action == "intense" else 1
        end = start + timedelta(hours=hours)
        body = {
            "summary": title or (
                "COSC 329 — Focused study (5 hours)"
                if action == "intense"
                else "COSC 329 — Light review (1 hour)"
            ),
            "start": {"dateTime": start.isoformat()},
            "end": {"dateTime": end.isoformat()},
            "description": (
                f"Study action selected by Bayesian expected utility: {action}."
            ),
        }

    return service.events().insert(calendarId="primary", body=body).execute()
