# Security and secrets checklist

Version 1.0.0. Author: Jhaycee Anthony P. Acain.

This project stores job names, event ids, error classes, and short messages. Treat the messages as operational data that may mention customers. The default bind is `127.0.0.1`. Postgres has no published port. A fresh clone does not send alerts anywhere except the local database.

## Checklist before you use it

| Check | What good looks like |
|---|---|
| Bind address | `BIND_ADDR=127.0.0.1`. Do not publish 8098 on a public interface. |
| Postgres | No host port. It sits on `ops_internal_net` only. The password lives in `.env`. |
| Secrets file | `.env` exists only on the machine and is listed in `.gitignore`. |
| Slack webhook | `https://hooks.slack.com/services/...` only. Any other host is rejected. |
| Telegram | Token and chat id only in `.env`. The app calls `https://api.telegram.org` and no other base unless `TELEGRAM_API_BASE` is also that host. |
| Sheets | `https://script.google.com/...` only. A rejected URL still keeps the row in Postgres. |
| API key | Set `OPS_API_KEY` and send `X-API-Key` if anything other than this PC can reach port 8098. The workflow forwards the caller’s header. |
| Reset switch | `ALLOW_RESET=1` lets `POST /api/reset` wipe the log. Set it to `0` if the port is reachable beyond localhost. |
| n8n | Project 1 stack: Caddy TLS, n8n Postgres not published, `N8N_BLOCK_ENV_ACCESS_IN_NODE=true`. The workflow file contains no tokens. |
| Image | `ops-app` drops all capabilities, sets `no-new-privileges`, and runs as uid 10001. |
| Logs | The app does not log the Slack URL or the Telegram token. Errors returned to the caller are scrubbed. |
| Demo data | The sample jobs are fictional (`nightly-invoice`, `billing-hook`). Do not paste a production payload into the form on a shared machine. |

## What the workflow file is allowed to contain

`workflows/ops-monitor-n8n-workflow.json` may contain `http://ops-app:8098`. It must not contain a Slack service path or a Telegram bot token. `tests/test_workflow.py` checks that.

## If a token leaks

1. In Slack, regenerate the incoming webhook.
2. In Telegram, revoke the bot token with BotFather.
3. In Apps Script, deploy a new web app URL and disable the old one.
4. Replace the values in `.env` and run `docker compose up -d`.
5. If a token was committed, remove it from git history before any push and rotate it anyway. A later commit that deletes the line does not remove it from old commits.
