"""Slack, Telegram, and Google Sheets delivery. Empty settings stay on the local sink."""
from __future__ import annotations

import os
import re
from urllib.parse import urlparse

SLACK_HOST = "hooks.slack.com"
TELEGRAM_HOST = "api.telegram.org"
SHEETS_HOST = "script.google.com"
_TOKEN_RE = re.compile(r"^\d{6,12}:[A-Za-z0-9_-]{20,}$")
_CHAT_RE = re.compile(r"^-?\d{1,20}$")
_BOT_IN_TEXT = re.compile(r"bot\d+:[A-Za-z0-9_-]+")
_SLACK_IN_TEXT = re.compile(r"hooks\.slack\.com/services/\S+")


def slack_allowed(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and parsed.hostname == SLACK_HOST and parsed.path.startswith("/services/")


def telegram_base_allowed(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and parsed.hostname == TELEGRAM_HOST


def sheets_allowed(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and parsed.hostname == SHEETS_HOST


def token_allowed(token: str) -> bool:
    return _TOKEN_RE.fullmatch(token or "") is not None


def chat_id_allowed(chat_id: str) -> bool:
    return _CHAT_RE.fullmatch(chat_id or "") is not None


def scrub(text: str) -> str:
    cleaned = _BOT_IN_TEXT.sub("bot<redacted>", text or "")
    cleaned = _SLACK_IN_TEXT.sub("hooks.slack.com/services/<redacted>", cleaned)
    return cleaned[:300]


def _post_json(url: str, payload: dict) -> tuple[bool, str]:
    import httpx

    try:
        response = httpx.post(url, json=payload, timeout=10.0)
    except Exception as exc:
        return False, scrub(str(exc)) or "request failed"
    if 200 <= response.status_code < 300:
        return True, ""
    return False, f"HTTP {response.status_code}"


def deliver_sheet(row: dict) -> dict:
    url = os.environ.get("SHEETS_WEBHOOK_URL", "").strip()
    if not url:
        return {"destination": "mock", "ok": True, "error": ""}
    if not sheets_allowed(url):
        return {"destination": "rejected", "ok": False, "error": "SHEETS_WEBHOOK_URL host is not allowed"}
    ok, error = _post_json(url, row)
    return {"destination": "live" if ok else "error", "ok": ok, "error": error}


def deliver_alert(text: str) -> list[dict]:
    results = []
    slack = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if slack:
        results.append(_deliver_slack(slack, text))
    if token or chat:
        results.append(_deliver_telegram(token, chat, text))
    if not results:
        results.append({"channel": "mock", "posted": True, "destination": "mock", "body": text})
    return results


def _deliver_slack(url: str, text: str) -> dict:
    if not slack_allowed(url):
        return {"channel": "slack", "posted": False, "destination": "rejected", "body": text}
    ok, _error = _post_json(url, {"text": text[:3000]})
    return {"channel": "slack", "posted": ok, "destination": "live" if ok else "error", "body": text}


def _deliver_telegram(token: str, chat: str, text: str) -> dict:
    base = os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org").strip()
    if not (token_allowed(token) and chat_id_allowed(chat) and telegram_base_allowed(base)):
        return {"channel": "telegram", "posted": False, "destination": "rejected", "body": text}
    url = base.rstrip("/") + f"/bot{token}/sendMessage"
    ok, _error = _post_json(url, {"chat_id": chat, "text": text[:3500]})
    return {"channel": "telegram", "posted": ok, "destination": "live" if ok else "error", "body": text}


def alert_text(payload: dict) -> str:
    error_class = payload.get("error_class") or "none"
    return (
        f"[DEAD] {payload.get('job_name')} {payload.get('event_id')} "
        f"after {payload.get('attempt_count')} attempt(s): {error_class} — {payload.get('message')}"
    )
