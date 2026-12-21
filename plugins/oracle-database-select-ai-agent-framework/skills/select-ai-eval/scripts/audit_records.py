"""Small private JSON records shared by the ledger, history and offline reports."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from statistics import median

ARMS = ("A", "B")
SUCCESS = {"answer": "supported", "negative": "abstained", "identifier": "supported"}
UNSCORED = {"error", "unverified", "review"}
STATES = {"supported", "incorrect", "unsupported", "abstained", "clarify"} | UNSCORED
CONTEXT = {"cases", "corpus", "access", "profiles", "retrieval", "bindings", "scorer"}
REVISION = {"role", "task", "tool"}
DIGEST = re.compile(r"[a-f0-9]{64}")


def require(test, problem):
    if not test:
        raise ValueError(problem)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def create(path, obj):
    # Publish only complete JSON. An exclusive link never replaces a competing record.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with staging.open("w", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.link(staging, path)
    finally:
        staging.unlink(missing_ok=True)


def fingerprint(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def distribution(values):
    values = sorted(values)
    return dict(count=len(values), median_ms=median(values) if values else None,
                p95_ms=values[(95 * len(values) - 1) // 100] if values else None)
