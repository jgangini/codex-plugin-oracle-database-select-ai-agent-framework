"""Exercises interrupted trials using a synthetic Oracle registry and history."""
import json
from pathlib import Path
import tempfile
import unittest

from campaign import Campaign, read
import recovery
from sandbox import isolated
from trial_fixtures import Registry, manifest, response
import workflow


class Cursor(Registry):
    def __init__(self, previous=None):
        super().__init__()
        self.owner = ("development", "tenant", "tester", "tester")
        self.history = {}
        if previous:
            self.data = previous.data
            self.history = previous.history

    def execute(self, sql, **args):
        if "sys_context" in sql:
            self.row = self.owner
        elif "team_exec_id" in sql:
            self.rows = self.history.get(args["team"], [])
        else:
            super().execute(sql, **args)

    def __iter__(self):
        return iter(self.rows)


def key(index, arm, case):
    return f"{index}-{arm}-{case}"


def extract(text):
    return json.loads(text)["key"]


def row(id_="id", value="0-A-1", state="SUCCEEDED", why=None):
    return id_, state, json.dumps(dict(key=value, question="private text")), why


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.receipt = Path(tmp.name) / "receipt.json"
        self.run = Campaign(Path(tmp.name) / "ledger", manifest())
        self.c = Cursor()
        self.config = {a: dict(profile="agent_profile", functions={"Read": "vendor.lookup"},
            bundle=dict(role=f"private {a}", task="Read {query}", tools={"Read": "Lookup"},
                        process="sequential")) for a in "AB"}

    def prepare(self, use_existing=False):
        if use_existing:
            self.c.data["EXISTING"] = ("external", dict(function="VENDOR.LOOKUP", instruction="Lookup"))
            self.config["A"]["shared_tools"] = {"Read": "EXISTING"}
        with isolated(self.c, **self.config["A"], authorized=True) as a:
            self.config["B"]["shared_tools"] = a.tools
            with isolated(self.c, **self.config["B"], authorized=True) as b:
                self.teams = a.team, b.team
                self.tool = a.tools["Read"]
                recovery.checkpoint(self.receipt, self.run, dict(A=a, B=b))
                with self.assertRaises(FileExistsError):
                    recovery.checkpoint(self.receipt, self.run, dict(A=a, B=b))
        self.c = Cursor(self.c)
        self.config["B"]["shared_tools"] = "A"

    def recover(self, snapshot=manifest):
        return recovery.resume(self.receipt, self.run, self.c, self.config,
                               snapshot, key, extract, authorized=True)

    def retire(self):
        recovery.retire(self.receipt, self.run, self.c, self.config, authorized=True)

    def test_transport_lost_failed_and_pending(self):
        self.prepare()
        self.run.reserve("A", 1, manifest())
        self.run.reserve("B", 1, manifest())
        self.c.history[self.teams[0]] = [row(value="0-A-10"), row()]
        self.c.history[self.teams[1]] = [row("other", "0-B-1", "FAILED", "null_name")]
        envs, pending = self.recover()
        self.assertEqual(pending, [["A", 2], ["B", 2]])
        a = read(self.run.folder / "A-1.result.json")
        b = read(self.run.folder / "B-1.result.json")
        self.assertEqual((a["state"], a["route"], a["verified"]), ("unverified", "transport", False))
        self.assertEqual((b["state"], b["route"], b["verified"]), ("error", "null_name", False))
        self.assertEqual(self.recover()[1], pending)
        for item in ("private", "tester", "tenant", "agent_profile", "vendor.lookup"):
            self.assertNotIn(item, self.receipt.read_text())
        self.assertNotIn("private text", str(a))
        envs["B"].verify()
        self.retire()
        self.assertEqual(self.c.dropped[-1], self.tool)
        self.assertFalse(self.c.data)
        self.retire()
        self.assertEqual(len(self.c.dropped), 7)

    def test_ambiguous_or_incomplete_history_blocks_retry_and_cleanup(self):
        self.prepare()
        self.run.reserve("A", 1, manifest())
        for rows in ([], [row(value="0-A-10")], [row(), row("two")], [row(state="RUNNING")]):
            self.c.history[self.teams[0]] = rows
            with self.assertRaisesRegex(ValueError, "Unresolved"):
                self.recover()
            with self.assertRaisesRegex(ValueError, "reservations"):
                self.retire()
            self.assertEqual(self.run.report()["reconcile_without_retry"], [["A", 1]])
            self.assertFalse(self.c.dropped)

    def test_owner_and_configuration_drift_block_resume(self):
        self.prepare()
        bad = manifest()
        bad["max_turns"] += 1
        with self.assertRaisesRegex(ValueError, "Context drift"):
            self.recover(lambda: bad)
        prior = self.c.owner
        self.c.owner = ("other", *prior[1:])
        with self.assertRaisesRegex(ValueError, "Wrong owner"):
            self.retire()
        self.c.owner = prior
        self.config["B"]["bundle"]["role"] = "edited"
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.recover()
        self.assertFalse(self.c.dropped)

    def test_outside_tool_cannot_be_reclassified_as_owned(self):
        self.prepare(use_existing=True)
        del self.config["A"]["shared_tools"]
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.retire()
        self.assertFalse(self.c.dropped)

    def test_changed_markers_or_attributes_block_entire_cleanup(self):
        self.prepare()
        marker, attrs = self.c.data[self.tool]
        for changed in [(None, attrs), ("Other", attrs), (marker, dict(attrs, instruction="edited"))]:
            self.c.data[self.tool] = changed
            with self.assertRaises(ValueError):
                self.retire()
            self.assertFalse(self.c.dropped)

    def test_no_authorization_or_wrong_study(self):
        self.prepare()
        with self.assertRaises(ValueError):
            recovery.retire(self.receipt, self.run, self.c, self.config, authorized=1)
        self.run = Campaign(self.receipt.parent / "other", manifest())
        with self.assertRaisesRegex(ValueError, "Wrong owner or study"):
            self.retire()
        self.assertFalse(self.c.dropped)

    def test_shared_foreign_tool_survives_partial_cleanup(self):
        self.prepare(use_existing=True)
        del self.c.data[self.teams[0]]
        self.retire()
        self.assertEqual(list(self.c.data), ["EXISTING"])

    def test_completed_study_requires_last_pilot_before_cleanup(self):
        self.run = self.receipt.parent / "workflow"

        def execute(index, arm, case):
            if not self.receipt.exists():
                self.prepare()
            return response(index, arm, case, "supported")

        workflow.run(self.run, plan=manifest(), pilot_ids=[1], stage="pilot",
                     repetitions=2, budget=dict(turns=4), authorized=True, hypothesis="Hypothesis",
                     snapshot=manifest, reconcile=lambda *_: None, execute=execute)
        (self.run / "pilot-1").rename(self.run / "backup")
        (self.run / "pilot-1.started.json").rename(self.run / "backup-marker")
        for operation in (self.recover, self.retire):
            with self.assertRaisesRegex(ValueError, "Missing completed pilot"):
                operation()
        self.assertFalse(self.c.dropped)

    def test_integration_two_pilots_resume_no_second_charge(self):
        self.run = self.receipt.parent / "workflow"
        options = dict(folder=self.run, plan=manifest(), pilot_ids=[1], stage="pilot",
                       repetitions=2, budget=dict(turns=4), authorized=True, hypothesis="Hypothesis",
                       snapshot=manifest, reconcile=lambda *_: None)
        calls = []

        def execute(index, arm, case):
            if not calls:
                self.prepare()
            calls.append((index, arm, case))
            if len(calls) == 3:
                raise ConnectionError()
            return response(index, arm, case, "supported")

        with self.assertRaises(ConnectionError):
            workflow.run(**options, execute=execute)
        self.c.history[self.teams[1]] = [row(value="0-B-1"), row("new", "1-B-1")]
        self.assertEqual(self.recover()[1], {0: [], 1: [["A", 1]]})
        result = workflow.run(**options, execute=execute)
        self.assertEqual(calls, [(0, "A", 1), (0, "B", 1), (1, "B", 1), (1, "A", 1)])
        self.assertFalse(result["pilot"]["advance"])
        self.retire()
        self.assertFalse(self.c.data)
