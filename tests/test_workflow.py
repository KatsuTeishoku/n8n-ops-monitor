import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WF = os.path.join(ROOT, "workflows", "ops-monitor-n8n-workflow.json")


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(WF, encoding="utf-8") as handle:
            cls.wf = json.load(handle)

    def test_graph_is_closed_and_has_no_secrets(self):
        names = [node["name"] for node in self.wf["nodes"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(self.wf["id"], "opsmon000000001")
        paths = {node["parameters"]["path"] for node in self.wf["nodes"] if node["type"].endswith("webhook")}
        self.assertEqual(paths, {"ops-job", "ops-error"})
        incoming = set()
        for source, spec in self.wf["connections"].items():
            self.assertIn(source, names)
            for output in spec["main"]:
                for link in output:
                    self.assertIn(link["node"], names)
                    incoming.add(link["node"])
        for name in names:
            if name.startswith("Webhook"):
                continue
            self.assertIn(name, incoming)
        blob = json.dumps(self.wf)
        self.assertNotIn("hooks.slack.com/services/", blob)
        self.assertNotIn("api.telegram.org/bot", blob)
        self.assertNotIn("ops-local-dev", blob)
        self.assertIn("http://ops-app:8098/api/jobs/run", blob)
        self.assertIn("http://ops-app:8098/api/errors", blob)
        self.assertEqual(self.wf["connections"]["HTTP: Sheet (succeeded)"]["main"][0][0]["node"], "Respond: Succeeded")
        self.assertEqual(self.wf["connections"]["HTTP: Sheet (dead)"]["main"][0][0]["node"], "HTTP: Alert (dead)")
        self.assertEqual(self.wf["connections"]["HTTP: Sheet (noted)"]["main"][0][0]["node"], "Respond: Noted")
        self.assertEqual(self.wf["connections"]["HTTP: Sheet (ingested)"]["main"][0][0]["node"], "HTTP: Alert (ingested)")
        run = next(node for node in self.wf["nodes"] if node["name"] == "HTTP: Run job")
        self.assertTrue(run["retryOnFail"])
        self.assertEqual(run["maxTries"], 2)


if __name__ == "__main__":
    unittest.main()
