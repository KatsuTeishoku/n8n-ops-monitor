"""Run a job or store an external error, then fan out to the sheet and the alert sink."""
from __future__ import annotations

import time

import alerts
import db
import policy


def _invalid(errors: list[str]) -> dict:
    return {"ok": False, "status": "invalid", "errors": errors}


def _payload(rows: list[dict], replayed: bool, started: float) -> dict:
    last = rows[-1]
    seen = [row["error_class"] for row in rows if row["error_class"]]
    return {
        "ok": True,
        "status": "logged",
        "event_id": last["event_id"],
        "job_name": last["job_name"],
        "source": last["source"],
        "scenario": last["scenario"],
        "state": last["state"],
        "should_alert": last["state"] == "dead",
        "replayed": replayed,
        "attempt_count": len(rows),
        "error_class": seen[-1] if seen else None,
        "message": last["message"],
        "attempts": [
            {
                "attempt": row["attempt"],
                "state": row["state"],
                "error_class": row["error_class"],
                "message": row["message"],
                "backoff_ms": row["backoff_ms"],
                "duration_ms": row["duration_ms"],
            }
            for row in rows
        ],
        "wall_ms": int((time.perf_counter() - started) * 1000),
    }


def run_job(event_id: str, job_name: str, scenario: str, source: str) -> dict:
    started = time.perf_counter()
    steps = policy.plan(scenario)
    with db.locked(event_id) as conn:
        rows = db.fetch_attempts(conn, event_id)
        if rows and rows[0]["scenario"] not in policy.JOB_SCENARIOS:
            return _invalid(["event_id already used"])
        if rows and rows[-1]["state"] in policy.TERMINAL:
            return _payload(rows, True, started)
        if rows and rows[-1]["state"] == "retrying":
            time.sleep(rows[-1]["backoff_ms"] / 1000)
        if len(rows) > len(steps):
            return _invalid(["event_id already used"])
        done = list(rows)
        for step in steps[len(rows):]:
            t0 = time.perf_counter()
            stored = db.insert_attempt(conn, {
                "event_id": event_id,
                "attempt": step["attempt"],
                "job_name": job_name,
                "source": source,
                "scenario": scenario,
                "state": step["state"],
                "error_class": step["error_class"],
                "message": step["message"],
                "backoff_ms": step["backoff_ms"],
                "duration_ms": 0,
            })
            stored["duration_ms"] = int((time.perf_counter() - t0) * 1000)
            done.append(stored)
            if not step["retry"]:
                break
            time.sleep(step["backoff_ms"] / 1000)
        return _payload(done, False, started)


def ingest(event_id: str, job_name: str, severity: str, message: str, source: str) -> dict:
    started = time.perf_counter()
    decision = policy.ingest_decision(severity)
    with db.locked(event_id) as conn:
        rows = db.fetch_attempts(conn, event_id)
        if rows and rows[0]["scenario"] != "ingest":
            return _invalid(["event_id already used"])
        if rows and rows[-1]["state"] in policy.TERMINAL:
            return _payload(rows, True, started)
        stored = db.insert_attempt(conn, {
            "event_id": event_id,
            "attempt": 1,
            "job_name": job_name,
            "source": source,
            "scenario": "ingest",
            "state": decision["state"],
            "error_class": decision["error_class"],
            "message": message,
            "backoff_ms": 0,
            "duration_ms": 0,
        })
        return _payload([stored], False, started)


def write_sheet(payload: dict) -> dict:
    if payload.get("status") != "logged":
        return _invalid(["sheet row requires a logged event"])
    with db.locked(payload["event_id"]) as conn:
        existing = db.fetch_sheet(conn, payload["event_id"])
        if existing:
            return {"ok": True, "action": "existing", "replayed": True, **dict(existing)}
        row = {
            "event_id": payload["event_id"],
            "job_name": payload["job_name"],
            "state": payload["state"],
            "attempts": payload["attempt_count"],
            "error_class": payload.get("error_class"),
            "message": payload["message"],
        }
        delivery = alerts.deliver_sheet(row)
        stored = db.insert_sheet(conn, {**row, "destination": delivery["destination"]})
        return {
            "ok": bool(delivery["ok"]),
            "action": "created",
            "replayed": False,
            "error": delivery["error"],
            **dict(stored),
        }


def send_alert(payload: dict) -> dict:
    if payload.get("status") != "logged":
        return _invalid(["alert requires a logged event"])
    if not payload.get("should_alert"):
        return {"ok": True, "posted": False, "destination": "skipped", "channels": [], "replayed": False}
    text = alerts.alert_text(payload)
    with db.locked(payload["event_id"]) as conn:
        existing = db.fetch_alerts(conn, payload["event_id"])
        if existing:
            return _alert_summary(existing, True)
        delivered = alerts.deliver_alert(text)
        for item in delivered:
            db.insert_alert(conn, {
                "event_id": payload["event_id"],
                "channel": item["channel"],
                "posted": item["posted"],
                "destination": item["destination"],
                "body": item["body"],
            })
        return _alert_summary(db.fetch_alerts(conn, payload["event_id"]), False)


def _alert_summary(rows: list[dict], replayed: bool) -> dict:
    posted = [row for row in rows if row["posted"]]
    destinations = {row["destination"] for row in rows}
    if len(destinations) == 1:
        destination = next(iter(destinations))
    elif posted:
        destination = "partial"
    else:
        destination = "error"
    return {
        "ok": True,
        "posted": bool(posted),
        "destination": destination,
        "channels": [row["channel"] for row in rows],
        "replayed": replayed,
    }


def route_job(payload: dict) -> dict:
    result = dict(payload)
    if result.get("status") != "logged":
        return result
    result["sheet"] = write_sheet(result)
    result["alert"] = send_alert(result)
    return result
