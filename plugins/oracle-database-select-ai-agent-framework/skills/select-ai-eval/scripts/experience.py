"""Append only aggregate decisions. No raw inputs, routes or per-case data."""
from pathlib import Path

from audit_records import create, fingerprint, read, require


def remember(directory, spec, decision, evidence, stage):
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    revision = decision["versions"]
    key = fingerprint([spec, stage, evidence])
    record = dict(study=key, stage=stage, context=fingerprint(decision["context"]),
                  hypothesis=spec["hypothesis"], objective=spec.get("objective", "accuracy"),
                  revisions={a: fingerprint(revision[a]) for a in revision},
                  repetitions=decision["repetitions"], cases=len(decision["cases"]),
                  totals=decision["totals"], checks=decision["checks"],
                  passed=decision["advance"] and stage != "stopped")
    if "paired" in decision:
        record["paired"] = decision["paired"]
    path = directory / (key + ".lesson.json")
    if path.exists():
        require(read(path) == record, "Conflicting lesson")
    else:
        create(path, record)
    return key


def history(directory, context=None):
    """Across contexts show aggregate outcomes only. Never apply a prior decision."""
    entries = []
    for path in sorted(Path(directory).glob("*.lesson.json")):
        row = read(path)
        require(path.name == row["study"] + ".lesson.json", "Unexpected record")
        if context is None or row["context"] == fingerprint(context):
            entries.append(row)
    return entries
