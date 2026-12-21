"""Learn from complete, scored trials without storing questions or completions."""
import argparse
import json
from pathlib import Path

from campaign import create, fingerprint, read, replay, require
from scoring import summarize


def from_replay(payload):
    """Revalidate the legacy ledger before using it as the source for a pilot."""
    replay(payload)
    trial = {(r["arm"], r["case"]): r for r in payload["observations"]}
    plan = payload["plan"]
    return summarize(plan, [trial])


def targets(report, plan, *, controls=(), require_failure=True):
    """Choose prior candidate errors and passing controls. Never tune on held-out cases."""
    for key in ("cases", "corpus", "access"):
        require(plan["context"][key] == report["context"][key], "Source changed")
    index = {c["id"]: c for c in report["cases"] if c["split"] == "test"}
    failures = {i for i, c in index.items()
                if c["B"]["unscored"] or c["B"]["wrong"] or c["lost"] or c["B"]["variable"] or not c["calls_preserved"]}
    require(all(i in index and index[i]["B"]["success"] for i in controls), "Invalid control")
    ids = failures.union(controls)
    require((failures or not require_failure) and ids and ids <= {c["id"] for c in plan["cases"] if c["split"] == "test"}, "No eligible pilot")
    return sorted(ids)


def representative(report, plan, *, per_group=1):
    """Keep previous failures plus deterministic positive and negative controls by family."""
    require(type(per_group) is int and per_group > 0, "Invalid group size")
    prior = {c["id"]: c for c in report["cases"] if c["split"] == "test"}
    groups = {}
    for case in plan["cases"]:
        i = case["id"]
        if case["split"] == "test" and i in prior:
            c = prior[i]
            if c["B"]["success"] == report["repetitions"] and c["calls_preserved"]:
                groups.setdefault((case["family"], case["kind"]), []).append(i)
    controls = {i for ids in groups.values() for i in sorted(ids, key=fingerprint)[:per_group]}
    return targets(report, plan, controls=controls, require_failure=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    lesson = from_replay(read(args.observations))
    create(args.output, lesson)
    print(json.dumps({k: lesson[k] for k in ("gains", "losses", "at_risk")}))
