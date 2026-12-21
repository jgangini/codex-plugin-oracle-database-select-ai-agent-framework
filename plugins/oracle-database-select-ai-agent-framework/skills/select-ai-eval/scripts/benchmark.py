"""Pair OCI model profiles under fixed instructions and score observed trials offline."""
import argparse
import json
from math import ceil
from statistics import median

from campaign import ARMS, SUCCESS, fingerprint, read, replay, require, validate
from learning import summarize


def profiles(cursor):
    """Inventory from the authorized owner, never export the raw attributes."""
    cursor.execute("""select a.profile_name,a.attribute_name,a.attribute_value
        from user_cloud_ai_profile_attributes a join user_cloud_ai_profiles p
        on p.profile_name=a.profile_name where p.status='ENABLED'
        order by a.profile_name,a.attribute_name""")
    found = {}
    for name, key, value in cursor:
        found.setdefault(name, {})[key.lower()] = value.read() if hasattr(value, "read") else value
    result = {}
    for name, attrs in found.items():
        model = attrs.pop("model", None)
        if str(attrs.get("provider")).lower() == "oci" and model:
            result[name] = dict(model=model, settings=fingerprint(attrs))
    return result


def model_plan(base, selected):
    """Pin actual profile attributes in snapshot() before and after each invocation."""
    require(set(selected) == set(ARMS), "Choose two OCI profiles")
    a, b = (selected[k] for k in ARMS)
    require(a["settings"] == b["settings"] and a["model"] != b["model"],
            "Only the model may change")
    versions = {k: dict(base["revision"], profile=fingerprint(selected[k]["model"])) for k in ARMS}
    return validate(dict(context=dict(base["context"], profiles=a["settings"]),
                         cases=base["cases"], max_turns=base["max_turns"], versions=versions))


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
    n = len(samples["A"])
    return {arm: dict(count=n, median_ms=median(ms) if n else None,
                      p95_ms=sorted(ms)[ceil(n * .95)-1] if n else None)
            for arm, ms in samples.items()}


def latency_gate(plan, trials, decision):
    times = paired_times(plan, trials)
    a, b = (times[k] for k in ARMS)
    checks = decision["checks"]
    checks["improved"] = bool(a["count"] and b["median_ms"] < a["median_ms"])
    checks["tail"] = bool(a["count"] and b["p95_ms"] <= a["p95_ms"])
    checks["complete_pairs"] = a["count"] == len(plan["cases"]) * len(trials)
    decision.update(paired=times, objective="latency", advance=all(checks.values()))


def compare(plan, models, rounds, costs=None):
    """Costs are measured totals in millionths of one declared currency, never inferred."""
    validate(plan)
    require(set(models) == set(ARMS) and all(
        isinstance(models[k], str) and models[k].strip() and
        plan["versions"][k].get("profile") == fingerprint(models[k]) for k in ARMS
    ), "Model identity changed")
    if costs is not None:
        require(set(costs) == {"currency", *ARMS} and isinstance(costs["currency"], str) and
                len(costs["currency"]) == 3 and costs["currency"].isascii() and
                costs["currency"].isalpha() and all(type(costs[k]) is int and costs[k] >= 0
                                                     for k in ARMS), "Invalid measured totals")
    trials = []
    for records in rounds:
        replay(dict(plan=plan, observations=records))
        trials.append({(r["arm"], r["case"]): r for r in records})
    decision = summarize(plan, trials)
    metrics = {}
    for arm in ARMS:
        good = bad = controls = errors = 0
        for trial in trials:
            for case in plan["cases"]:
                r = trial[arm, case["id"]]
                if case["kind"] == "negative":
                    controls += 1
                    errors += int(r["state"] in {"incorrect", "unsupported"})
                else:
                    good += int(r["state"] == "supported" and bool(r.get("tool_calls")))
                    bad += int(r["state"] in {"incorrect", "unsupported"})
        metrics[arm] = dict(model=models[arm], positive_hits=good, controls=controls,
                            control_wrong=errors, positive_total=len(plan["cases"])*len(trials)-controls,
                            precision=good/(good+bad) if good+bad else None)
    return dict(metrics=metrics, paired=paired_times(plan, trials), costs_micros=costs,
                comparison=decision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study")
    print(json.dumps(compare(**read(parser.parse_args().study)), indent=2))
