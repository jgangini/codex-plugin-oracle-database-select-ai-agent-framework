"""Learn from complete, scored trials without storing questions or completions."""
import argparse
import json
from collections import Counter
from pathlib import Path

from campaign import ARMS, SUCCESS, UNSCORED, create, fingerprint, read, replay, require


def summarize(plan, trials):
    """Compare user-visible outcomes including failures, separately from scored pairs."""
    expected = {(arm, c["id"]) for c in plan["cases"] for arm in ARMS}
    require(trials and all(set(t) == expected for t in trials), "Incomplete trial")
    hashes = [r["execution_hash"] for t in trials for r in t.values() if r["execution_hash"]]
    require(len(set(hashes)) == len(hashes), "Repeated execution across trials")
    cases = [_case(c, trials) for c in plan["cases"]]
    losses = [c["id"] for c in cases if c["lost"]]
    gains = [c["id"] for c in cases if c["gained"]]
    risks = [c["id"] for c in cases if c["at_risk"]]
    totals = {a: dict(sum_counts(c[a] for c in cases)) for a in ARMS}
    a, b = totals["A"], totals["B"]
    checks = dict(improved=b["success"] > a["success"], protected=not losses,
                  invocations=all(c["calls_preserved"] for c in cases),
                  no_errors=not b["unscored"], no_wrong=not b["wrong"],
                  stable=len(trials) >= 2 and all(not c["B"]["variable"] for c in cases))
    return dict(plan=fingerprint(plan), context=plan["context"], versions=plan["versions"],
                repetitions=len(trials), totals=totals, cases=cases,
                gains=gains, losses=losses, at_risk=risks, checks=checks, advance=all(checks.values()))


def sum_counts(records):
    counts = Counter()
    for record in records:
        counts.update(record)
    return counts


def _arm(records, success):
    states = Counter(r["state"] for r in records)
    signatures = {(r["state"], r["verified"], r["route"],
                   tuple(t["name"] for t in r.get("tool_calls", ()))) for r in records}
    return dict(success=states[success], unscored=sum(states[s] for s in UNSCORED),
                invoked=sum(bool(r["verified"] and r.get("tool_calls")) for r in records),
                wrong=states["incorrect"] + states["unsupported"], variable=int(len(signatures) > 1))


def _case(case, trials):
    i = case["id"]
    success = SUCCESS[case["kind"]]
    variants = {arm: [trial[arm, i] for trial in trials] for arm in ARMS}
    pairs = [(a["state"], b["state"]) for a, b in zip(*variants.values())]
    preserved = all(b["verified"] and b.get("tool_calls")
                    for a, b in zip(variants["A"], variants["B"])
                    if case["kind"] != "negative" or (a["verified"] and a.get("tool_calls")))
    return dict(id=i, split=case["split"], kind=case["kind"], calls_preserved=preserved,
                gained=any(a != success and b == success for a, b in pairs),
                lost=any(a == success and b != success for a, b in pairs),
                at_risk=any(a == success and b in UNSCORED for a, b in pairs),
                **{arm: _arm(rs, success) for arm, rs in variants.items()})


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
