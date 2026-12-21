"""Regression tests for staged execution and redacted learning."""
import tempfile
import unittest
from pathlib import Path

import experience
import learning
import workflow
from campaign import fingerprint, read
from trial_fixtures import manifest, response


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


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls = []
        self.options = dict(folder=self.root/"experiment", plan=manifest(), snapshot=manifest,
                            execute=self.send, reconcile=lambda *_: None, pilot_ids=[1],
                            stage="full", repetitions=2, budget=dict(turns=8),
                            hypothesis="private text", authorized=True, objective="latency",
                            archive=self.root/"archive", stop_on_regression=True)

    def send(self, index, arm, case):
        self.calls.append((index, arm, case))
        r = response(index, arm, case, "abstained" if case == 2 else "supported")
        r["ms"] = 3 if arm == "B" else 6
        return r

    def test_equal_accuracy_latency_win_and_private_idempotent_archive(self):
        first = workflow.run(**self.options)
        self.assertEqual(first, workflow.run(**self.options))
        self.assertTrue(first["pilot"]["advance"])
        self.assertEqual(len(self.calls), 8)
        records = experience.history(self.options["archive"], manifest()["context"])
        self.assertEqual(len(records), 2)
        self.assertEqual({r["stage"]: r["passed"] for r in records}, {"pilot": True, "full": False})
        self.assertEqual(learning.representative(first["pilot"], manifest()), [1])
        self.assertNotIn("private text", str(records))
        self.assertNotIn("READ", str(records))
        self.assertFalse(experience.history(self.options["archive"], {}))
        with self.assertRaises(ValueError):
            workflow.run(**dict(self.options, objective="accuracy"))

    def test_stop_before_holdout_and_never_repeat(self):
        def regress(j, a, i):
            r = self.send(j, a, i)
            if j == 2 and a == "B":
                r["state"] = "error"
            return r
        opts = dict(self.options, execute=regress)
        result = workflow.run(**opts)
        self.assertEqual(result["remaining_pairs"], 1)
        self.assertIn("stopped", result)
        self.assertNotIn("full", result)
        self.assertEqual(result, workflow.run(**opts))
        self.assertEqual(len(self.calls), 6)
        self.assertFalse(any(i == 2 for _, _, i in self.calls))

    def test_fast_failures_do_not_pass(self):
        def fail(j, arm, i):
            r = self.send(j, arm, i)
            if arm == "B" and j:
                r.update(state="unverified", ms=None, verified=False)
            return r
        result = workflow.run(**dict(self.options, execute=fail))
        self.assertFalse(result["pilot"]["checks"]["complete_pairs"])
        self.assertNotIn("full", result)

    def test_sampling_excludes_holdout(self):
        labels = manifest()
        labels["cases"].append(dict(labels["cases"][0], id=3))
        labels["max_turns"] = 6
        trial = {(a,i):self.send(0,a,i) for i in (1,2,3) for a in "AB"}
        trial["B",3]["state"] = "review"
        report = learning.summarize(labels, [trial])
        self.assertEqual(learning.representative(report,labels), [1,3])
