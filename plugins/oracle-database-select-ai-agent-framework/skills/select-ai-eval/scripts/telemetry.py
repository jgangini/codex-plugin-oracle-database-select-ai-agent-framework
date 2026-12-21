"""Aggregate Oracle team and client timings offline. Never print individual turns."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median

from campaign import DIGEST, require


INVOCATION = {"null_name", "invalid_tool", "input_fence", "input_joined", "quoted_name"}
_FAILURES = INVOCATION | {"execution_failed", "other"}
_LAYER = {
    "transport": "delivery", "reader_error": "reader", "service_error": "service",
    "execution_failed": "unknown", "other": "unknown", "unverified": "unverified",
    "missing_call": "invocation", "unexpected_tool": "invocation",
    "not_found": "retrieval", "no_text": "retrieval", "ambiguous": "retrieval",
    "scope": "retrieval", "abstained": "abstention", "invoked": "tool",
    "ok": "team",
    **{category: "invocation" for category in INVOCATION},
}
_PHASES = ("first_ms", "tool_ms", "last_ms")
_CLOCKS = ("team_ms", "client_ms", "server_ms")
_GAPS = {"outside_server_ms": "server_ms", "outside_team_ms": "team_ms"}


def validate(row):
    """Reject invalid measurements. Null means unavailable, not zero."""
    require(isinstance(row, dict), "Expected a timing record")
    state, reason = row.get("state"), row.get("reason")
    require(isinstance(reason, str) and (
        (state == "SUCCEEDED" and reason == "ok") or
        (state == "FAILED" and reason in _FAILURES)), "Invalid terminal result")
    diagnostic = row.get("diagnostic")
    require(diagnostic is None or (isinstance(diagnostic, str) and diagnostic in _LAYER),
            "Invalid diagnostic category")
    calls = row.get("calls")
    require(type(calls) is int and calls >= 0, "Invalid call count")
    for key in _PHASES + _CLOCKS:
        ms = row.get(key)
        require(ms is None or (type(ms) is int and ms >= 0), "Invalid elapsed time")
    phases = [row[k] for k in _PHASES if row.get(k) is not None]
    require(calls or not phases, "Tool times require a call")
    if row.get("team_ms") is not None:
        # Individual Oracle intervals are independently rounded to milliseconds.
        gap = row["team_ms"] - sum(phases)
        require(gap >= -2 and (len(phases) < len(_PHASES) or gap <= 2),
                "Tool window outside team interval")


def _distribution(values):
    values.sort()
    return dict(count=len(values), median_ms=median(values) if values else None,
                p95_ms=values[ceil(.95 * len(values)) - 1] if values else None)


def _items(records):
    require(isinstance(records, (dict, list)), "Expected a map or list of turns")
    if isinstance(records, dict):
        for key, row in records.items():
            require(isinstance(row, dict) and row.get("execution_hash", key) == key,
                    "Execution mismatch")
            yield key, row
    else:
        for row in records:
            require(isinstance(row, dict), "Invalid timing record")
            yield row.get("execution_hash"), row


def summarize(records, *additional):
    """Accept hash-keyed audits or lists of measured turns, once per execution."""
    samples = {key: [] for key in (*_PHASES, *_CLOCKS, *_GAPS)}
    seen = set()
    reasons, diagnostics, layers = Counter(), Counter(), Counter()
    with_calls = inconsistent = 0
    for source in (records, *additional):
        for key, row in _items(source):
            require(isinstance(key, str) and DIGEST.fullmatch(key) and key not in seen,
                    "Invalid or repeated execution hash")
            seen.add(key)
            validate(row)
            with_calls += row["calls"] > 0
            reason, diagnostic = row["reason"], row.get("diagnostic")
            reasons[reason] += 1
            if diagnostic:
                diagnostics[diagnostic] += 1
            # Team failure and local delivery are independent observations.
            layers[_LAYER[reason if reason != "ok" else diagnostic or reason]] += 1
            for name in _PHASES + _CLOCKS:
                if row.get(name) is not None:
                    samples[name].append(row[name])
            client = row.get("client_ms")
            if client is not None:
                bad_clock = False
                for gap, clock in _GAPS.items():
                    if row.get(clock) is None:
                        continue
                    if client < row[clock]:
                        bad_clock = True
                    else:
                        samples[gap].append(client - row[clock])
                inconsistent += bad_clock
    require(seen, "Missing measurements")
    return dict(turns=len(seen), with_calls=with_calls, reasons=dict(reasons),
                diagnostics=dict(diagnostics), layers=dict(layers), clock_conflicts=inconsistent,
                timings={k: _distribution(v) for k, v in samples.items()})


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audits", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report = summarize(*(json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
                             for p in args.audits))
    except (ValueError, OSError):
        parser.error("Invalid or unreadable audit. Check timing fields and unique executions.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
