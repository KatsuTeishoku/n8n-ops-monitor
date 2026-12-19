# Error Handling and Monitoring

Version 1.0.1 · Jhaycee Anthony P. Acain

A self-hosted n8n workflow that runs a job, retries the failures that are worth retrying, and writes every attempt to Postgres. A dead letter is appended to a sheet outbox and sent to Slack or Telegram. A warning is stored and stays quiet. Software cost is **$0**. With the tokens left blank, the same alert text and the same sheet row are stored in Postgres.

Demo: [`demo/demo.mp4`](demo/demo.mp4) and [`demo/demo.gif`](demo/demo.gif).

Formal notes: [`docs/Error-Handling-Monitoring.pdf`](docs/Error-Handling-Monitoring.pdf). Deck: [`docs/Error-Handling-Monitoring-Deck.pptx`](docs/Error-Handling-Monitoring-Deck.pptx) and [`docs/Error-Handling-Monitoring-Deck.pdf`](docs/Error-Handling-Monitoring-Deck.pdf).

## Results (measured on this PC, 15 December 2026)

| Check | Result |
|---|---|
| Unit tests inside the container | **10/10** |
| HTTP suite | **16/16** |
| n8n webhooks through Caddy | **7/7** |
| Security scan of the repo | **10/10** |
| Success path, app | **31.11 ms**, 1 attempt, no alert |
| Transient path, app | **383.52 ms**, attempts retrying → retrying → succeeded, backoff 100 ms then 250 ms, no alert |
| Permanent dead letter, app | **43.21 ms**, 1 attempt, mock alert |
| Retries exhausted, app | **404.4 ms**, 3 attempts, then a mock alert |
| Critical ingest, app | **47.85 ms**, 1 row, mock alert |
| Warning ingest, app | **31.87 ms**, state `noted`, no alert |
| n8n success (first call) | HTTP 200 in **1,216.5 ms**, sheet `created` |
| n8n transient | HTTP 200 in **1,436.1 ms**, 3 attempts stored |
| n8n dead letter | HTTP 200 in **501.5 ms**, alert posted |
| n8n replay of that dead letter | sheet `existing`, alert `replayed` |
| n8n invalid job | HTTP **422** in **312.1 ms** |
| n8n critical ingest | HTTP 200 in **398.2 ms**, alert posted |
| n8n warning | HTTP 200 in **250.4 ms**, alert skipped |

After the HTTP suite the log held **10** attempts: 2 succeeded, 4 retrying, 3 dead, 1 noted. **6** sheet rows. **3** alerts posted. Replaying an event did not add a row.

### What those numbers mean

The 350 ms inside the transient and exhausted timings is the published backoff (100 ms + 250 ms), not database time. The success path at 31.11 ms and the permanent failure at 43.21 ms did not wait. A second post of the same event id returned the stored result and left the sheet row and the alert alone.

n8n’s first webhook was slower (1,216.5 ms) because that call also registered the new workflow path. Later calls were 250–502 ms, plus the backoff on the transient job. The invalid body came back as HTTP 422 from the webhook and stayed HTTP 200 with `status: invalid` on `/api/jobs/run`, which is what the Switch node reads. A body over 20,000 bytes was rejected with HTTP 413.

Live Slack, Telegram, and Google Sheets were not called. Health reported `sheet: mock`, `slack: mock`, and `telegram: mock`. The verified path stores the sheet row and the alert text in Postgres.

## How it works

```text
POST /webhook/ops-job
    -> POST ops-app /api/jobs/run
         attempt 1..3, Postgres row each time
         transient errors wait 100 ms, then 250 ms
         permanent errors stop on attempt 1
    -> Switch
         succeeded -> sheet row -> HTTP 200, no alert
         dead      -> sheet row -> Slack/Telegram (or the local sink) -> HTTP 200
         invalid   -> HTTP 422

POST /webhook/ops-error
    -> POST ops-app /api/errors     (one row, no retry)
    -> Switch
         noted (info, warning) -> sheet row, no alert
         dead  (error, critical) -> sheet row + alert
```

The workflow file contains no tokens. Slack is accepted only at `https://hooks.slack.com/services/...`. Telegram is called only at `https://api.telegram.org`. A sheet webhook is accepted only at `https://script.google.com`. Any other host is rejected and the row still stays in Postgres.

### Rules

| Situation | What happens |
|---|---|
| `scenario: ok` | One attempt, `succeeded`, no alert |
| `scenario: transient` | Timeout, wait 100 ms, timeout, wait 250 ms, then success. No alert |
| `scenario: permanent` | Validation error. Dead letter on attempt 1. Alert |
| `scenario: exhausted` | Rate limit three times. Dead letter. Alert |
| Unknown error class | Treated as permanent, so a new failure cannot retry forever |
| Ingest `info` or `warning` | One row, state `noted`, no alert |
| Ingest `error` or `critical` | One row, state `dead`, alert. The caller already failed, so this path does not retry |
| Same `event_id` again | The stored result is returned. Sheet and alert are not duplicated |
| Same `event_id` on the other endpoint | Rejected. A job id cannot be reused as an ingest id |

## Practical use

Point a cron job, a form, or another n8n workflow at `https://localhost:8443/webhook/ops-job`. A clean invoice run (`nightly-invoice`, scenario `ok`) is one Postgres row and a sheet line, and the channel stays quiet. A webhook that times out twice and then succeeds (`webhook-replay`) shows three attempts and still does not page anyone. A payload that fails schema (`bad-payload`) is a dead letter on the first attempt and does page. A vendor that keeps returning rate limit (`vendor-sync`) spends the two waits and then pages.

Other systems that already know they failed post to `https://localhost:8443/webhook/ops-error`. A critical billing failure is logged and alerted. A disk warning is logged and is not alerted.

The demo form at `http://localhost:8096` is the qualifier from Project 5. This project’s form is `http://localhost:8098`. It calls the same API the workflow calls, including the sheet and alert steps, so a click does not depend on the self-signed certificate. The header switches light and dark. That choice is saved in the browser.

## Prerequisites (install these first)

| Item | Used here | Why |
|---|---|---|
| Windows 11 64-bit | this PC | Docker Desktop’s WSL2 backend |
| Docker Desktop, engine running | Compose v2 | Builds `ops-app` and runs Postgres 16 |
| Project 1 self-hosted n8n | n8n **3.5.8**, Postgres 16, Caddy, `https://localhost:8443` | Hosts the two webhooks |
| PowerShell 5.1 or 7 | Windows PowerShell | `scripts\windows\*.ps1` |
| Disk | App image **211 MB**, Postgres image **415 MB** | First `start.ps1` builds the app. The Postgres image is the one Project 1 already pulled |
| Optional | Slack incoming webhook, Telegram bot token and chat id, Google Apps Script web app | Live chat and a real sheet. Not required to verify |
| Not required | A paid n8n plan, a paid database, a paid Slack or Telegram plan | |

Python on the host is not required to run or verify the stack. The unit tests run inside the container.

## Start it on Windows 11

From this folder, with Docker Desktop already running and the Project 1 stack up. Command Prompt: `startOpsMonitor.cmd` starts the stack and `stopOpsMonitor.cmd` stops it. The Postgres data stays. PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\start.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\verify.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\connect-n8n.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\import-workflow.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\test-n8n-webhook.ps1
```

`setup.ps1` copies `.env.example` to `.env` once. It does not overwrite an existing `.env`.

`start.ps1` waits until `ops-app` is healthy. Postgres is not published to the host. The app reaches it on the internal Docker network.

Open the form: `http://localhost:8098`

Stop, keep data: `.\scripts\windows\stop.ps1`
Remove containers: `.\scripts\windows\stop.ps1 -Down`
Delete the database volume: `.\scripts\windows\stop.ps1 -Purge`

### Call the webhook yourself

```powershell
curl.exe -k -X POST https://localhost:8443/webhook/ops-job -H "Content-Type: application/json" -d "{\"event_id\":\"demo-ok-1\",\"job_name\":\"nightly-invoice\",\"scenario\":\"ok\",\"source\":\"curl\"}"
```

## Turn on real Slack, Telegram, or Sheets

1. Slack: create an incoming webhook in a free workspace. Set `SLACK_WEBHOOK_URL` to the `https://hooks.slack.com/services/...` URL. Any other host is rejected.
2. Telegram: create a bot with BotFather and a chat id. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. The app calls only `https://api.telegram.org`.
3. Google Sheets: an Apps Script web app that accepts a JSON row, deployed as anyone-with-the-link, on `https://script.google.com/...`. Set `SHEETS_WEBHOOK_URL`. The same row is always stored in Postgres, including when the webhook is blank or the POST fails.
4. `docker compose up -d` so the app reloads `.env`.

When more than one chat destination is set, both are called. The verified run had neither, so each dead letter produced one `mock` alert row.

## Hardware and cost

| | Minimum | Recommended | Measured on this run |
|---|---|---|---|
| RAM | 4 GB for this stack beside Project 1 | 8 GB | `ops-app` **41.4 MiB** / 256 MiB; `ops-postgres` **32.3 MiB** / 256 MiB; n8n **404 MiB**; n8n Postgres **38.3 MiB**; Caddy **41.4 MiB** |
| CPU | 2 cores | 4 cores | Success route 31 ms. A full retry costs the 350 ms backoff |
| Disk | 2 GB free | 5 GB free | App image **211 MB**. Postgres image **415 MB** (already on this PC from Project 1) |
| GPU | none | none | This project does not load a model |
| Monthly software | **$0** | **$0** | Postgres, self-hosted n8n, Slack free webhook, Telegram bot, Apps Script. Electricity only |

## Pros

- Failures, retries, and the final state are rows you can query, not lines in a container log.
- Transient errors are retried. Permanent errors and unknown error classes are not.
- The channel is paged on a dead letter, not on every retry.
- Posting the same event id twice does not double the sheet row or the alert.
- Warnings are stored and stay quiet.
- It runs on the Project 1 stack, on Windows 11, with no paid API.

## Cons and limitations

- The backoff is applied inside the HTTP request. 100 ms and 250 ms are short on purpose. A retry that should wait minutes belongs on an n8n Wait node, not inside this request.
- n8n also retries the HTTP call itself twice if the connection fails (`retryOnFail`, `maxTries: 2`). That is a transport retry. The job retry is the 3-attempt policy. They are different layers.
- Live Slack, Telegram, and Google Sheets were not called in this run. The verified path is the Postgres sink plus the payload builder.
- The sheet outbox is one row per event, not a full spreadsheet product. A live Apps Script webhook receives that same JSON object.
- There is no paging rotation and no quiet hours. One dead letter, one alert.
- Postgres is the Project 1 major version (16). n8n 3.5.8 prints a compatibility note about Postgres 16 for its own database. This project’s log database is separate and is not published.

## Security

See [SECURITY.md](SECURITY.md). Short version: the app binds to `127.0.0.1`, Postgres has no host port, `.env` is gitignored, and the workflow JSON has no tokens.

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Version

1.0.1 — see [CHANGELOG.md](CHANGELOG.md). The timings in this file are from the 1.0.0 run on 15 December 2026. The form theme does not change them.

## Potential and next steps

1. Move a long backoff onto an n8n Wait node so a 15-minute retry does not hold an execution open.
2. Register this workflow as the error workflow for the other projects, so an uncaught n8n failure lands in the same Postgres log.
3. A retention job that deletes attempts older than 30 days.
4. Quiet hours, or a second channel that only receives `critical`.
5. Paste a real Slack webhook or Telegram chat and run one dead-letter event against it. The host checks stay the same.

Not next: a paid error-tracking SaaS. The log this project needed fits in the Postgres instance that is already on the machine.
