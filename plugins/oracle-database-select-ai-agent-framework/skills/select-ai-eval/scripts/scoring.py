"""Compare observed outcomes under one fixed objective."""
from collections import Counter

from audit_records import ARMS, SUCCESS, UNSCORED, distribution, fingerprint, require


def paired_times(plan, trials):
    samples = {arm: [] for arm in ARMS}
    for trial in trials:
        for case in plan["cases"]:
            pair = [trial[a, case["id"]] for a in ARMS]
            if all(r["verified"] and r["state"] == SUCCESS[case["kind"]] and
                   (case["kind"] == "negative" or r.get("tool_calls")) and
                   r["ms"] is not None for r in pair):
                for arm, r in zip(ARMS, pair):
                    samples[arm].append(r["ms"])
    return {arm: distribution(ms) for arm, ms in samples.items()}


def latency_gate(plan, trials, decision):
    times = paired_times(plan, trials)
    a, b = (times[k] for k in ARMS)
    checks = decision["checks"]
    checks["improved"] = bool(a["count"] and b["median_ms"] < a["median_ms"])
    checks["tail"] = bool(a["count"] and b["p95_ms"] <= a["p95_ms"])
    checks["complete_pairs"] = a["count"] == len(plan["cases"]) * len(trials)
    decision.update(paired=times, objective="latency", advance=all(checks.values()))


def summarize(plan, trials, *, objective="accuracy"):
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
    decision = dict(plan=fingerprint(plan), context=plan["context"], versions=plan["versions"],
                    repetitions=len(trials), totals=totals, cases=cases,
                    gains=gains, losses=losses, at_risk=risks, checks=checks, advance=all(checks.values()))
    require(objective in ("accuracy", "latency"), "Unknown objective")
    if objective == "latency":
        latency_gate(plan, trials, decision)
    return decision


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


def _calls_preserved(case, a, b):
    required = case["kind"] != "negative" or (a["verified"] and a.get("tool_calls"))
    return not required or bool(b["verified"] and b.get("tool_calls"))


def regression(case, a, b):
    success = SUCCESS[case["kind"]]
    return (b["state"] in UNSCORED | {"incorrect", "unsupported"} or
            (a["state"] == success and b["state"] != success) or
            not _calls_preserved(case, a, b))


def _case(case, trials):
    i = case["id"]
    success = SUCCESS[case["kind"]]
    variants = {arm: [trial[arm, i] for trial in trials] for arm in ARMS}
    pairs = [(a["state"], b["state"]) for a, b in zip(*variants.values())]
    preserved = all(_calls_preserved(case, a, b) for a, b in zip(variants["A"], variants["B"]))
    return dict(id=i, split=case["split"], kind=case["kind"], calls_preserved=preserved,
                gained=any(a != success and b == success for a, b in pairs),
                lost=any(a == success and b != success for a, b in pairs),
                at_risk=any(a == success and b in UNSCORED for a, b in pairs),
                **{arm: _arm(rs, success) for arm, rs in variants.items()})
