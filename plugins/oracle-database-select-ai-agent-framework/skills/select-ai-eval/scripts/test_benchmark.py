"""No external services. Model isolation, latency policy, archives and early stop."""
from pathlib import Path
import tempfile
import unittest

import benchmark
import experience
import learning
import workflow
from campaign import fingerprint, validate
from test_campaign import manifest
from test_workflow import response


class ProfileComparison(unittest.TestCase):
    def setUp(self):
        data = manifest()
        self.base = dict(context=data["context"], revision=data["versions"]["A"],
                         cases=data["cases"], max_turns=data["max_turns"])
        self.models = dict(A="source", B="candidate")
        self.selected = {k: dict(model=v, settings=fingerprint("shared"))
                         for k, v in self.models.items()}
        self.plan = benchmark.model_plan(self.base, self.selected)
        self.rows = [response(0, arm, i, "abstained" if i == 2 else "supported")
                     for i in (1, 2) for arm in self.models]

    def test_read_inventory_only_exposes_model_and_fingerprint(self):
        class Cursor:
            def execute(self, statement):
                assert "ENABLED" in statement
            def __iter__(self):
                return iter([("p", "provider", "oci"), ("p", "model", "m"),
                             ("p", "credential_name", "private"), ("q", "provider", "other")])
        inventory = benchmark.profiles(Cursor())
        self.assertEqual(list(inventory), ["p"])
        self.assertNotIn("private", str(inventory))

    def test_latency_ignores_unsubstantiated_positive_pairs(self):
        self.rows[0].pop("tool_calls")
        result = benchmark.compare(self.plan, self.models, [self.rows])
        self.assertEqual(result["paired"]["B"]["count"], 1)
        self.assertIsNone(result["metrics"]["A"]["precision"])

    def test_model_drift_and_reused_turns(self):
        self.selected["B"]["settings"] = fingerprint("other")
        with self.assertRaises(ValueError):
            benchmark.model_plan(self.base, self.selected)
        with self.assertRaises(ValueError):
            benchmark.compare(self.plan, self.models, [self.rows, self.rows])
        with self.assertRaises(ValueError):
            benchmark.compare(self.plan, dict(A="x", B="candidate"), [self.rows])
        self.plan["versions"]["A"]["role"] = fingerprint("drift")
        with self.assertRaises(ValueError):
            validate(self.plan)

    def test_only_common_successes_in_timing_and_explicit_cost(self):
        self.rows[1].update(state="error", verified=False, ms=1)
        cost = dict(A=31, B=42, currency="USD")
        result = benchmark.compare(self.plan, self.models, [self.rows], cost)
        self.assertEqual(result["comparison"]["losses"], [1])
        self.assertEqual(result["paired"]["B"]["count"], 1)
        self.assertEqual(result["costs_micros"], cost)
        self.assertIsNone(result["metrics"]["B"]["precision"])
        with self.assertRaises(ValueError):
            benchmark.compare(self.plan, self.models, [self.rows], dict(cost, A=-1))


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
