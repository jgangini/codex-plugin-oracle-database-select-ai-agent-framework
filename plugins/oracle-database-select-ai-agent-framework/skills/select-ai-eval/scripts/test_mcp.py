"""Offline regressions for both MCP sharing modes, with no network or driver."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest


def helper(name):
    folder = Path(__file__).resolve().parents[2] / "select-ai-mcp" / "scripts"
    spec = importlib.util.spec_from_file_location(name, folder / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reply_checker = helper("check_reply")
classify = reply_checker.classify
worksheet = helper("share_team").worksheet
check = helper("check_isolation").check


class Sharing(unittest.TestCase):
    def setUp(self):
        self.common = dict(owner="model_owner", consumer="reader_a", tool="ask_docs")
        self.native = dict(self.common, route="native", team="reports")
        self.gateway = dict(self.common, route="gateway", gateway="answer_for_user")

    def test_default_inspection_has_no_side_effects(self):
        for route in self.native, self.gateway:
            sql = worksheet(step="inspect", **route).lower()
            self.assertNotIn("dbms_cloud_ai_agent.", sql)
            self.assertNotIn("create ", sql)
            self.assertIn("user_ai_agent_tools", sql)

    def test_native_scope_and_reversal(self):
        grant = worksheet(step="grant", **self.native)
        self.assertIn("grant_team_access(team_name=>'REPORTS', user_or_role_name=>'READER_A')", grant)
        self.assertIn("status='ENABLED'", grant)
        self.assertIn("SESSION_USER') <> 'MODEL_OWNER'", grant)
        fn = worksheet(step="wrapper", **self.native)
        self.assertIn("authid current_user", fn)
        self.assertIn("team_name=>'MODEL_OWNER.REPORTS'", fn)
        self.assertIn("sys_guid()", fn)
        self.assertNotIn("or replace", fn.lower())
        self.assertIn("revoke_team_access", worksheet(step="revoke", **self.native))
        self.assertIn("drop_tool", worksheet(step="withdraw", **self.native))

    def test_registration_checks_target_and_identity(self):
        for route in self.native, self.gateway:
            sql = worksheet(step="register", **route)
            self.assertIn("p.authid='CURRENT_USER'", sql)
            self.assertIn("SESSION_USER') <> 'READER_A'", sql)
            self.assertIn("argument_name='QUESTION'", sql)
            self.assertIn("if n<>0", sql)
            self.assertNotIn("grant ", sql.lower())
            self.assertNotIn("drop_tool", sql)
            self.assertIn("user_ai_agent_tool_attributes", worksheet(step="verify", **route))

    def test_gateway_never_bypasses_project(self):
        sql = worksheet(step="register", **self.gateway)
        self.assertIn("MODEL_OWNER.ANSWER_FOR_USER", sql)
        self.assertIn("argument_name='TEAM'", sql)
        self.assertIn("TEAM=*", sql)
        self.assertNotIn("run_team", sql)
        for step in ("wrapper", "grant", "revoke"):
            with self.assertRaises(ValueError):
                worksheet(step=step, **self.gateway)

    def test_untrusted_inputs_and_ambiguous_routes(self):
        for values in ({"tool":"BAD';--"}, {"consumer":"PUBLIC"}, {"owner":"reader_a"},
                       {"team":"OWNER.TEAM"}, {"team":"*"}, {"consumer":"SYS"},
                       {"gateway":"bypass"}, {"owner":"a&b"}, {"team":"a\nb"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                worksheet(step="grant", **{**self.native, **values})


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = dict(outsider=dict(visible=False, status="denied"))
        for role, count in (("owner", 1), ("peer", 0)):
            self.data[role] = dict(visible=True, status="succeeded", count=count,
                execution_hash=str(count)*64, history_verified=True,
                same_session_after_revoke=True, after_revoke="denied")

    def test_verified_isolation(self):
        self.assertIn("consistent", check(self.data))

    def test_missing_or_misleading_results_fail(self):
        for role, changes in (("peer", dict(count=False)), ("peer", dict(status="unavailable")),
                ("peer", dict(count=1)), ("owner", dict(history_verified=False)),
                ("owner", dict(execution_hash="0"*64)), ("owner", dict(after_revoke="timeout")),
                ("owner", dict(same_session_after_revoke=False)), ("outsider", dict(visible=0)),
                ("outsider", dict(status="unavailable")), ("peer", dict(token="forbidden"))):
            bad = copy.deepcopy(self.data)
            bad[role].update(changes)
            with self.subTest(role=role, changes=changes), self.assertRaises(ValueError):
                check(bad)


class CodexReplies(unittest.TestCase):
    def setUp(self):
        self.reply = dict(status="sources", metric="evidence", team="DOCS",
                          executionId="test-run", claims=[dict(text="Example", source=1)],
                          rows=[dict(filename="example.pdf", page=2)])

    def test_catalog_only_guides_team_selection(self):
        for names, expected in (([], "no_teams"), (["A"], "single_team"),
                                (["A", "B"], "choose_team"), (["*"], "invalid_catalog"),
                                (["A", "A"], "invalid_catalog"), ([" * "], "invalid_catalog"),
                                ([" A"], "invalid_catalog"), ("A", "invalid_catalog")):
            data = dict(status="teams", teams=names)
            self.assertEqual(classify("ASK_TEAM", data, "*"), expected)
            self.assertEqual(classify("ASK_TEAM", data, "A"), "unexpected_result")
        self.assertEqual(classify("ASK_TEAM", self.reply, "*"), "unexpected_result")

    def test_document_and_sql_are_distinct(self):
        block = dict(type="text", text=json.dumps(self.reply))
        self.assertEqual(classify("ASK_TEAM", dict(content=[block]), "DOCS"), "document_sources")
        sql = dict(self.reply, metric="sql", rows=[])
        del sql["claims"]
        self.assertEqual(classify("ASK_TEAM", sql, "DOCS"), "sql_rows")
        doc = dict(file="demo.pdf", page=1, text="Example")
        self.assertEqual(classify("READ_DOCUMENT", doc), "document_page")
        self.assertEqual(classify("ASK_TEAM", doc, "DOCS"), "unexpected_result")
        self.assertEqual(classify("READ_DOCUMENT", self.reply), "unexpected_result")

    def test_citations_and_execution_must_match(self):
        for change, code in (
                (dict(team="OTHER"), "team_mismatch"), (dict(executionId=""), "missing_execution"),
                (dict(rows=[None]), "invalid_rows"), (dict(rows=[]), "invalid_reference"),
                (dict(rows=[dict(filename="test", page=True)]), "missing_citation"),
                (dict(rows=[dict(filename="", page=1)]), "missing_citation"),
                (dict(claims=[]), "missing_claims"),
                (dict(claims=[dict(text="Example", source=0)]), "invalid_reference"),
                (dict(claims=[dict(text="Example", source=2)]), "invalid_reference")):
            with self.subTest(change=change):
                self.assertEqual(classify("ASK_TEAM", dict(self.reply, **change), "DOCS"), code)

    def test_incomplete_calls_do_not_count_as_answers(self):
        for status in ("denied", "consent", "activated", "invalid", "unclear", "stale", "unavailable"):
            self.assertEqual(classify("ASK_TEAM", dict(status=status), "DOCS"), status)
        error = dict(isError=True, content=[dict(type="text", text=json.dumps(self.reply))])
        self.assertEqual(classify("ASK_TEAM", error, "DOCS"), "tool_error")

    def test_ambiguous_envelope_is_rejected(self):
        block = dict(type="text", text=json.dumps(self.reply))
        for data in (dict(content=[block, block]), dict(content=[block], isError="false")):
            with self.assertRaises(ValueError):
                classify("ASK_TEAM", data, "DOCS")

    def test_command_never_repeats_input(self):
        error = dict(isError=True, content=[dict(type="text", text="HTTP 401 ADB-00015 private")])
        for body, output, rc in (
                (dict(tool="ASK_TEAM", result=error, team="*"), "unauthenticated", 1),
                (dict(tool="ASK_TEAM", result=self.reply, team="DOCS"), "document_sources", 0),
                (dict(private="private"), "invalid_input", 1)):
            proc = subprocess.run([sys.executable, "-B", reply_checker.__file__],
                                  input=json.dumps(body), capture_output=True, text=True)
            self.assertEqual((proc.returncode, proc.stdout.strip(), proc.stderr), (rc, output, ""))
