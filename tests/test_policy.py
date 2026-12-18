import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import policy


class PolicyTests(unittest.TestCase):
    def test_plans_match_the_published_rules(self):
        ok = policy.plan("ok")
        self.assertEqual([(s["attempt"], s["state"], s["backoff_ms"]) for s in ok], [(1, "succeeded", 0)])
        transient = policy.plan("transient")
        self.assertEqual(
            [(s["attempt"], s["error_class"], s["state"], s["backoff_ms"]) for s in transient],
            [(1, "timeout", "retrying", 100), (2, "timeout", "retrying", 250), (3, None, "succeeded", 0)],
        )
        permanent = policy.plan("permanent")
        self.assertEqual(permanent[0]["state"], "dead")
        self.assertEqual(permanent[0]["alert"], True)
        self.assertEqual(len(permanent), 1)
        exhausted = policy.plan("exhausted")
        self.assertEqual([s["state"] for s in exhausted], ["retrying", "retrying", "dead"])
        self.assertTrue(exhausted[-1]["alert"])

    def test_unknown_error_does_not_retry(self):
        decision = policy.decide(1, "something-new")
        self.assertEqual(decision["state"], "dead")
        self.assertFalse(decision["retry"])

    def test_third_transient_is_dead(self):
        decision = policy.decide(3, "timeout")
        self.assertEqual(decision["state"], "dead")

    def test_ingest_alerts_only_for_error_and_critical(self):
        self.assertFalse(policy.ingest_decision("info")["alert"])
        self.assertEqual(policy.ingest_decision("warning")["state"], "noted")
        self.assertTrue(policy.ingest_decision("error")["alert"])
        self.assertEqual(policy.ingest_decision("critical")["state"], "dead")

    def test_validation(self):
        good, errors = policy.validate_job({"event_id": "job-1", "job_name": "nightly invoice", "scenario": "OK"})
        self.assertEqual(errors, [])
        self.assertEqual(good["scenario"], "ok")
        _none, bad = policy.validate_job({"event_id": "has space", "job_name": "x", "scenario": "ok"})
        self.assertTrue(bad)
        noted, errors = policy.validate_error({
            "event_id": "err-1", "job_name": "billing-hook", "severity": "warning", "message": "disk at 80 percent",
        })
        self.assertEqual(errors, [])
        self.assertEqual(noted["severity"], "warning")
        _none, bad = policy.validate_error({"event_id": "err-1", "job_name": "billing-hook", "severity": "critical", "message": ""})
        self.assertTrue(bad)


if __name__ == "__main__":
    unittest.main()
