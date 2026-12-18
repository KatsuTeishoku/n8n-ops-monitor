"""Ops monitor API. The n8n workflow and the demo form both call it."""
from __future__ import annotations

import os

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import alerts
import db
import policy
import service

VERSION = "1.0.1"
MAX_BODY = 20_000
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

app = FastAPI(title="Ops Monitor", version=VERSION, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
def startup() -> None:
    db.init_schema()


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        body = await request.body()
        if len(body) > MAX_BODY:
            return JSONResponse({"ok": False, "status": "invalid", "errors": ["payload too large"]}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex"
    response.headers["Cache-Control"] = "no-store"
    return response


def _authorized(x_api_key: str | None) -> None:
    expected = os.environ.get("OPS_API_KEY", "").strip()
    if expected and (x_api_key or "") != expected:
        raise HTTPException(status_code=401, detail="unauthorized")


async def _json(request: Request) -> dict:
    try:
        data = await request.json()
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _health() -> dict:
    slack = "live" if os.environ.get("SLACK_WEBHOOK_URL", "").strip() else "mock"
    telegram = "live" if os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() else "mock"
    sheet = "live" if os.environ.get("SHEETS_WEBHOOK_URL", "").strip() else "mock"
    return {
        "status": "ok",
        "version": VERSION,
        "postgres": "up",
        "sheet": sheet,
        "slack": slack,
        "telegram": telegram,
        "max_attempts": policy.MAX_ATTEMPTS,
        "backoff_ms": [policy.BACKOFF_MS[1], policy.BACKOFF_MS[2]],
    }


@app.get("/livez")
def livez():
    try:
        db.ping()
    except Exception:
        return JSONResponse({"status": "down"}, status_code=503)
    return {"status": "ok"}


@app.get("/api/health")
def health():
    body = _health()
    try:
        db.ping()
    except Exception:
        body["status"] = "down"
        body["postgres"] = "down"
        return JSONResponse(body, status_code=503)
    return body


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.post("/api/jobs/run")
async def jobs_run(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    payload, errors = policy.validate_job(await _json(request))
    if errors:
        return {"ok": False, "status": "invalid", "errors": errors}
    return service.run_job(**payload)


@app.post("/api/jobs/run-and-route")
async def jobs_route(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    payload, errors = policy.validate_job(await _json(request))
    if errors:
        return JSONResponse({"ok": False, "status": "invalid", "errors": errors}, status_code=422)
    return service.route_job(service.run_job(**payload))


@app.post("/api/errors")
async def errors(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    payload, errors = policy.validate_error(await _json(request))
    if errors:
        return {"ok": False, "status": "invalid", "errors": errors}
    return service.ingest(**payload)


@app.post("/api/errors-and-route")
async def errors_route(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    payload, errors = policy.validate_error(await _json(request))
    if errors:
        return JSONResponse({"ok": False, "status": "invalid", "errors": errors}, status_code=422)
    return service.route_job(service.ingest(**payload))


@app.post("/api/sheet")
async def sheet(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    return service.write_sheet(await _json(request))


@app.post("/api/alert")
async def alert(request: Request, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    return service.send_alert(await _json(request))


@app.get("/api/events/{event_id}")
def one_event(event_id: str, x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    with db.connect() as conn:
        rows = db.fetch_attempts(conn, event_id)
    if not rows:
        return JSONResponse({"ok": False, "status": "invalid", "errors": ["event not found"]}, status_code=404)
    return {"ok": True, "event_id": event_id, "attempts": rows, "attempt_count": len(rows), "state": rows[-1]["state"]}


@app.get("/api/events")
def events(x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    return {"events": db.recent()}


@app.get("/api/stats")
def stats(x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    return db.stats()


@app.post("/api/reset")
def reset(x_api_key: str | None = Header(default=None)):
    _authorized(x_api_key)
    if os.environ.get("ALLOW_RESET", "0") != "1":
        raise HTTPException(status_code=403, detail="reset disabled")
    db.reset()
    return {"ok": True}


@app.get("/api/sinks")
def sinks():
    return {
        "sheet_host": alerts.SHEETS_HOST,
        "slack_host": alerts.SLACK_HOST,
        "telegram_host": alerts.TELEGRAM_HOST,
        **_health(),
    }
