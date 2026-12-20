"""Store an immutable instruction revision independently of Oracle connections."""
import hashlib
import json
from pathlib import Path
import re


def validate(role, task, tools, process):
    if process != "sequential" or not isinstance(tools, dict) or not tools:
        raise ValueError("Expected a sequential team with at least one tool")
    if any(not isinstance(k, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_$#]{0,127}", k) for k in tools):
        raise ValueError("Invalid tool alias")
    if len({k.upper() for k in tools}) != len(tools):
        raise ValueError("Duplicate tool alias")
    for value in (role, task, *tools.values()):
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ValueError("Expected nonempty Markdown")


def _digest(content):
    return hashlib.sha256(content).hexdigest()


def _files(role, task, tools):
    yield "role.md", role
    yield "task.md", task
    for number, instruction in enumerate(tools.values(), 1):
        yield f"tool-{number}.md", instruction


def export(folder, *, role, task, tools, process="sequential"):
    """Write one new revision. Keep the returned digest outside this folder."""
    validate(role, task, tools, process)
    directory = Path(folder)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    hashes = {}
    for name, value in _files(role, task, tools):
        content = value.encode("utf8")
        with (directory / name).open("xb") as stream:
            stream.write(content)
        hashes[name] = _digest(content)
    manifest = dict(version=1, process=process, tools=list(tools), hashes=hashes)
    raw = json.dumps(manifest, indent=2, sort_keys=True).encode("utf8")
    with (directory / "manifest.json").open("xb") as stream:
        stream.write(raw)
    return _digest(raw)


def _read(directory, filename, expected):
    path = directory / filename
    if path.resolve() != path or not path.is_file():
        raise ValueError("Expected a local revision file")
    raw = path.read_bytes()
    if _digest(raw) != expected:
        raise ValueError("Instruction revision changed")
    return raw.decode("utf8")


def load(folder, *, expected):
    """Read only the verified manifest and files whose names we generate."""
    directory = Path(folder).resolve()
    manifest = json.loads(_read(directory, "manifest.json", expected))
    if manifest.get("version") != 1 or not isinstance(manifest.get("tools"), list):
        raise ValueError("Unsupported revision")
    aliases = manifest["tools"]
    names = [name for name, _ in _files(None, None, dict.fromkeys(aliases))]
    if len(names) != len(aliases) + 2 or set(names) != set(manifest["hashes"]):
        raise ValueError("Invalid tool mapping")
    role, task, *values = [_read(directory, n, manifest["hashes"][n]) for n in names]
    bundle = dict(role=role, task=task, tools=dict(zip(aliases, values)), process=manifest["process"])
    validate(**bundle)
    return bundle
