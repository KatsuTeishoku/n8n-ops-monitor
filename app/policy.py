"""Retry, dead-letter, and alert rules. No database and no network."""
from __future__ import annotations

import re

MAX_ATTEMPTS = 3
BACKOFF_MS = {1: 100, 2: 250}
TERMINAL = {"succeeded", "dead", "noted"}
JOB_SCENARIOS = ("ok", "transient", "permanent", "exhausted")
SEVERITIES = ("info", "warning", "error", "critical")
PERMANENT = {"validation", "auth", "not_found", "schema"}
TRANSIENT = {"timeout", "unavailable", "rate_limit", "connection"}

# Failures before the first success. A shorter list means the later attempts succeed.
_FAILURES = {
    "ok": [],
    "transient": ["timeout", "timeout"],
    "permanent": ["validation"],
    "exhausted": ["rate_limit", "rate_limit", "rate_limit"],
}

_MESSAGES = {
    "timeout": "upstream timed out",
    "unavailable": "upstream unavailable",
    "rate_limit": "upstream rate limit",
    "connection": "connection reset",
    "validation": "payload failed schema check",
    "auth": "upstream rejected credentials",
    "not_found": "upstream resource missing",
    "schema": "payload failed schema check",
}

EVENT_RE = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")
NAME_RE = re.compile(r"^[A-Za-z0-9 ._-]{1,80}$")
SOURCE_RE = re.compile(r"^[A-Za-z0-9._:-]{1,40}$")


def classify(error_class: str) -> str:
    if error_class in TRANSIENT:
        return "transient"
    return "permanent"


def decide(attempt: int, error_class: str | None) -> dict:
    if error_class is None:
        return {"state": "succeeded", "retry": False, "alert": False, "backoff_ms": 0}
    if classify(error_class) == "transient" and attempt < MAX_ATTEMPTS:
        return {"state": "retrying", "retry": True, "alert": False, "backoff_ms": BACKOFF_MS[attempt]}
    return {"state": "dead", "retry": False, "alert": True, "backoff_ms": 0}


def message_for(error_class: str | None, state: str) -> str:
    if error_class is None or state == "succeeded":
        return "attempt succeeded"
    return _MESSAGES.get(error_class, error_class)


def plan(scenario: str) -> list[dict]:
    failures = _FAILURES[scenario]
    steps = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        error_class = failures[attempt - 1] if attempt - 1 < len(failures) else None
        decision = decide(attempt, error_class)
        steps.append({
            "attempt": attempt,
            "error_class": error_class,
            "message": message_for(error_class, decision["state"]),
            **decision,
        })
        if not decision["retry"]:
            break
    return steps


def ingest_decision(severity: str) -> dict:
    alert = severity in ("error", "critical")
    return {"state": "dead" if alert else "noted", "alert": alert, "error_class": severity}


def _clean(value: object) -> str:
    return str(value or "").strip()


def validate_job(body: dict) -> tuple[dict | None, list[str]]:
    errors = []
    event_id = _clean(body.get("event_id"))
    job_name = _clean(body.get("job_name"))
    scenario = _clean(body.get("scenario")).lower()
    source = _clean(body.get("source") or "api")
    if not EVENT_RE.fullmatch(event_id):
        errors.append("event_id must be 1-80 characters: letters, digits, dot, underscore, colon, or hyphen")
    if not NAME_RE.fullmatch(job_name):
        errors.append("job_name must be 1-80 characters: letters, digits, space, dot, underscore, or hyphen")
    if scenario not in JOB_SCENARIOS:
        errors.append("scenario must be ok, transient, permanent, or exhausted")
    if not SOURCE_RE.fullmatch(source):
        errors.append("source must be 1-40 characters: letters, digits, dot, underscore, colon, or hyphen")
    if errors:
        return None, errors
    return {"event_id": event_id, "job_name": job_name, "scenario": scenario, "source": source}, []


def validate_error(body: dict) -> tuple[dict | None, list[str]]:
    errors = []
    event_id = _clean(body.get("event_id"))
    job_name = _clean(body.get("job_name"))
    severity = _clean(body.get("severity")).lower()
    message = _clean(body.get("message"))
    source = _clean(body.get("source") or "api")
    if not EVENT_RE.fullmatch(event_id):
        errors.append("event_id must be 1-80 characters: letters, digits, dot, underscore, colon, or hyphen")
    if not NAME_RE.fullmatch(job_name):
        errors.append("job_name must be 1-80 characters: letters, digits, space, dot, underscore, or hyphen")
    if severity not in SEVERITIES:
        errors.append("severity must be info, warning, error, or critical")
    if not message or len(message) > 500:
        errors.append("message must be 1-500 characters")
    if not SOURCE_RE.fullmatch(source):
        errors.append("source must be 1-40 characters: letters, digits, dot, underscore, colon, or hyphen")
    if errors:
        return None, errors
    return {
        "event_id": event_id,
        "job_name": job_name,
        "severity": severity,
        "message": message,
        "source": source,
    }, []
