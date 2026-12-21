"""Shared synthetic inputs and registry for isolated tests."""
import json

from audit_records import CONTEXT, REVISION, fingerprint


def manifest():
    return dict(context={k: fingerprint(k) for k in CONTEXT},
                versions={arm: {k: fingerprint([k, arm]) for k in REVISION} for arm in "AB"},
                cases=[dict(id=1, kind="answer", family="catalog", split="test"),
                       dict(id=2, kind="negative", family="absence", split="holdout")], max_turns=4)


def verdict(arm, case, flag):
    return dict(arm=arm, case=case, verified=flag != "error", route="example",
                execution_hash=fingerprint([arm, case]) if flag != "error" else None, state=flag, ms=20)


def response(index, arm, i, state):
    r = verdict(arm, i, state)
    r.update(execution_hash=fingerprint([index, arm, i]), tool_calls=[dict(name="READ", ms=2)])
    return r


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
