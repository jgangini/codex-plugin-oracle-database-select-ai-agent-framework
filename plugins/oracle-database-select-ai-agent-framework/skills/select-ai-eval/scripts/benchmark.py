"""Pair OCI model profiles under fixed instructions and score observed trials offline."""
import argparse
import json

from campaign import ARMS, fingerprint, read, replay, require, validate
from scoring import paired_times, summarize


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


def _validate_costs(costs):
    if costs is not None:
        require(set(costs) == {"currency", *ARMS} and isinstance(costs["currency"], str) and
                len(costs["currency"]) == 3 and costs["currency"].isascii() and
                costs["currency"].isalpha() and all(type(costs[k]) is int and costs[k] >= 0
                                                     for k in ARMS), "Invalid measured totals")


def _metrics(model, arm, cases, trials):
    controls = errors = good = bad = 0
    for trial in trials:
        for case in cases:
            r = trial[arm, case["id"]]
            wrong = r["state"] in {"incorrect", "unsupported"}
            if case["kind"] == "negative":
                controls += 1
                errors += wrong
            else:
                good += r["state"] == "supported" and bool(r.get("tool_calls"))
                bad += wrong
    return dict(model=model, positive_hits=good, controls=controls,
                control_wrong=errors, positive_total=len(cases)*len(trials)-controls,
                precision=good/(good+bad) if good+bad else None)


def compare(plan, models, rounds, costs=None, *, objective="accuracy"):
    """Costs are measured totals in millionths of one declared currency, never inferred."""
    validate(plan)
    require(set(models) == set(ARMS) and all(
        isinstance(models[k], str) and models[k].strip() and
        plan["versions"][k].get("profile") == fingerprint(models[k]) for k in ARMS
    ), "Model identity changed")
    _validate_costs(costs)
    trials = []
    for records in rounds:
        replay(dict(plan=plan, observations=records))
        trials.append({(r["arm"], r["case"]): r for r in records})
    decision = summarize(plan, trials, objective=objective)
    metrics = {a: _metrics(models[a], a, plan["cases"], trials) for a in ARMS}
    return dict(metrics=metrics, paired=decision.get("paired") or paired_times(plan, trials), costs_micros=costs,
                comparison=decision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study")
    print(json.dumps(compare(**read(parser.parse_args().study)), indent=2))
