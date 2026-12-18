#!/usr/bin/env python3
"""HTTP checks against a running ops-app. Prints VERIFY_JSON on the last line."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

BASE = os.environ.get("VERIFY_BASE", "http://127.0.0.1:8098")
checks = []


def call(method: str, path: str, body: dict | None = None, raw: bytes | None = None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    headers = {"Content-Type": "application/json"} if data is not None else {}
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = response.read()
            code = response.status
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        code = exc.code
    elapsed = (time.perf_counter() - started) * 1000
    parsed = json.loads(payload.decode() or "{}")
    return code, parsed, round(elapsed, 2)


def add(name: str, ok: bool, detail: str) -> None:
    checks.append({"name": name, "ok": ok, "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  ({detail})")


def main() -> None:
    code, health, _ms = call("GET", "/api/health")
    add("health is ok", code == 200 and health.get("postgres") == "up" and health.get("sheet") == "mock", f"HTTP {code} {health.get('version')}")
    code, _reset, _ms = call("POST", "/api/reset", {})
    add("reset allowed on this local stack", code == 200, f"HTTP {code}")

    timings = {}

    code, ok, ms = call("POST", "/api/jobs/run-and-route", {"event_id": "A", "job_name": "nightly-invoice", "scenario": "ok", "source": "verify"})
    timings["ok"] = ms
    add(
        "A success is one attempt and no alert",
        code == 200 and ok.get("state") == "succeeded" and ok.get("attempt_count") == 1 and ok["alert"]["posted"] is False and ok["sheet"]["action"] == "created" and ms < 250,
        f"HTTP {code} attempts={ok.get('attempt_count')} alert={ok.get('alert', {}).get('destination')} {ms} ms",
    )

    code, transient, ms = call("POST", "/api/jobs/run-and-route", {"event_id": "B", "job_name": "webhook-replay", "scenario": "transient", "source": "verify"})
    timings["transient"] = ms
    states = [row["state"] for row in transient.get("attempts", [])]
    backoffs = [row["backoff_ms"] for row in transient.get("attempts", [])]
    add(
        "B transient retries twice then succeeds",
        code == 200 and states == ["retrying", "retrying", "succeeded"] and backoffs == [100, 250, 0] and transient["alert"]["destination"] == "skipped" and ms >= 300,
        f"HTTP {code} states={states} backoff={backoffs} {ms} ms",
    )

    code, permanent, ms = call("POST", "/api/jobs/run-and-route", {"event_id": "C", "job_name": "bad-payload", "scenario": "permanent", "source": "verify"})
    timings["permanent"] = ms
    add(
        "C permanent failure is a dead letter and one alert",
        code == 200 and permanent.get("state") == "dead" and permanent.get("attempt_count") == 1 and permanent["alert"]["posted"] is True and permanent["alert"]["destination"] == "mock" and permanent["alert"]["channels"] == ["mock"],
        f"HTTP {code} state={permanent.get('state')} alert={permanent.get('alert', {}).get('destination')} {ms} ms",
    )

    code, exhausted, ms = call("POST", "/api/jobs/run-and-route", {"event_id": "D", "job_name": "vendor-sync", "scenario": "exhausted", "source": "verify"})
    timings["exhausted"] = ms
    add(
        "D rate limit exhausts three attempts then alerts",
        code == 200 and [row["state"] for row in exhausted.get("attempts", [])] == ["retrying", "retrying", "dead"] and exhausted["alert"]["posted"] is True and ms >= 300,
        f"HTTP {code} attempts={exhausted.get('attempt_count')} {ms} ms",
    )

    code, replay, ms = call("POST", "/api/jobs/run-and-route", {"event_id": "A", "job_name": "nightly-invoice", "scenario": "ok", "source": "verify"})
    add(
        "A replay does not add an attempt or a sheet row",
        code == 200 and replay.get("replayed") is True and replay.get("attempt_count") == 1 and replay["sheet"]["action"] == "existing",
        f"HTTP {code} replayed={replay.get('replayed')} sheet={replay.get('sheet', {}).get('action')} {ms} ms",
    )

    code, invalid, _ms = call("POST", "/api/jobs/run-and-route", {"event_id": "bad id", "job_name": "x", "scenario": "ok"})
    add("invalid job on the demo route is HTTP 422", code == 422 and invalid.get("status") == "invalid", f"HTTP {code}")

    code, still, _ms = call("POST", "/api/jobs/run", {"event_id": "bad id", "job_name": "x", "scenario": "ok"})
    add("invalid job on /api/jobs/run stays HTTP 200", code == 200 and still.get("status") == "invalid", f"HTTP {code} status={still.get('status')}")

    code, big, _ms = call("POST", "/api/jobs/run", raw=b'{"event_id":"Z","job_name":"x","scenario":"ok","pad":"' + (b"a" * 21000) + b'"}')
    add("oversized body is HTTP 413", code == 413, f"HTTP {code}")

    code, critical, ms = call("POST", "/api/errors-and-route", {
        "event_id": "E", "job_name": "billing-hook", "severity": "critical", "message": "payment provider returned 503", "source": "verify",
    })
    timings["critical"] = ms
    add(
        "E critical ingest alerts once and does not retry",
        code == 200 and critical.get("state") == "dead" and critical.get("attempt_count") == 1 and critical["alert"]["posted"] is True,
        f"HTTP {code} attempts={critical.get('attempt_count')} {ms} ms",
    )

    code, warning, ms = call("POST", "/api/errors-and-route", {
        "event_id": "F", "job_name": "disk-space", "severity": "warning", "message": "disk at 80 percent", "source": "verify",
    })
    timings["warning"] = ms
    add(
        "F warning is logged and does not alert",
        code == 200 and warning.get("state") == "noted" and warning["alert"]["destination"] == "skipped" and warning["sheet"]["action"] == "created",
        f"HTTP {code} state={warning.get('state')} {ms} ms",
    )

    code, warning_again, _ms = call("POST", "/api/errors", {
        "event_id": "F", "job_name": "disk-space", "severity": "warning", "message": "disk at 80 percent", "source": "verify",
    })
    add("F replay stays one row", code == 200 and warning_again.get("replayed") is True and warning_again.get("attempt_count") == 1, f"HTTP {code}")

    code, clash, _ms = call("POST", "/api/errors", {
        "event_id": "A", "job_name": "nightly-invoice", "severity": "error", "message": "should not replace the job", "source": "verify",
    })
    add("job event id cannot be reused as an ingest", code == 200 and clash.get("status") == "invalid", f"HTTP {code} status={clash.get('status')}")

    code, stats, _ms = call("GET", "/api/stats")
    expected_attempts = 1 + 3 + 1 + 3 + 1 + 1
    add(
        "stats match the scripted events",
        stats.get("attempts") == expected_attempts and stats.get("by_state", {}).get("succeeded") == 2 and stats.get("by_state", {}).get("retrying") == 4 and stats.get("by_state", {}).get("dead") == 3 and stats.get("by_state", {}).get("noted") == 1 and stats.get("sheet_rows") == 6 and stats.get("alerts_posted") == 3,
        json.dumps(stats, separators=(",", ":")),
    )

    code, stored, _ms = call("GET", "/api/events/B")
    add("B is stored as three attempts", code == 200 and stored.get("attempt_count") == 3 and stored.get("state") == "succeeded", f"HTTP {code} count={stored.get('attempt_count')}")

    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    summary = {
        "base": BASE,
        "passed": passed,
        "failed": failed,
        "total": len(checks),
        "timings_ms": timings,
        "health": health,
        "stats": stats,
        "checks": checks,
    }
    print(f"== RESULT: {passed}/{len(checks)} passed, {failed} failed ==")
    print("VERIFY_JSON:" + json.dumps(summary, separators=(",", ":")))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
