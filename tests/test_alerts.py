import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import alerts


class AlertTests(unittest.TestCase):
    def test_slack_host_is_fixed(self):
        self.assertTrue(alerts.slack_allowed("https://hooks.slack.com/services/example/path"))
        self.assertFalse(alerts.slack_allowed("http://hooks.slack.com/services/example/path"))
        self.assertFalse(alerts.slack_allowed("https://example.com/services/example/path"))
        self.assertFalse(alerts.slack_allowed("https://127.0.0.1/services/example/path"))

    def test_telegram_and_sheets_hosts(self):
        self.assertTrue(alerts.telegram_base_allowed("https://api.telegram.org"))
        self.assertFalse(alerts.telegram_base_allowed("http://api.telegram.org"))
        self.assertFalse(alerts.telegram_base_allowed("https://api.telegram.org.evil.com"))
        self.assertTrue(alerts.sheets_allowed("https://script.google.com/macros/s/abc/exec"))
        self.assertFalse(alerts.sheets_allowed("https://sheets.googleapis.com/v4/spreadsheets"))
        self.assertTrue(alerts.chat_id_allowed("-100123"))
        self.assertFalse(alerts.chat_id_allowed("not-a-chat"))
        self.assertFalse(alerts.token_allowed(""))

    def test_scrub_removes_a_bot_token_and_a_slack_path(self):
        raw = "failed calling https://api.telegram.org/bot123456:short-token/sendMessage and https://hooks.slack.com/services/demo/path/secretvalue"
        cleaned = alerts.scrub(raw)
        self.assertNotIn("short-token", cleaned)
        self.assertNotIn("secretvalue", cleaned)

    def test_empty_settings_use_the_mock_sink(self):
        os.environ.pop("SLACK_WEBHOOK_URL", None)
        os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        os.environ.pop("TELEGRAM_CHAT_ID", None)
        os.environ.pop("SHEETS_WEBHOOK_URL", None)
        delivered = alerts.deliver_alert("[DEAD] nightly-invoice ev-1 after 1 attempt(s): validation — payload failed schema check")
        self.assertEqual(delivered[0]["channel"], "mock")
        self.assertTrue(delivered[0]["posted"])
        sheet = alerts.deliver_sheet({"event_id": "ev-1"})
        self.assertEqual(sheet["destination"], "mock")
        self.assertTrue(sheet["ok"])


if __name__ == "__main__":
    unittest.main()
