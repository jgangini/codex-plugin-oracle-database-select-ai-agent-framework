"""Bounded A/B campaigns with repeated pilots and explicit promotion to a full test."""
from pathlib import Path

from benchmark import latency_gate
from experience import remember
from campaign import SUCCESS, UNSCORED, ARMS, Campaign, create, fingerprint, read, require, validate
from learning import summarize


def _policy(plan, ids, repetitions, budget, stage):
    validate(plan)
    require(type(repetitions) is int and repetitions >= 2, "Invalid repetitions")
    require(ids and all(type(i) is int for i in ids) and len(ids) == len(set(ids)), "Invalid pilot IDs")
    tests = {c["id"] for c in plan["cases"] if c["split"] == "test"}
    require(set(ids) <= tests, "Unknown or held-out pilot cases")
    require(stage in {"pilot", "full"}, "Invalid stage")
    require("turns" in budget and set(budget) <= {"turns", "calls", "micros"}, "Invalid budget")
    turns = len(ids) * repetitions * len(ARMS)
    if stage == "full":
        turns += len(plan["cases"]) * len(ARMS)
    for unit, limit in budget.items():
        if unit == "turns":
            require(type(limit) is int and turns <= limit, "Turn budget exceeded")
        else:
            require(isinstance(limit, list) and len(limit) == 2 and
                    all(type(n) is int and n > 0 for n in limit), "Expected [total, per-turn ceiling]")
            require(turns * limit[1] <= limit[0], "Cumulative budget exceeded")


def _collect(ledger):
    observed, _, waiting, pending = ledger._observations()
    require(not waiting and not pending, "Partial trial")
    return {(a, r["case"]): r for a in ARMS for r in observed[a]}


def _open_trial(folder, plan):
    marker = folder.with_suffix(".started.json")
    sealed = (folder / "lesson.json").exists() or (folder.name.startswith("pilot-") and
                                                 (folder.parent / "lesson.json").exists())
    if not marker.exists():
        require(not sealed and not folder.exists(), "Missing trial marker")
        create(marker, {"plan": fingerprint(plan)})
        ledger = Campaign(folder, plan)
    else:
        require(read(marker) == {"plan": fingerprint(plan)}, "Trial marker changed")
        ledger = Campaign(folder)
    require(ledger.sha == fingerprint(plan), "Trial changed")
    return ledger, sealed


def _regression(case, a, b):
    success = SUCCESS[case["kind"]]
    missing = not b["verified"] or not b.get("tool_calls")
    return (b["state"] in UNSCORED | {"incorrect", "unsupported"} or
            (a["state"] == success and b["state"] != success) or
            (missing and (case["kind"] != "negative" or bool(a.get("tool_calls")))))


def _partial(ledger):
    observed, pairs, waiting, pending = ledger._observations()
    require(not waiting and len(pairs)*2 == sum(map(len, observed.values())), "Incomplete pair")
    return {(a, r["case"]): r for a in ARMS for r in observed[a]}


def _execute(folder, plan, get_plan, execute, reconcile, index, stop=False):
    ledger, sealed = _open_trial(folder, plan)
    if sealed:
        return _collect(ledger)
    if stop and (folder / "stopped.json").exists():
        return _partial(ledger)
    pending = ledger.resume(get_plan, lambda a, i: reconcile(index, a, i))
    for position, case in enumerate(plan["cases"]):
        arms = ARMS if (position + index) % 2 == 0 else reversed(ARMS)
        i = case["id"]
        for arm in arms:
            if [arm, i] in pending:
                ledger.run_one(arm, i, get_plan, lambda a, j: execute(index, a, j), lambda a, j, r: r)
        if stop and _regression(case, *(read(ledger._path(a, i, "result")) for a in ARMS)):
            return _partial(ledger)
    return _collect(ledger)


def _remember(folder, summary, name="lesson.json"):
    path = folder / name
    if path.exists():
        require(read(path) == summary, "Learning record changed")
    else:
        create(path, summary)


def run(folder, *, plan, pilot_ids, repetitions, budget, stage, snapshot,
        execute, reconcile, authorized, hypothesis, objective="accuracy",
        stop_on_regression=False, archive=None):
    """Run through the requested stage. The project supplies verified verdicts and bounds."""
    require(authorized is True, "Explicit authorization required")
    require(isinstance(hypothesis, str) and hypothesis.strip(), "Missing hypothesis")
    pilot_ids = list(pilot_ids)
    _policy(plan, pilot_ids, repetitions, budget, stage)
    folder = Path(folder)
    frozen = fingerprint(plan)
    spec = dict(plan=frozen, pilot=pilot_ids, repetitions=repetitions, budget=budget,
                hypothesis=fingerprint(hypothesis))
    require(objective in ("accuracy", "latency") and type(stop_on_regression) is bool, "Invalid policy")
    if objective != "accuracy" or stop_on_regression:
        spec.update(objective=objective, stop_on_regression=stop_on_regression)

    def score(current_plan, rounds, phase):
        decision = summarize(current_plan, rounds)
        if objective == "latency":
            latency_gate(current_plan, rounds, decision)
        if archive is not None:
            evidence = fingerprint([[r["execution_hash"] for _, r in sorted(t.items())] for t in rounds])
            remember(archive, spec, decision, evidence, phase)
        return decision

    if not folder.exists():
        folder.mkdir(parents=True, mode=0o700)
        create(folder / "study.json", spec)
    require(read(folder / "study.json") == spec, "Study settings changed")

    def current():
        require(fingerprint(validate(snapshot())) == frozen == fingerprint(plan), "Study context changed")
        return plan

    def subset():
        return dict(current(), cases=[c for c in plan["cases"] if c["id"] in pilot_ids],
                    max_turns=len(pilot_ids) * len(ARMS))

    pilot = subset()
    trials = [_execute(folder / f"pilot-{i}", pilot, subset, execute, reconcile, i)
              for i in range(repetitions)]
    decision = score(pilot, trials, "pilot")
    _remember(folder, dict(spec=spec, pilot=decision))
    result = dict(pilot=decision)
    if stage == "full" and decision["advance"]:
        final = _execute(folder / "full", plan, current, execute, reconcile, repetitions, stop_on_regression)
        prior = {r["execution_hash"] for t in trials for r in t.values() if r["execution_hash"]}
        require(not any(r["execution_hash"] in prior for r in final.values()), "Reused pilot evidence")
        ids = {i for _, i in final}
        subset_plan = dict(plan, cases=[c for c in plan["cases"] if c["id"] in ids])
        complete = len(ids) == len(plan["cases"])
        key = "full" if complete else "stopped"
        result[key] = score(subset_plan, [final], key)
        if complete:
            _remember(folder / "full", result[key])
        else:
            result["remaining_pairs"] = len(plan["cases"]) - len(ids)
            _remember(folder / "full", result[key], name="stopped.json")
    return result
