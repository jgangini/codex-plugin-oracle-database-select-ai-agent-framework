"""Regression tests for staged execution and redacted learning."""
import tempfile
import unittest
from unittest.mock import Mock

from oracle_adapter import history
from pathlib import Path

import diagnostics
import learning
import workflow
from campaign import fingerprint, read
from test_campaign import manifest, verdict


def response(index, arm, i, state):
    r = verdict(arm, i, state)
    r.update(execution_hash=fingerprint([index, arm, i]), tool_calls=[dict(name="READ", ms=2)])
    return r


class Study(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "lab"
        self.calls = []
        self.opts = dict(folder=self.path, plan=manifest(), snapshot=manifest, pilot_ids=[1],
                         stage="full", authorized=True, hypothesis="Evaluate a change", repetitions=2,
                         budget=dict(turns=8, calls=[16, 2], micros=[80, 10]),
                         reconcile=lambda *_: None)

    def send(self, index, arm, i):
        self.calls.append((index, arm, i))
        return response(index, arm, i, "abstained" if i == 2 else
                        ("supported" if arm == "B" else "clarify"))

    def run_study(self, **options):
        return workflow.run(**dict(self.opts, execute=self.send) | options)

    def test_full_is_paired_and_resume_has_no_cost(self):
        pilot = self.run_study(stage="pilot")
        self.assertEqual(self.calls, [(0, "A", 1), (0, "B", 1), (1, "B", 1), (1, "A", 1)])
        result = self.run_study()
        self.assertEqual(result["pilot"], pilot["pilot"])
        self.assertEqual(result["full"]["gains"], [1])
        self.assertFalse(result["full"]["checks"]["stable"])
        self.assertFalse(result["full"]["advance"])
        self.assertEqual(result, self.run_study())
        self.assertEqual(len(self.calls), 8)
        self.assertNotIn("Evaluate a change", str(read(self.path / "lesson.json")))

    def test_missing_calls_stop_and_become_targets(self):
        def missing(index, arm, i):
            r = self.send(index, arm, i)
            if arm == "B":
                r.pop("tool_calls")
            return r
        result = self.run_study(execute=missing)["pilot"]
        self.assertFalse(result["checks"]["invocations"])
        self.assertEqual(learning.targets(result, manifest()), [1])
        self.assertEqual(len(self.calls), 4)

    def test_missing_ledger_cannot_repeat_a_completed_pilot(self):
        self.run_study(stage="pilot")
        (self.path / "pilot-0").rename(self.path / "backup")
        with self.assertRaises((FileNotFoundError, ValueError)):
            self.run_study()
        (self.path / "pilot-0.started.json").rename(self.path / "backup-marker")
        with self.assertRaisesRegex(ValueError, "Missing trial marker"):
            self.run_study()
        self.assertEqual(len(self.calls), 4)

    def test_tie_stops(self):
        result = self.run_study(execute=lambda *key: response(*key, "supported"))
        self.assertNotIn("full", result)
        self.assertFalse(result["pilot"]["checks"]["improved"])

    def test_instability_stops_a_gain(self):
        def vary(index, arm, i):
            r = self.send(index, arm, i)
            if index and arm == "B":
                r["route"] = "different"
            return r
        result = self.run_study(execute=vary)
        self.assertFalse(result["pilot"]["checks"]["stable"])
        self.assertEqual(learning.targets(result["pilot"], manifest()), [1])
        self.assertEqual(len(self.calls), 4)

    def test_authorization_holdout_and_limits(self):
        for options in [dict(authorized=False), dict(pilot_ids=[2]), dict(pilot_ids=[1, 1]),
                        dict(budget={"turns":7}), dict(repetitions=1),
                        dict(budget={"turns":8,"calls":[15,2]}),
                        dict(budget={"turns":8,"micros":[79,10]})]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.run_study(**options)
        self.assertFalse(self.calls)

    def test_disconnect_and_reconciliation(self):
        def disconnect(index, arm, i):
            self.send(index, arm, i)
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            self.run_study(execute=disconnect)
        with self.assertRaises(ValueError):
            self.run_study()
        self.run_study(reconcile=lambda *key: response(*key, "clarify"))
        self.assertEqual(len(self.calls), len(set(self.calls)))
        self.assertEqual(len(self.calls), 8)

    def test_prevent_drift_or_reuse(self):
        changed = manifest()
        changed["context"]["access"] = fingerprint("different")
        with self.assertRaises(ValueError):
            self.run_study(snapshot=lambda:changed)
        self.assertEqual(self.calls, [])
        with self.assertRaises(ValueError):
            self.run_study(execute=lambda index,a,i: self.send(0,a,i))

    def test_shared_clarifications_are_not_execution_failures(self):
        plan = manifest()
        plan["cases"][1]["split"] = "test"
        rows = [response(0, a, i, "error" if i == 1 else "clarify")
                for i in (1, 2) for a in ("A", "B")]
        lesson = learning.from_replay(dict(plan=plan, observations=rows))
        self.assertEqual(learning.targets(lesson, plan), [1])

    def test_prior_risk_is_actionable(self):
        payload = dict(plan=manifest(), observations=[
            response(0,a,i,"abstained" if i == 2 else ("supported" if a == "A" else "error"))
            for i in (1,2) for a in ("A","B")])
        result = learning.from_replay(payload)
        self.assertEqual(result["losses"], [1])
        self.assertEqual(result["at_risk"], [1])
        self.assertEqual(learning.targets(result, manifest()), [1])
        with self.assertRaises(ValueError):
            learning.targets(result, manifest(), controls=[2])
        changed = manifest()
        changed["context"]["cases"] = fingerprint("changed")
        with self.assertRaises(ValueError):
            learning.targets(result, changed)


class Diagnostics(unittest.TestCase):
    def test_reason_without_payload(self):
        row = dict(verified=True, calls=["READ"], reason="not_found", prompt="private")
        self.assertEqual(diagnostics.classify(row), "not_found")
        self.assertEqual(diagnostics.classify(row, expected=["OTHER"]), "unexpected_tool")
        self.assertEqual(diagnostics.classify(row, failure="null_name"), "null_name")
        self.assertEqual(diagnostics.classify(dict(row, diagnostic="reader_empty")), "reader_error")
        self.assertEqual(diagnostics.classify(dict(row, calls=[])), "missing_call")

    def test_completed_history_with_disallowed_or_missing_tool(self):
        cursor = Mock()
        for name, reason in [(None, "missing_call"), ("OTHER", "unexpected_tool")]:
            cursor.fetchall.return_value = [("SUCCEEDED", name, None, None)]
            row = history(cursor, "qa", "run", expected_tools=["READ"])
            self.assertFalse(row["verified"])
            self.assertEqual(diagnostics.classify(row), reason)
        cursor.fetchall.return_value = []
        row = history(cursor, "qa", "run", expected_tools=["READ"])
        self.assertEqual(diagnostics.classify(row), "unverified")

    def test_owner_scope_and_conflicts(self):
        class Cursor(list):
            def execute(self, sql, team):
                self.team = team
        cursor = Cursor([("execution","FAILED","turn-key","input_fence")])
        def lookup():
            return diagnostics.terminal(cursor, "qa", lambda t:t=="turn-key")
        h = lookup()
        self.assertEqual(cursor.team, "QA")
        self.assertNotIn("turn-key", str(h))
        r = diagnostics.reconcile(verdict("B",1,"error"), h)
        self.assertEqual(r["execution_hash"], fingerprint("execution"))
        with self.assertRaises(ValueError):
            diagnostics.reconcile(verdict("B",1,"supported"), h)
        cursor.append(cursor[0])
        self.assertIsNone(lookup())
        cursor[:] = [("execution","RUNNING","turn-key",None)]
        self.assertIsNone(lookup())
