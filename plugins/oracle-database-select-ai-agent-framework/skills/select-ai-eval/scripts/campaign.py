"""Offline, paired evaluation ledger for Oracle Select AI Agent. Python 3.10+."""
import argparse
import hashlib
import json
import os
import tempfile
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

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


def validate(plan):
    require(set(plan) == {"context", "versions", "cases", "max_turns"}, "Invalid manifest")
    require(set(plan["context"]) == CONTEXT, "Incomplete comparison context")
    versions = plan["versions"]
    require(set(versions) == set(ARMS) and versions["A"] != versions["B"], "Expected two distinct revisions")
    keys = REVISION
    if any("profile" in v for v in versions.values()):
        keys = REVISION | {"profile"}
        require(all(versions["A"].get(k) == versions["B"].get(k) for k in REVISION),
                "Do not mix instruction and model changes")
    for version in versions.values():
        require(set(version) == keys, "Missing role, task or tool hash")
    for group in (plan["context"], *versions.values()):
        require(all(isinstance(h, str) and DIGEST.fullmatch(h) for h in group.values()), "Expected SHA-256 fingerprints")
    cases = plan["cases"]
    require(bool(cases) and isinstance(cases, list), "Missing cases")
    ids = set()
    for c in cases:
        require(set(c) == {"id", "family", "kind", "split"}, "Invalid case fields")
        require(type(c["id"]) is int and c["id"] > 0 and c["id"] not in ids, "Invalid or duplicate case")
        ids.add(c["id"])
        require(c["kind"] in SUCCESS and c["split"] in {"test", "holdout"}, "Invalid kind or split")
        require(isinstance(c["family"], str) and 0 < len(c["family"]) <= 80, "Invalid family")
    require(type(plan["max_turns"]) is int and plan["max_turns"] >= 2 * len(ids), "Insufficient turn allowance")
    return plan


class Campaign:
    def __init__(self, folder, plan=None):
        self.folder = Path(folder)
        path = self.folder / "plan.json"
        if plan is not None:
            validate(plan)
            self.folder.mkdir(parents=True, exist_ok=False)
            create(path, {"plan": plan, "sha256": fingerprint(plan)})
        file = read(path)
        self.plan = validate(file["plan"])
        self.sha = fingerprint(self.plan)
        require(self.sha == file["sha256"], "Campaign changed")
        self.cases = {c["id"]: c for c in self.plan["cases"]}

    def _path(self, arm, case, action):
        require(arm in ARMS and case in self.cases and type(case) is int, "Unknown run")
        return self.folder / f"{arm}-{case}.{action}.json"

    def reserve(self, arm, case, current_plan):
        require(fingerprint(validate(current_plan)) == self.sha, "Plan or context changed")
        require(not self._path(arm, case, "result").exists(), "Already completed")
        create(self._path(arm, case, "reserved"), {"plan": self.sha, "arm": arm, "case": case})

    @staticmethod
    def _validate_tools(r):
        calls = r.get("tool_calls", [])
        require(isinstance(calls, list), "Invalid tool calls")
        for call in calls:
            require(isinstance(call, dict) and set(call) == {"name", "ms"} and
                    isinstance(call["name"], str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_$#]{0,127}", call["name"]) and
                    (call["ms"] is None or type(call["ms"]) is int and call["ms"] >= 0),
                    "Invalid tool measurement")
        require(not calls or r["execution_hash"], "Tool history requires an execution")

    def _validate_result(self, r):
        require(set(r) - {"tool_calls"} == {"arm", "case", "state", "execution_hash", "verified", "ms", "route"}, "Invalid result keys")
        state = r["state"]
        require(state in STATES and type(r["verified"]) is bool, "Invalid decision")
        require((r["ms"] is None and state in UNSCORED) or
                (type(r["ms"]) is int and r["ms"] >= 0), "Invalid duration")
        self._validate_tools(r)
        require(isinstance(r["route"], str) and re.fullmatch("[A-Za-z0-9_+.-]{1,64}", r["route"]), "Invalid route")
        h = r["execution_hash"]
        require(h is None or isinstance(h, str) and DIGEST.fullmatch(h), "Invalid execution hash")
        if not r["verified"] or not h:
            require(state in UNSCORED, "Unverified turn cannot count as success")
        require(not (self.cases[r["case"]]["kind"] == "negative" and state == "supported"), "Unexpected positive in negative case")

    def _check_execution(self, result, *, register=False):
        execution = result["execution_hash"]
        if not execution:
            return
        claim = self.folder / (execution + ".used.json")
        owner = dict(arm=result["arm"], case=result["case"], plan=self.sha)
        if register:
            try:
                create(claim, owner)
                return
            except FileExistsError:
                pass  # A previous write may have stopped after claiming the execution.
        require(claim.is_file() and read(claim) == owner, "Missing or inconsistent execution claim")

    def record(self, r):
        arm, case = r["arm"], r["case"]
        require(read(self._path(arm, case, "reserved")) == {"plan": self.sha, "arm": arm, "case": case}, "Reservation mismatch")
        self._validate_result(r)
        require(not self._path(arm, case, "result").exists(), "Already completed")
        self._check_execution(r, register=True)
        create(self._path(arm, case, "result"), dict(r, plan=self.sha))

    def run_one(self, arm, case, get_manifest, invoke, verify):
        """The project owns authorization, Oracle sessions, and the evidence check."""
        snapshot = get_manifest()
        self.reserve(arm, case, snapshot)
        # If transport or verification fails, leave a reservation for reconciliation.
        reply = invoke(arm, case)
        require(fingerprint(validate(get_manifest())) == self.sha, "Context drift during evaluation")
        result = verify(arm, case, reply)
        require((result["arm"], result["case"]) == (arm, case), "Verifier returned a different case")
        self.record(result)

    def resume(self, get_manifest, reconcile):
        """Reconcile interrupted turns without inference. Return only unreserved pairs."""
        def check():
            require(fingerprint(validate(get_manifest())) == self.sha, "Context drift during recovery")

        check()
        for arm, case in self._observations()[2]:
            result = reconcile(arm, case)
            if result is None:
                continue
            require((result["arm"], result["case"]) == (arm, case), "Foreign reconciliation")
            require(result.get("execution_hash"), "Missing execution for recovery")
            check()
            self.record(result)
        check()
        _, _, waiting, pending = self._observations()
        require(not waiting, "Unresolved reservations, reconcile without retry")
        return pending

    def _observations(self):
        waiting, pending, pairs = [], [], []
        observed = {arm: [] for arm in ARMS}
        for i, case in self.cases.items():
            results = {}
            for arm in ARMS:
                reserved = self._path(arm, i, "reserved")
                path = self._path(arm, i, "result")
                if not reserved.exists():
                    require(not path.exists(), "Orphan result")
                    pending.append([arm, i])
                    continue
                require(read(reserved) == {"plan": self.sha, "arm": arm, "case": i}, "Invalid reservation")
                if not path.exists():
                    waiting.append([arm, i])
                    continue
                r = read(path)
                require(r.pop("plan") == self.sha and (r["arm"], r["case"]) == (arm, i), "Foreign result")
                self._validate_result(r)
                self._check_execution(r)
                results[arm] = r
                observed[arm].append(r)
            if len(results) == 2:
                pairs.append((case, results["A"], results["B"]))
        return observed, pairs, waiting, pending

    @staticmethod
    def _summary(records):
        times = [r["ms"] for r in records if r["ms"] is not None]
        summary = dict(states=Counter(r["state"] for r in records),
                       routes=Counter(r["route"] for r in records),
                       median_ms=statistics.median(times) if times else None)
        if any("tool_calls" in r for r in records):
            samples = defaultdict(list)
            for r in records:
                for call in r.get("tool_calls", []):
                    samples[call["name"]].append(call["ms"])
            summary["tools"] = {}
            for name, values in samples.items():
                measured = sorted(ms for ms in values if ms is not None)
                n = len(measured)
                summary["tools"][name] = dict(calls=len(values), measured=n,
                    median_ms=statistics.median(measured) if n else None,
                    p95_ms=measured[(95 * n - 1) // 100] if n else None)
        return summary

    def _groups(self, pairs):
        buckets = defaultdict(list)
        for case, a, b in pairs:
            key = case["split"], case["kind"], case["family"]
            buckets[key].append((case["id"], a, b))
        for (split, kind, family), sample in sorted(buckets.items()):
            success = SUCCESS[kind]
            valid = [(i, a["state"], b["state"]) for i, a, b in sample
                     if not {a["state"], b["state"]} & UNSCORED]
            yield dict(split=split, kind=kind, family=family, paired=len(sample), scored=len(valid),
                       comparable_successes={"A": sum(a == success for _, a, _ in valid),
                                             "B": sum(b == success for _, _, b in valid)},
                       at_risk=[i for i, a, b in sample if a["state"] == success and b["state"] in UNSCORED],
                       wins=[i for i, a, b in valid if a != success and b == success],
                       losses=[i for i, a, b in valid if a == success and b != success],
                       A=self._summary([a for _, a, _ in sample]),
                       B=self._summary([b for _, _, b in sample]))

    def report(self, *, learn=False):
        observed, pairs, waiting, pending = self._observations()
        if learn:
            return self._lessons(pairs, waiting, pending)
        groups = list(self._groups(pairs))
        complete = not waiting and not pending and all(g["scored"] == g["paired"] for g in groups)
        totals = {arm: dict(attempts=len(rs), **self._summary(rs)) for arm, rs in observed.items()}
        return dict(plan=self.sha, pending=pending, reconcile_without_retry=waiting, groups=groups, totals=totals,
                    complete=complete, regressions=[i for g in groups for i in g["losses"]])

    def _lessons(self, pairs, waiting, pending):
        """Save only transitions and case IDs. Never infer a cause from a score."""
        buckets = {}
        for case, a, b in pairs:
            success = SUCCESS[case["kind"]]
            old, new = a["state"], b["state"]
            if {old, new} & UNSCORED:
                action = "investigate"
            elif new in {"unsupported", "incorrect"}:
                action = "check_evidence"
            elif old == new == success:
                action = "protect"
            elif old == success:
                action = "recover"
            elif new == success:
                action = "replicate"
            else:
                action = "diagnose"
            key = (action, case["split"], case["family"], case["kind"], old, new, a["route"], b["route"])
            buckets.setdefault(key, []).append(case["id"])
        labels = ("action", "split", "family", "kind", "before", "after", "route_a", "route_b")
        return dict(plan=self.sha, context=self.plan["context"], versions=self.plan["versions"],
                    pending=pending, reconcile_without_retry=waiting,
                    transitions=[dict(zip(labels, key), cases=sorted(ids)) for key, ids in sorted(buckets.items())])


def replay(data):
    """Recalculate a complete campaign from adjudicated turns, without inference."""
    require(set(data) == {"plan", "observations"}, "Unexpected replay fields")
    with tempfile.TemporaryDirectory() as tmp:
        campaign = Campaign(Path(tmp) / "replay", data["plan"])
        observations = data["observations"]
        require(isinstance(observations, list) and len(observations) == 2 * len(campaign.cases),
                "Expected one observation per arm and case")
        for item in observations:
            campaign.reserve(item["arm"], item["case"], data["plan"])
            campaign.record(item)
        return dict(report=campaign.report(), learning=campaign.report(learn=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("init", "reserve", "record", "report", "learn"):
        p = sub.add_parser(action)
        p.add_argument("folder")
        if action in {"init", "reserve"}:
            p.add_argument("manifest")
        if action == "reserve":
            p.add_argument("arm", choices=ARMS)
            p.add_argument("case", type=int)
        if action == "record":
            p.add_argument("result")
    sub.add_parser("replay").add_argument("observations")
    args = parser.parse_args()
    try:
        if args.action == "replay":
            print(json.dumps(replay(read(args.observations)), indent=2))
            return
        run = Campaign(args.folder, read(args.manifest) if args.action == "init" else None)
        if args.action == "reserve":
            run.reserve(args.arm, args.case, read(args.manifest))
        elif args.action == "record":
            run.record(read(args.result))
        else:
            print(json.dumps(run.report(learn=args.action == "learn"), ensure_ascii=False, indent=2))
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
