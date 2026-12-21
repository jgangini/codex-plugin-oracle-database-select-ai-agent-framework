"""Short-lived custom-tool teams on a caller-owned development connection."""
from contextlib import contextmanager
import json
import re
import secrets

from oracle_adapter import identifier, read_value
from prompts import validate


# Only constants from this map are interpolated into SQL.
_REGISTRY = {
    "tool": ("user_ai_agent_tool", "tool_name"),
    "agent": ("user_ai_agent", "agent_name"),
    "task": ("user_ai_agent_task", "task_name"),
    "team": ("user_ai_agent_team", "agent_team_name"),
}


def _function(name):
    parts = name.split(".")
    if not 1 <= len(parts) <= 3:
        raise ValueError("Expected a trusted Oracle function")
    return ".".join(identifier(p) for p in parts)


def _matches(value, expected):
    if isinstance(expected, list):
        return json.loads(value) == expected
    if expected is False:
        return str(value).lower() == "false"
    return value == expected


def _verify(cursor, kind, name, expected):
    base, key = _REGISTRY[kind]
    cursor.execute(f"""select t.status,a.attribute_name,a.attribute_value
        from {base}s t join {base}_attributes a on t.{key}=a.{key}
        where t.{key}=:n""", n=name)
    attributes = {k: read_value(v) for status, k, v in cursor.fetchall() if status == "ENABLED"}
    if not expected.keys() <= attributes.keys():
        raise ValueError(f"Missing or disabled test {kind}")
    if kind == "tool" and attributes.get("tool_type") not in (None, "CUSTOM"):
        raise ValueError("Expected a custom tool")
    if any(not _matches(attributes[k], v) for k, v in expected.items()):
        raise ValueError(f"Unexpected test {kind} attributes")


def _owner(cursor, kind, name, *, missing=None):
    base, key = _REGISTRY[kind]
    cursor.execute(f"select description from {base}s where {key}=:n", n=name)
    row = cursor.fetchone()
    return missing if row is None else read_value(row[0])


def _cleanup(cursor, made, marker):
    failures = []
    for kind, name in reversed(made):
        try:
            if _owner(cursor, kind, name) != marker:
                failures.append(name)
                continue
            cursor.execute(f"begin dbms_cloud_ai_agent.drop_{kind}(:n);end;", n=name)
            if _owner(cursor, kind, name) == marker:
                failures.append(name)
        except Exception:
            failures.append(name)
    if failures:
        raise RuntimeError("Verify temporary resources: " + ", ".join(failures))


class Sandbox:
    def __init__(self, cursor, bundle, profile, functions, tag, shared_tools):
        validate(**bundle)
        if not re.fullmatch("[0-9A-Fa-f]{8,12}", tag):
            raise ValueError("Expected a temporary hexadecimal tag")
        tag = tag.upper()
        self.tag = tag
        aliases = bundle["tools"]
        if set(functions) != set(aliases):
            raise ValueError("Bind each tool to an approved function")
        self.cursor = cursor
        self.profile = identifier(profile)
        self.agent = "QA_AGENT_" + tag
        self.task = "QA_TASK_" + tag
        self.team = "QA_TEAM_" + tag
        self.tools = {k: f"QA_T{i}_{tag}" for i, k in enumerate(aliases, 1)}
        if shared_tools is not None:
            if set(shared_tools) != set(aliases):
                raise ValueError("Incomplete shared tools")
            self.tools = {k: identifier(shared_tools[k]) for k in aliases}
            if len(set(self.tools.values())) != len(aliases):
                raise ValueError("Duplicate registration")
        self._entries = [
            ("tool", self.tools[k], dict(function=_function(functions[k]), instruction=value))
            for k, value in aliases.items()
        ]
        self._entries.extend([
            ("agent", self.agent, dict(profile_name=self.profile, role=bundle["role"], enable_human_tool=False)),
            ("task", self.task, dict(instruction=bundle["task"], tools=list(self.tools.values()), enable_human_tool=False)),
            ("team", self.team, dict(process=bundle["process"], agents=[dict(name=self.agent, task=self.task)])),
        ])

        self.owned = [(kind, name) for kind, name, _ in self._entries
                      if kind != 'tool' or shared_tools is None]

    def attach(self, marker, *, retiring=False):
        """Reconstruct the receipt's inventory only after all checks succeed."""
        if not re.fullmatch(r"Temporary test [0-9a-f]{32}", marker):
            raise ValueError("Invalid trial marker")
        if not retiring:
            self._check_profile()
        made = []
        for kind, name, attrs in self._entries:
            if (kind, name) in self.owned:
                actual = _owner(self.cursor, kind, name, missing=False)
                if retiring and actual is False:
                    continue  # A previous cleanup may have disconnected partway through.
                if actual != marker:
                    raise ValueError("Temporary marker changed")
                made.append((kind, name))
            elif retiring:
                continue  # Shared resources are never cleanup targets.
            _verify(self.cursor, kind, name, attrs)
        self._marker, self._made = marker, made

    def defer_cleanup(self):
        """Keep history available until a coordinator reconciles an interrupted turn."""
        self._deferred = True

    def retire(self, cursor):
        """Use a fresh cursor of the same owner after preserving recovery evidence."""
        _cleanup(cursor, self._made, self._marker)
        self._made.clear()

    def _check_profile(self):
        self.cursor.execute("select status from user_cloud_ai_profiles where profile_name=:n", n=self.profile)
        if self.cursor.fetchone() != ("ENABLED",):
            raise ValueError("Missing or disabled agent profile")

    def verify(self):
        self._check_profile()
        for entry in self._entries:
            _verify(self.cursor, *entry)


@contextmanager
def isolated(cursor, bundle, *, profile, functions, authorized, tag=None, shared_tools=None):
    """Create only trial objects. Use an exclusive owner cursor through teardown."""
    if authorized is not True:
        raise PermissionError("Development sandbox authorization required")
    env = Sandbox(cursor, bundle, profile, functions, secrets.token_hex(6) if tag is None else tag, shared_tools)
    env._check_profile()
    marker = "Temporary test " + secrets.token_hex(16)
    made = []
    env._made, env._marker, env._deferred = made, marker, False
    try:
        for kind, name, attrs in env._entries:
            if kind == "tool" and shared_tools is not None:
                _verify(cursor, kind, name, attrs)
                continue
            cursor.execute(f"begin dbms_cloud_ai_agent.create_{kind}(:n,:attrs,description=>:marker);end;",
                           n=name, attrs=json.dumps(attrs, ensure_ascii=False), marker=marker)
            made.append((kind, name))
        env.verify()
        yield env
    finally:
        if not env._deferred:
            env.retire(cursor)
