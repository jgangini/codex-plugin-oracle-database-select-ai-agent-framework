"""Compare OCI profiles and paired results offline."""
import unittest

import benchmark
from campaign import fingerprint, validate
from trial_fixtures import manifest, response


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

    def test_latency_objective_matches_the_workflow(self):
        for r in self.rows:
            if r["arm"] == "B":
                r["ms"] -= 1
        repeat = [dict(r, execution_hash=fingerprint(r)) for r in self.rows]
        rounds = [self.rows, repeat]
        study = benchmark.compare(self.plan, self.models, rounds, objective="latency")
        self.assertTrue(study["comparison"]["advance"])
        self.assertFalse(benchmark.compare(self.plan, self.models, rounds)["comparison"]["advance"])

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
