"""Synthetic tests. Never connect to Oracle."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from campaign import Campaign, replay, fingerprint, CONTEXT, REVISION


def manifest():
    return dict(context={k: fingerprint(k) for k in CONTEXT},
                versions={arm: {k: fingerprint([k, arm]) for k in REVISION} for arm in "AB"},
                cases=[dict(id=1, kind="answer", family="catalog", split="test"),
                       dict(id=2, kind="negative", family="absence", split="holdout")], max_turns=4)


def verdict(arm, case, flag):
    return dict(arm=arm, case=case, verified=flag != "error", route="example",
                execution_hash=fingerprint([arm, case]) if flag != "error" else None, state=flag, ms=20)


class Checks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.lab = Campaign(Path(temp.name) / "test", manifest())

    def finish(self, arm, case, status):
        self.lab.run_one(arm, case, manifest, lambda a,i: status, verdict)

    def test_resume_does_not_invoke_or_repeat(self):
        self.finish("A", 1, "supported")
        self.lab.reserve("B", 1, manifest())
        seen = []
        def reconcile(arm, case):
            seen.append((arm, case))
            return dict(verdict(arm, case, "error"), ms=None, verified=True,
                        execution_hash=fingerprint([arm, case]), tool_calls=[dict(name="READ", ms=107)])
        pending = self.lab.resume(manifest, reconcile)
        self.assertEqual(pending, [["A", 2], ["B", 2]])
        self.assertEqual(self.lab.resume(manifest, reconcile), pending)
        self.assertEqual(seen, [("B", 1)])
        with self.assertRaises(ValueError):
            self.lab.reserve("B", 1, manifest())
        totals = self.lab.report()["totals"]["B"]
        self.assertIsNone(totals["median_ms"])
        self.assertEqual(totals["states"], {"error": 1})
        self.assertEqual(totals["tools"]["READ"]["median_ms"], 107)

    def test_resume_rejects_unknown_foreign_and_drift(self):
        self.lab.reserve("A", 1, manifest())
        def drift(a, i):
            plan["context"]["access"] = fingerprint("new")
            return verdict(a, i, "supported")
        for reconcile in (lambda a, i: None, lambda a, i: verdict("B", i, "supported"),
                          lambda a, i: verdict(a, i, "error"), drift):
            plan = manifest()
            with self.assertRaises(ValueError):
                self.lab.resume(lambda: plan, reconcile)
            self.assertEqual(self.lab.report()["reconcile_without_retry"], [["A", 1]])

    def test_tool_latency_replay(self):
        results = [verdict(a, i, "supported" if i == 1 else "abstained") for i in (1, 2) for a in "AB"]
        results[0]["tool_calls"] = [dict(name="READ", ms=t) for t in (0, 250, None, 5)]
        results[1]["tool_calls"] = [dict(name="QUERY", ms=None)]
        report = replay(dict(plan=manifest(), observations=results))["report"]
        self.assertEqual(report["totals"]["A"]["tools"]["READ"],
                         dict(calls=4, measured=3, median_ms=5, p95_ms=250))
        self.assertIsNone(report["totals"]["B"]["tools"]["QUERY"]["p95_ms"])
        self.assertNotIn("QUERY", report["totals"]["A"]["tools"])
        for bad in (dict(name="READ", ms=-1), dict(name="READ", ms=True),
                    dict(name="READ", ms=1, payload="private"), dict(name="", ms=1)):
            results[0]["tool_calls"] = [bad]
            with self.assertRaises(ValueError):
                replay(dict(plan=manifest(), observations=results))

    def test_pairs(self):
        for i, a, b in [(1,"supported","clarify"), (2,"unsupported","abstained")]:
            self.finish("A", i, a)
            self.finish("B", i, b)
        result = self.lab.report()
        self.assertTrue(result["complete"])
        for group in result["groups"]:
            self.assertEqual(group["at_risk"], [])
            self.assertEqual(group["comparable_successes"],
                             {"A": 1, "B": 0} if group["kind"] == "answer" else {"A": 0, "B": 1})
        self.assertEqual(result["regressions"], [1])
        self.assertEqual(next(g for g in result["groups"] if g["kind"]=="negative")["wins"], [2])

    def test_unscored_after_success_is_visible_but_not_a_loss(self):
        for i, a, b in [(1, "supported", "error"), (2, "abstained", "review")]:
            self.finish("A", i, a)
            self.finish("B", i, b)
        result = self.lab.report()
        self.assertFalse(result["complete"])
        self.assertEqual(result["regressions"], [])
        for group in result["groups"]:
            self.assertEqual(group["scored"], 0)
            self.assertEqual(group["at_risk"], [1 if group["kind"] == "answer" else 2])
            self.assertEqual(group["comparable_successes"], {"A": 0, "B": 0})

    def test_recovered_error_is_not_a_paired_win(self):
        self.finish("A", 1, "error")
        self.finish("B", 1, "supported")
        group, = self.lab.report()["groups"]
        self.assertEqual((group["at_risk"], group["wins"], group["scored"]), ([], [], 0))
        self.assertEqual(group["B"]["states"], {"supported": 1})

    def test_no_second_charge(self):
        calls = []
        def interrupted(*args):
            calls.append(args)
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            self.lab.run_one("A", 1, manifest, interrupted, verdict)
        with self.assertRaises(FileExistsError):
            self.lab.run_one("A", 1, manifest, interrupted, verdict)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.lab.report()["reconcile_without_retry"], [["A",1]])
        self.lab.record(verdict("A",1,"unverified"))
        with self.assertRaises(ValueError):
            self.finish("A",1,"supported")

    def test_error_is_not_abstention(self):
        self.finish("A",2,"error")
        self.finish("B",2,"abstained")
        g = self.lab.report()["groups"][0]
        self.assertEqual((g["scored"],g["wins"]),(0,[]))
        self.lab.reserve("A",1,manifest())
        with self.assertRaises(ValueError):
            self.lab.record(dict(verdict("A",1,"supported"), verified=False))

    def test_drift(self):
        v = manifest()
        v["context"]["access"] = fingerprint("changed")
        with self.assertRaises(ValueError):
            self.lab.reserve("A",1,v)
        self.assertEqual(len(self.lab.report()["pending"]),4)
        original = manifest()
        snapshots = iter([original, v])
        with self.assertRaises(ValueError):
            self.lab.run_one("A",1,lambda:next(snapshots),lambda a,i:"supported",verdict)
        self.assertEqual(self.lab.report()["reconcile_without_retry"], [["A",1]])

    def test_learning(self):
        self.finish("A",1,"error")
        self.finish("B",1,"supported")
        self.finish("A",2,"clarify")
        self.finish("B",2,"unsupported")
        result = self.lab.report(learn=True)
        self.assertEqual([(r["action"], r["cases"]) for r in result["transitions"]],
                         [("check_evidence",[2]), ("investigate",[1])])
        self.assertNotIn("execution_hash",str(result))

    def test_guard_cases(self):
        for i, a, b in [(1,"clarify","supported"), (2,"abstained","abstained")]:
            self.finish("A",i,a)
            self.finish("B",i,b)
        self.assertEqual([r["action"] for r in self.lab.report(learn=True)["transitions"]],
                         ["protect","replicate"])

    def test_budget_and_collision(self):
        plan = copy.deepcopy(manifest())
        plan["max_turns"] -= 1
        with self.assertRaises(ValueError):
            Campaign(self.lab.folder / "other", plan)
        self.finish("A",1,"supported")
        self.lab.reserve("B",1,manifest())
        with self.assertRaises(ValueError):
            self.lab.record(dict(verdict("B",1,"supported"),execution_hash=fingerprint(["A",1])))
        self.assertEqual(self.lab.report()["reconcile_without_retry"], [["B",1]])
        self.lab.record(verdict("B",1,"supported"))
        self.assertEqual(len(self.lab.report()["groups"]), 1)

    def test_reject_changed_execution(self):
        self.finish("A", 1, "supported")
        path = self.lab.folder / "A-1.result.json"
        result = json.loads(path.read_text("utf8"))
        result["execution_hash"] = fingerprint("another execution")
        path.write_text(json.dumps(result), encoding="utf8")
        with self.assertRaises(ValueError):
            self.lab.report()

    def test_offline_replay(self):
        data = dict(plan=manifest(), observations=[])
        for arm in "AB":
            for i, outcome in [(1,"supported"),(2,"abstained")]:
                data["observations"].append(verdict(arm,i,outcome))
                self.finish(arm,i,outcome)
        output = replay(data)
        self.assertEqual(output["report"], self.lab.report())
        self.assertEqual(output["learning"], self.lab.report(learn=True))
        data["observations"].pop()
        with self.assertRaises(ValueError):
            replay(data)

    def test_incomplete_pair(self):
        from unittest.mock import patch
        self.finish("A",1,"supported")
        self.lab.reserve("B",1,manifest())
        with patch("campaign.json.dump", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.lab.record(verdict("B",1,"clarify"))
        first = self.lab.report()
        self.assertEqual(first["totals"]["A"]["states"], {"supported":1})
        self.assertEqual(first["groups"], [])
        self.assertEqual(first["reconcile_without_retry"], [["B",1]])
        self.lab.record(verdict("B",1,"clarify"))
        self.assertEqual(self.lab.report()["regressions"], [1])


if __name__ == "__main__":
    unittest.main()
