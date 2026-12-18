const path = require("path");
const PptxGenJS = require("pptxgenjs");

const ROOT = path.join(__dirname, "..");
const OUT = path.join(ROOT, "docs", "Error-Handling-Monitoring-Deck.pptx");
const WF = path.join(ROOT, "docs", "diagrams", "ops-monitor-workflow.png");
const ARCH = path.join(ROOT, "docs", "diagrams", "windows11-architecture.png");

const pres = new PptxGenJS();
pres.defineLayout({ name: "DECK", width: 10, height: 5.625 });
pres.layout = "DECK";
pres.title = "Error Handling and Monitoring";
pres.author = "Jhaycee Anthony P. Acain";
pres.subject = "Project 6 — retries, Postgres log, Slack or Telegram";
pres.company = "Jhaycee Anthony P. Acain";

function slide() {
  const s = pres.addSlide();
  s.background = { color: "FFFFFF" };
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 0.08, h: 5.625, fill: { color: "111111" } });
  return s;
}
function title(s, text) {
  s.addText(text, { x: 0.32, y: 0.18, w: 9.4, h: 0.42, fontFace: "Calibri Light", fontSize: 26, color: "111111", margin: 0, isTextBox: true });
}
function footer(s, n) {
  s.addText("Error Handling  ·  v1.0.0  ·  Jhaycee Anthony P. Acain", { x: 0.32, y: 5.28, w: 7.6, h: 0.22, fontFace: "Calibri", fontSize: 11, color: "555555", margin: 0, isTextBox: true });
  s.addText(String(n), { x: 8.6, y: 5.28, w: 1.05, h: 0.22, fontFace: "Calibri", fontSize: 11, color: "555555", align: "right", margin: 0, isTextBox: true });
}
function headerCell(text) {
  return { text, options: { fill: { color: "111111" }, color: "FFFFFF", bold: true } };
}

{
  const s = slide();
  s.addText("PROJECT 6  ·  VERSION 1.0.0", { x: 0.4, y: 0.85, w: 9, h: 0.28, fontFace: "Calibri", fontSize: 12, color: "555555", margin: 0, isTextBox: true });
  s.addText("Error Handling\nand Monitoring", { x: 0.4, y: 1.2, w: 9, h: 1.35, fontFace: "Calibri Light", fontSize: 36, color: "111111", margin: 0, isTextBox: true });
  s.addText("Retry  →  Postgres log  →  sheet row  →  Slack or Telegram\nWindows 11  ·  Docker  ·  self-hosted n8n  ·  $0", { x: 0.4, y: 2.7, w: 9, h: 0.6, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  s.addText("16/16", { x: 0.4, y: 3.7, w: 2.4, h: 0.4, fontFace: "Calibri", fontSize: 26, bold: true, color: "111111", margin: 0, isTextBox: true });
  s.addText("HTTP checks", { x: 0.4, y: 4.12, w: 2.4, h: 0.24, fontFace: "Calibri", fontSize: 12, color: "555555", margin: 0, isTextBox: true });
  s.addText("7/7", { x: 3.2, y: 3.7, w: 2.2, h: 0.4, fontFace: "Calibri", fontSize: 26, bold: true, color: "111111", margin: 0, isTextBox: true });
  s.addText("n8n webhooks", { x: 3.2, y: 4.12, w: 2.2, h: 0.24, fontFace: "Calibri", fontSize: 12, color: "555555", margin: 0, isTextBox: true });
  s.addText("31 ms", { x: 6.0, y: 3.7, w: 2.6, h: 0.4, fontFace: "Calibri", fontSize: 26, bold: true, color: "111111", margin: 0, isTextBox: true });
  s.addText("success path", { x: 6.0, y: 4.12, w: 2.6, h: 0.24, fontFace: "Calibri", fontSize: 12, color: "555555", margin: 0, isTextBox: true });
  footer(s, 1);
}
{
  const s = slide();
  title(s, "What the workflow does");
  s.addText("A job posts to n8n. The app tries it up to three times and writes every attempt to Postgres. Success is a sheet row and no alert. A dead letter is a sheet row plus Slack or Telegram. A warning is stored and stays quiet.", { x: 0.32, y: 0.72, w: 9.3, h: 0.85, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  const rows = [
    [headerCell("Step"), headerCell("What happens")],
    ["1  Webhook", "POST /webhook/ops-job or /webhook/ops-error"],
    ["2  Attempt", "Transient errors wait 100 ms, then 250 ms"],
    ["3  Postgres", "One row per attempt, before the sheet node"],
    ["4  Alert", "Dead letter only. Warnings do not page"],
  ];
  s.addTable(rows, { x: 0.32, y: 1.7, w: 9.3, h: 3.2, colW: [2.4, 6.9], fontFace: "Calibri", fontSize: 14, color: "111111", border: [{ pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }], valign: "middle" });
  footer(s, 2);
}
{
  const s = slide();
  title(s, "Where it runs");
  s.addImage({ path: ARCH, x: 1.05, y: 0.72, w: 7.82, h: 4.4 });
  footer(s, 3);
}
{
  const s = slide();
  title(s, "n8n route");
  s.addImage({ path: WF, x: 1.28, y: 0.68, w: 7.35, h: 4.5 });
  footer(s, 4);
}
{
  const s = slide();
  title(s, "The retry rules");
  const rows = [
    [headerCell("Case"), headerCell("Attempts"), headerCell("Alert")],
    ["Success", "1, succeeded", "No"],
    ["Transient timeout", "3, then succeeded", "No"],
    ["Permanent validation", "1, dead letter", "Yes"],
    ["Rate limit, three times", "3, then dead letter", "Yes"],
    ["Warning or info", "1, noted", "No"],
    ["Same event id again", "Stored result", "Not duplicated"],
  ];
  s.addTable(rows, { x: 0.32, y: 0.75, w: 9.3, h: 4.2, colW: [3.3, 3.4, 2.6], fontFace: "Calibri", fontSize: 13, color: "111111", border: [{ pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }], valign: "middle" });
  footer(s, 5);
}
{
  const s = slide();
  title(s, "Measured on this PC");
  const rows = [
    [headerCell("Check"), headerCell("Result")],
    ["Unit tests in the container", "10/10"],
    ["HTTP suite", "16/16"],
    ["n8n webhooks via Caddy", "7/7"],
    ["Security scan", "10/10"],
    ["Success path", "31.11 ms, no alert"],
    ["Transient, then success", "383.52 ms, backoff 100 + 250"],
    ["Permanent dead letter", "43.21 ms, mock alert"],
    ["n8n dead letter", "501.5 ms, alert posted"],
  ];
  s.addTable(rows, { x: 0.32, y: 0.7, w: 9.3, h: 4.35, colW: [4.3, 5.0], fontFace: "Calibri", fontSize: 13, color: "111111", border: [{ pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }], valign: "middle" });
  footer(s, 6);
}
{
  const s = slide();
  title(s, "How to read the numbers");
  s.addText("The 350 ms inside 383.52 ms and 404.4 ms is the published wait, not database time. Success at 31.11 ms and a permanent failure at 43.21 ms did not wait.", { x: 0.32, y: 0.75, w: 9.3, h: 0.85, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  s.addText("Replaying an event id returned the stored result. The sheet action was existing and the alert was replayed. The log stayed at 10 attempts, 6 sheet rows, and 3 posted alerts after the HTTP suite.", { x: 0.32, y: 1.7, w: 9.3, h: 0.9, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  s.addText("n8n’s first webhook was 1,216.5 ms while the new path registered. Later calls were 250–502 ms, plus the backoff on the transient job. Slack, Telegram, and Sheets were not called. The verified sink is Postgres.", { x: 0.32, y: 2.75, w: 9.3, h: 0.95, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  footer(s, 7);
}
{
  const s = slide();
  title(s, "Practical use");
  s.addText("nightly-invoice, scenario ok. One row. The channel stays quiet. 31.11 ms.", { x: 0.32, y: 0.8, w: 9.3, h: 0.55, fontFace: "Calibri", fontSize: 16, color: "111111", margin: 0, isTextBox: true });
  s.addText("webhook-replay times out twice, then succeeds. Three attempts. No alert. 383.52 ms.", { x: 0.32, y: 1.5, w: 9.3, h: 0.55, fontFace: "Calibri", fontSize: 16, color: "111111", margin: 0, isTextBox: true });
  s.addText("bad-payload fails schema. Dead letter on attempt 1. Alert. 43.21 ms.", { x: 0.32, y: 2.2, w: 9.3, h: 0.55, fontFace: "Calibri", fontSize: 16, color: "111111", margin: 0, isTextBox: true });
  s.addText("billing-hook posts a critical error. One row, no retry, alert. A disk warning is stored as noted and does not page.", { x: 0.32, y: 2.9, w: 9.3, h: 0.7, fontFace: "Calibri", fontSize: 16, color: "111111", margin: 0, isTextBox: true });
  footer(s, 8);
}
{
  const s = slide();
  title(s, "Pros and limits");
  s.addText("Pros", { x: 0.32, y: 0.72, w: 4.4, h: 0.3, fontFace: "Calibri", fontSize: 16, bold: true, color: "111111", margin: 0, isTextBox: true });
  s.addText("Limits", { x: 5.1, y: 0.72, w: 4.4, h: 0.3, fontFace: "Calibri", fontSize: 16, bold: true, color: "111111", margin: 0, isTextBox: true });
  s.addText([
    { text: "Every attempt is a queryable row.", options: { bullet: true, breakLine: true } },
    { text: "Transient errors retry. Unknown errors do not.", options: { bullet: true, breakLine: true } },
    { text: "The channel is paged on a dead letter only.", options: { bullet: true, breakLine: true } },
    { text: "A repeated event id does not double the alert.", options: { bullet: true } },
  ], { x: 0.32, y: 1.15, w: 4.5, h: 2.6, fontFace: "Calibri", fontSize: 14, color: "333333", paraSpaceAfter: 8, margin: 0, isTextBox: true });
  s.addText([
    { text: "The backoff runs inside the HTTP request.", options: { bullet: true, breakLine: true } },
    { text: "Live Slack, Telegram, and Sheets were not called.", options: { bullet: true, breakLine: true } },
    { text: "One sheet row per event, not a full spreadsheet.", options: { bullet: true, breakLine: true } },
    { text: "No quiet hours and no paging rotation.", options: { bullet: true } },
  ], { x: 5.1, y: 1.15, w: 4.5, h: 2.8, fontFace: "Calibri", fontSize: 14, color: "333333", paraSpaceAfter: 8, margin: 0, isTextBox: true });
  footer(s, 9);
}
{
  const s = slide();
  title(s, "Hardware and cost");
  const rows = [
    [headerCell(""), headerCell("This run")],
    ["App RAM", "41.4 MiB of a 256 MiB cap"],
    ["Postgres RAM", "32.3 MiB of a 256 MiB cap"],
    ["n8n RAM", "404 MiB, beside this stack"],
    ["Disk", "App image 211 MB. Postgres image 415 MB"],
    ["Software", "$0. Electricity only"],
  ];
  s.addTable(rows, { x: 0.32, y: 0.8, w: 9.3, h: 3.8, colW: [2.6, 6.7], fontFace: "Calibri", fontSize: 15, color: "111111", border: [{ pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }, { pt: 0.5, color: "111111" }], valign: "middle" });
  footer(s, 10);
}
{
  const s = slide();
  title(s, "Start it on Windows 11");
  s.addText("Docker Desktop running. Project 1 n8n already up at https://localhost:8443.", { x: 0.32, y: 0.72, w: 9.3, h: 0.35, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  const lines = [
    ["setup.ps1", "copies .env.example once"],
    ["start.ps1", "builds and waits until ops-app is healthy"],
    ["verify.ps1", "10 unit tests and 16 HTTP checks"],
    ["connect-n8n.ps1", "joins n8n to the ops network"],
    ["import-workflow.ps1", "imports and publishes opsmon000000001"],
    ["test-n8n-webhook.ps1", "7 webhook checks"],
  ];
  lines.forEach((pair, i) => {
    const y = 1.2 + i * 0.58;
    s.addText(pair[0], { x: 0.32, y: y, w: 3.3, h: 0.4, fontFace: "Calibri", fontSize: 15, bold: true, color: "111111", margin: 0, isTextBox: true });
    s.addText(pair[1], { x: 3.7, y: y, w: 5.8, h: 0.4, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  });
  footer(s, 11);
}
{
  const s = slide();
  title(s, "Secrets and what is next");
  s.addText("Bind 127.0.0.1. Postgres has no host port. .env is gitignored. Slack only at hooks.slack.com. Telegram only at api.telegram.org. Sheets only at script.google.com.", { x: 0.32, y: 0.72, w: 9.3, h: 0.7, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  s.addText("Next, still on the free tier: a Wait node for a long backoff, this workflow as the error handler for the other projects, a 30-day retention job, and one real Slack or Telegram send.", { x: 0.32, y: 1.55, w: 9.3, h: 0.8, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  s.addText("A paid error-tracking service is not the next step. The log this project needed fits in the Postgres instance already on the machine.", { x: 0.32, y: 2.5, w: 9.3, h: 0.7, fontFace: "Calibri", fontSize: 15, color: "333333", margin: 0, isTextBox: true });
  footer(s, 12);
}

pres.writeFile({ fileName: OUT }).then(() => console.log(OUT));
