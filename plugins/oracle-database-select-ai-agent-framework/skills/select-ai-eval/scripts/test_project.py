"""Local tests with synthetic cases and a DB-API stand-in."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import oracle_adapter
import project


class Distribution(unittest.TestCase):
    def test_local_manifest_matches_portable_plugin(self):
        root = Path(__file__).resolve().parents[3]
        manifest = json.loads((root / "plugin.json").read_text("utf-8"))
        legacy = json.loads((root / ".codex-plugin/plugin.json").read_text("utf-8"))
        self.assertEqual(legacy.pop("interface"), manifest.pop("extensions")["com.openai"]["interface"])
        self.assertEqual(sorted(legacy.pop("skills")), sorted(
            f"./skills/{p.parent.name}/" for p in (root / "skills").glob("*/SKILL.md")))
        manifest.pop("$schema")
        self.assertEqual(legacy, manifest)


class PrivateProject(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        project.init(self.root)
        self.cfg, self.docs, self.questions = project.files(self.root)

    def configure(self, **values):
        self.cfg.update(values)
        (self.root / ".select-ai/config.json").write_text(json.dumps(self.cfg), encoding="utf8")

    def test_preserve_and_fingerprint(self):
        self.questions.write_text('{"id":1,"q":"Where?"}', encoding="utf8")
        doc = self.docs / "example.pdf"
        doc.write_bytes(b"%PDF-1.4 sample")
        project.init(self.root)
        a = project.inspect(self.root)
        self.assertEqual((a["documents"], a["questions"]), (1, 1))
        doc.write_bytes(b"%PDF-1.4 changed")
        self.assertNotEqual(a["corpus"], project.inspect(self.root)["corpus"])

    def test_invalid_data(self):
        self.questions.write_text('{"id":1,"q":"a"}\n{"id":1,"q":"b"}', encoding="utf8")
        with self.assertRaises(ValueError):
            project.inspect(self.root)
        self.questions.write_text("", encoding="utf8")
        (self.docs / "bad.pdf").write_bytes(b"plain text")
        with self.assertRaises(ValueError):
            project.inspect(self.root)
        self.configure(documents="../.oci")
        with self.assertRaises(ValueError):
            project.files(self.root)

    def test_private_directory_redirect(self):
        other = self.root / "consumer"
        public = other / "public"
        public.mkdir(parents=True)
        try:
            (other / ".source").symlink_to(public, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/j",
                            str(other / ".source"), str(public)], check=True, capture_output=True)
        with self.assertRaises(ValueError):
            project.init(other)
        self.assertFalse(list(public.iterdir()))

    def test_git_boundary(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root)
        git("init", "-q")
        nested = self.root / "subproject"
        nested.mkdir()
        project.init(nested)
        for path in [".select-ai/config.json", ".source/questions/cases.jsonl", ".oci/config"]:
            self.assertTrue(git("check-ignore", "subproject/" + path))
        git("add", "-f", "--", "subproject/.select-ai/config.json")
        with self.assertRaises(ValueError):
            project.init(nested)

    def test_optional_credentials(self):
        oci = self.root / ".oci"
        (oci / "config").write_text("[DEFAULT]\ntenancy=t\nuser=u\nfingerprint=f\n"
                                    "key_file=key.pem\nregion=r\n", encoding="utf8")
        self.configure(oci_profile="DEFAULT")
        with self.assertRaises(ValueError):
            project.inspect(self.root)
        (oci / "key.pem").touch()
        self.configure(wallet=".oci/wallet")
        with self.assertRaises(ValueError):
            project.inspect(self.root)
        (oci / "wallet").mkdir()
        for name in ["tnsnames.ora", "ewallet.pem"]:
            (oci / "wallet" / name).touch()
        result = project.inspect(self.root)
        self.assertTrue(result["oci_key_present"] and result["wallet_present"])
        self.assertNotIn("key.pem", json.dumps(result))


@patch.dict(sys.modules, {"oracledb": Mock()})
class OracleSession(unittest.TestCase):
    def test_scope(self):
        cursor = Mock()
        for kwargs in [dict(authorized=False), dict(authorized=True, wrapper="x.y()"),
                       dict(authorized=True, owner="foreign")]:
            with self.assertRaises(ValueError):
                oracle_adapter.invoke(cursor, "q", "team", **kwargs)
        self.assertFalse(cursor.mock_calls)

    def test_validate_owner_before_inference(self):
        cursor = Mock()
        with self.assertRaises(ValueError):
            oracle_adapter.invoke(cursor, "q", "qa", authorized=True,
                                  wrapper="app.ask", owner="unknown.schema")
        self.assertFalse(cursor.mock_calls)

    def test_history_tool_times(self):
        from datetime import datetime, timedelta
        cursor = Mock()
        start = datetime(2026, 1, 1)
        cursor.fetchall.return_value = [
            ("SUCCEEDED", "READ", start, start + timedelta(milliseconds=32)),
            ("SUCCEEDED", "READ", start, None),
            ("SUCCEEDED", "QUERY", start, start - timedelta(seconds=1))]
        output = oracle_adapter.history(cursor, "qa", "run", expected_tools=["READ", "QUERY"])
        self.assertEqual(output["calls"], ["READ", "READ", "QUERY"])
        self.assertEqual(output["tool_calls"], [dict(name="READ", ms=32),
                                               dict(name="READ", ms=None), dict(name="QUERY", ms=None)])
        self.assertIn("h.end_date", cursor.execute.call_args.args[0])

    def test_verified_wrapper(self):
        cursor = Mock()
        cursor.callfunc.return_value = '{"team":"QA","executionId":"example"}'
        cursor.fetchall.return_value = [("SUCCEEDED", "READER", None, None)]
        reply = oracle_adapter.invoke(cursor, "q", "qa", authorized=True,
                                      wrapper="app.ask", owner="local")
        self.assertEqual(cursor.callfunc.call_args.args[-1], ["q", None, "Y", "QA"])
        self.assertEqual(cursor.execute.call_args.args[1],
                         dict(team="QA", execution="example", owner="LOCAL"))
        self.assertTrue(reply["verified"])
        self.assertEqual(reply["calls"], ["READER"])
        cursor.callfunc.return_value = '{"team":"OTHER","executionId":"example"}'
        with self.assertRaises(ValueError):
            oracle_adapter.invoke(cursor, "q", "qa", authorized=True, wrapper="app.ask")

    def test_case_specific_tool_evidence(self):
        cursor = Mock()
        cursor.callfunc.return_value = '{"team":"QA","executionId":"example"}'
        args = dict(authorized=True, wrapper="app.ask")
        with self.assertRaises(ValueError):
            oracle_adapter.invoke(cursor, "q", "QA", expected_tools="READER", **args)
        self.assertFalse(cursor.mock_calls)
        for tools, expected in [([None], False), (["OTHER"], False),
                                (["READER", "OTHER"], False), (["READER", None], False),
                                (["READER"], True)]:
            cursor.fetchall.return_value = [("SUCCEEDED", tool, None, None) for tool in tools]
            result = oracle_adapter.invoke(cursor, "q", "QA", expected_tools=["reader"], **args)
            self.assertIs(result["verified"], expected)
        cursor.fetchall.return_value = [("SUCCEEDED", None, None, None)]
        self.assertTrue(oracle_adapter.invoke(cursor, "q", "QA", **args)["verified"])

    def test_history_requires_exact_tools_even_during_reconciliation(self):
        cursor = Mock()
        for invalid in ("READ_CASE", [None], [], ["bad.tool"]):
            with self.assertRaises(ValueError):
                oracle_adapter.history(cursor, "qa", "example", expected_tools=invalid)
        self.assertFalse(cursor.mock_calls)
        cursor.fetchall.return_value = [("SUCCEEDED", "READ", None, None)]
        for tools, expected in [({"read"}, True), (["READ_CASE"], False)]:
            result = oracle_adapter.history(cursor, "qa", "example", expected_tools=tools)
            self.assertIs(result["verified"], expected)

    def test_native_run(self):
        cursor = Mock()
        output, execution = Mock(), Mock()
        output.getvalue.return_value = "answer"
        execution.getvalue.return_value = "example"
        cursor.var.side_effect = [output, execution]
        cursor.fetchall.return_value = [("FAILED", None, None, None)]
        reply = oracle_adapter.invoke(cursor, "q", "qa", authorized=True)
        self.assertEqual(cursor.execute.call_args_list[0].kwargs["prompt"], "q")
        self.assertFalse(reply["verified"])
        self.assertEqual(reply["calls"], [])
        self.assertFalse(oracle_adapter.history(cursor, "qa", None)["verified"])


if __name__ == "__main__":
    unittest.main()
