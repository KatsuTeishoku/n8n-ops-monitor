# Changelog

All notable changes to the Error Handling and Monitoring workflow are recorded here.
The version number matches the `version` field from `GET /api/health`.

## 1.0.1 — 2026-12-15

Command Prompt wrappers `startOpsMonitor.cmd` and `stopOpsMonitor.cmd`. Stopping keeps the Postgres data.

The form has light and dark modes. The page, the cards, and the active steps are separate grays, and the theme cross-fades in 220 ms. The choice follows the system until you switch it, then it stays in the browser. A reduced-motion setting turns that fade off. The retry policy is unchanged, so the 1.0.0 timings still apply.

## 1.0.0 — 2026-12-15

First public portfolio release.

- Two n8n webhooks: `ops-job` runs the retry policy, `ops-error` ingests an external failure into the same log.
- Postgres 16 stores every attempt, one sheet row per event, and one alert per channel.
- Transient errors retry with a 100 ms then 250 ms backoff, up to 3 attempts. Permanent and unknown errors dead-letter immediately.
- Slack, Telegram, and a Google Apps Script sheet are used when configured. Empty settings store the same payloads locally.
- Alerts fire for a dead letter only. Warnings are stored and do not page.
- Repeating an event id returns the stored result and does not duplicate the sheet row or the alert.
- Windows 11 scripts: setup, start, stop, verify, connect n8n, import the workflow, and test both webhooks.

## Unreleased

Nothing yet. See the "Potential and next steps" section of the README.
