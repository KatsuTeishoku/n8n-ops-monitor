# Troubleshooting and FAQ

Windows 11 + Docker Desktop + the Project 1 self-hosted n8n stack.

## Windows startup

**`docker` is not recognized.** Start Docker Desktop and wait until the engine is running, then open a new PowerShell window.

**`start.ps1` says a positional parameter cannot be found.** Run the file. The scripts call `docker.exe` so PowerShell does not treat `-d` and `--build` as its own switches.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\start.ps1
```

**Port 8098 is already in use.** Change `APP_PORT` in `.env`, then `docker compose up -d`. Postgres is not published, so it does not compete with Project 1’s database.

**`ops-app` stays unhealthy.** `docker compose logs ops-app`. The usual cause is Postgres still starting. The app retries the schema for 30 seconds. `docker compose ps` should show `ops-postgres` healthy first.

**The password in the URL is rejected.** Keep `POSTGRES_PASSWORD` URL-safe (letters, digits, hyphen). The app builds `postgresql://ops:<password>@ops-postgres:5432/ops` from that value.

## n8n

**Webhook returns 404.** The workflow is imported but not published yet. Re-run `scripts\windows\import-workflow.ps1`. The test script retries a 404 five times.

**Webhook hangs, then fails.** n8n cannot reach `http://ops-app:8098`. Re-run `scripts\windows\connect-n8n.ps1`. Joining the network is lost if you recreate the n8n container.

**`publish:workflow` is not a command.** That n8n is older than 3.5.x. Upgrade the Project 1 image, or publish from the editor at `https://localhost:8443`.

**The switch sends every event down one output.** Open the execution. The Run node must return JSON with `status` and `state`. A non-JSON body means the app was down or the URL is wrong.

**n8n prints that Postgres 16 is outside the supported range.** That line is about n8n’s own database in Project 1. This project’s log database is a separate container and is healthy on Postgres 16.16.

## Alerts and the sheet

**Alerts say `destination: mock`.** `SLACK_WEBHOOK_URL` and `TELEGRAM_BOT_TOKEN` are empty. That is the verified default.

**The app rejects the Slack URL.** The host must be `hooks.slack.com`, the scheme `https`, and the path must start with `/services/`.

**The app rejects the sheet URL.** The host must be `script.google.com`. The row is still stored in Postgres with `destination: rejected`.

**A warning never reaches Slack.** That is the router. Info and warning are state `noted`. Error, critical, and job dead letters alert.

**I posted twice and expected two rows.** The event id is an idempotency key. The second call returns `replayed: true`. Use a new event id for a new failure.

## FAQ

**Does this need a paid plan?** No. n8n is the self-hosted image from Project 1. Postgres is the Alpine image already used there. Slack, Telegram, and Apps Script are free. With the tokens blank, the project still runs and records what it would have sent.

**Where is the database?** Docker volume `ops-monitor_ops_pg`, database `ops`, inside `ops-postgres`. `.\scripts\windows\stop.ps1 -Purge` deletes it.

**Can a public website post to this?** Only after you set `OPS_API_KEY`, set `ALLOW_RESET=0`, and put a real TLS reverse proxy in front. The published port is for localhost.

**Why does the demo form skip the n8n webhook?** It calls the same API the workflow calls, on port 8098, so the recording does not depend on the self-signed certificate. The webhook test is `scripts\windows\test-n8n-webhook.ps1`.

**The form is still the old layout.** The page is copied into the image. Run `.\scripts\windows\start.ps1` so Compose rebuilds `ops-app`, then reload `http://localhost:8098`.
