import json
import unittest

from sandbox import isolated


class Registry:
    """Owner cursor double. Only the exact bound name may be read or removed."""
    def __init__(self):
        self.data = {}
        self.dropped = []
        self.fail_create = None

    def execute(self, sql, **args):
        name = args["n"]
        if "create_" in sql:
            if name in self.data or name == self.fail_create:
                raise RuntimeError("creation failed")
            self.data[name] = (args["marker"], json.loads(args["attrs"]))
        elif "drop_" in sql:
            del self.data[name]
            self.dropped.append(name)
        elif "user_cloud_ai_profiles" in sql:
            self.row = ("ENABLED",)
        elif "select description" in sql:
            self.row = (self.data[name][0],) if name in self.data else None
        else:
            self.rows = [("ENABLED", k, v if isinstance(v, str) else json.dumps(v))
                         for k, v in self.data.get(name, ("", {}))[1].items()]

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class TrialTest(unittest.TestCase):
    def setUp(self):
        self.cursor = Registry()
        self.bundle = dict(role="Read", task="Use {query}", tools={"Lookup": "Read one"}, process="sequential")
        self.params = dict(profile="profile", functions={"Lookup": "pkg.lookup"}, authorized=True)

    def trial(self, **kw):
        return isolated(self.cursor, self.bundle, **{**self.params, **kw})

    def test_two_arms_share_verified_tool(self):
        with self.trial() as first:
            self.bundle["role"] = "Compare"
            with self.trial(shared_tools=first.tools) as second:
                self.assertEqual(first.tools, second.tools)
                self.assertNotEqual(first.team, second.team)
                self.assertEqual(len(self.cursor.data), 7)
                first.verify()
            first.verify()
        self.assertFalse(self.cursor.data)
        self.assertEqual(self.cursor.dropped[-4:], [first.team, first.task, first.agent, first.tools["Lookup"]])

    def test_preserve_both_teams_until_reconciled(self):
        with self.assertRaises(TimeoutError):
            with self.trial() as a, self.trial(shared_tools=a.tools) as b:
                a.defer_cleanup()
                b.defer_cleanup()
                raise TimeoutError()
        self.assertEqual(len(self.cursor.data), 7)
        b.retire(self.cursor)
        a.verify()
        a.retire(self.cursor)
        self.assertFalse(self.cursor.data)

    def test_drift_requires_abort(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            with self.trial() as env:
                self.cursor.data[env.agent][1]["role"] = "different"
                env.verify()
        self.assertFalse(self.cursor.data)

    def test_existing_binding_must_match(self):
        with self.trial() as env:
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                with self.trial(shared_tools=env.tools, functions={"Lookup": "pkg.other"}):
                    self.fail()
            env.verify()

    def test_rollback_partial_creation(self):
        self.cursor.fail_create = "QA_TASK_DEADBEEF"
        with self.assertRaisesRegex(RuntimeError, "creation failed"):
            with self.trial(tag="DEADBEEF"):
                self.fail()
        self.assertFalse(self.cursor.data)
        self.assertEqual(self.cursor.dropped, ["QA_AGENT_DEADBEEF", "QA_T1_DEADBEEF"])

    def test_collision_preserves_unrelated_object(self):
        self.cursor.data["QA_TASK_DEADBEEF"] = ("external", {})
        with self.assertRaisesRegex(RuntimeError, "creation failed"):
            with self.trial(tag="DEADBEEF"):
                self.fail()
        self.assertEqual(list(self.cursor.data), ["QA_TASK_DEADBEEF"])

    def test_replacement_is_preserved_and_reported(self):
        with self.assertRaisesRegex(RuntimeError, "Verify temporary resources"):
            with self.trial() as env:
                self.cursor.data[env.task] = ("other owner", {})
        self.assertEqual(list(self.cursor.data), [env.task])

    def test_authorization_and_names(self):
        for options in (dict(authorized=False), dict(authorized=1), dict(tag="oops"),
                        dict(functions={"Lookup": "a; b"}), dict(shared_tools={})):
            with self.assertRaises((ValueError, PermissionError)):
                with self.trial(**options):
                    self.fail()
        self.assertFalse(self.cursor.dropped)


if __name__ == "__main__":
    unittest.main()
