"""Exercise telemetry and failure attribution with synthetic history only."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock

from oracle_adapter import history
from trial_fixtures import verdict

from audit_records import fingerprint
import diagnostics
from telemetry import summarize


def at(ms):
    return datetime(2026, 1, 1) + timedelta(milliseconds=ms)


def sample(i, **changes):
    row = dict(execution_hash=fingerprint(i), calls=1, state="SUCCEEDED", reason="ok",
               first_ms=5, tool_ms=10, last_ms=0, team_ms=15)
    return dict(row, **changes)


class Capture(unittest.TestCase):
    def setUp(self):
        self.cursor = MagicMock()
        self.row = ("private", "SUCCEEDED", at(0), at(100), 2, at(10), at(90), None)
        self.cursor.fetchall.return_value = [self.row]

    def test_owner_binds_and_window(self):
        row = diagnostics.measure(self.cursor, "t", "private", server_ms=105, client_ms=110)
        args, kwargs = self.cursor.execute.call_args
        self.assertEqual(kwargs, dict(team="T", execution="private"))
        self.assertIn("h.team_name=:team and h.team_exec_id=:execution", args[0])
        self.assertNotIn("t.input", args[0])
        self.assertNotIn("private", str(row))
        self.assertEqual(row["calls"], 2)
        self.assertEqual([row[k] for k in ("first_ms", "tool_ms", "last_ms", "team_ms")],
                         [10, 80, 10, 100])
        times = summarize([row])["timings"]
        self.assertEqual(times["outside_team_ms"]["median_ms"], 10)
        self.assertEqual(times["outside_server_ms"]["median_ms"], 5)

    def test_only_one_terminal_execution(self):
        for rows in ([], [self.row, self.row], [("other", *self.row[1:])],
                     [("private", "RUNNING", *self.row[2:])]):
            self.cursor.fetchall.return_value = rows
            self.assertIsNone(diagnostics.measure(self.cursor, "t", "private"))
        self.cursor.fetchall.return_value = [(*self.row[:5], at(85), at(5), None)]
        with self.assertRaises(ValueError):
            diagnostics.measure(self.cursor, "t", "private")

    def test_recovered_null_name_is_distinct_from_transport(self):
        self.cursor.__iter__.return_value = [("private", "FAILED", "unique", "null_name")]
        self.cursor.fetchall.return_value = [
            ("private", "FAILED", at(1), at(100), 0, None, None, "null_name")]
        result = diagnostics.terminal(self.cursor, "t", lambda text: text == "unique", with_timing=True)
        self.assertEqual(result["failure"], "null_name")
        self.assertEqual(result["execution_hash"], result["timing"]["execution_hash"])
        self.assertNotIn("unique", str(result))
        self.assertIsNone(result["timing"]["first_ms"])
        self.assertEqual(result["timing"]["team_ms"], 99)
        report = summarize([result["timing"], sample(2, diagnostic="transport"),
                            sample(3, diagnostic="reader_error")])
        self.assertEqual(report["layers"], {"invocation": 1, "delivery": 1, "reader": 1})
        self.assertEqual(report["with_calls"], 2)
        self.assertEqual(report["timings"]["first_ms"]["count"], 2)

    def test_wrapper_code_does_not_prove_name_or_model_failure(self):
        self.assertEqual(diagnostics.classify(dict(code=-20053)), "execution_failed")
        reason = diagnostics.classify(dict(code=-20053), failure="input_fence")
        self.assertEqual(reason, "input_fence")
        self.assertEqual(diagnostics.classify(dict(transport=True)), "transport")


class Offline(unittest.TestCase):
    def test_nearest_rank_without_raw_records(self):
        rows = [sample(i, first_ms=i, team_ms=i + 10, question="secret") for i in range(20)]
        output = summarize(rows)
        self.assertEqual(output["timings"]["first_ms"], dict(count=20, median_ms=9.5, p95_ms=18))
        self.assertIsNone(output["timings"]["server_ms"]["median_ms"])
        self.assertNotIn("secret", str(output))
        self.assertNotIn(rows[0]["execution_hash"], str(output))

    def test_clock_conflict_is_visible(self):
        output = summarize([sample(0, client_ms=5, server_ms=18)])
        self.assertEqual(output["clock_conflicts"], 1)
        self.assertEqual(output["timings"]["outside_server_ms"]["count"], 0)

    def test_reject_malformed_or_duplicated_measurements(self):
        row = sample(0)
        for records in ([], [row, row], [sample(1, first_ms=False)], [sample(1, tool_ms=-1)],
                        [sample(1, team_ms=5)], [sample(1, calls=0)], [sample(1, reason="private")],
                        [sample(1, diagnostic="private")], [sample(1, state="RUNNING")],
                        {fingerprint(2): row}, [{"execution_hash": "unhashed"}]):
            with self.assertRaises(ValueError):
                summarize(records)
        with self.assertRaises(ValueError):
            summarize([row], [row])

    def test_aggregate_cli_filters_metadata_and_rejects_duplicate_keys(self):
        row = sample(1, question="secret")
        key = row.pop("execution_hash")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.json"
            command = [sys.executable, str(Path(__file__).with_name("telemetry.py")), str(path)]
            path.write_text(json.dumps({key: row}), encoding="utf8")
            run = subprocess.run(command, text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(run.stdout)["turns"], 1)
            self.assertNotIn("secret", run.stdout)
            path.write_text('{"secret": {}, "secret": {}}', encoding="utf8")
            run = subprocess.run(command, text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertNotIn("secret", run.stdout + run.stderr)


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
