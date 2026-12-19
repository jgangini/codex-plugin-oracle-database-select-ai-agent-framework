"""Check a redacted, project-attested pair of isolation and revocation probes."""
import json
import re
import sys


def check_member(probe, expected):
    if not isinstance(probe, dict) or set(probe) != {
            "visible", "status", "count", "execution_hash", "history_verified",
            "same_session_after_revoke", "after_revoke"}:
        raise ValueError("Invalid member evidence")
    if probe["visible"] is not True or probe["status"] != "succeeded":
        raise ValueError("Expected successful authorized execution")
    if type(probe["count"]) is not int or probe["count"] != expected:
        raise ValueError("Isolation not demonstrated")
    execution = probe["execution_hash"]
    if (probe["history_verified"] is not True or not isinstance(execution, str)
            or not re.fullmatch("[0-9a-f]{64}", execution)):
        raise ValueError("Execution history not verified")
    if probe["same_session_after_revoke"] is not True or probe["after_revoke"] != "denied":
        raise ValueError("Revocation not demonstrated")
    return execution


def check(report):
    if not isinstance(report, dict) or set(report) != {"owner", "peer", "outsider"}:
        raise ValueError("Expected two members and an outsider")
    if check_member(report["owner"], 1) == check_member(report["peer"], 0):
        raise ValueError("Expected distinct executions")
    other = report["outsider"]
    if not isinstance(other, dict) or set(other) != {"visible", "status"} or (
            other["visible"] is not False or other["status"] != "denied"):
        raise ValueError("Check explicit denial for the outsider")
    return "Recorded checks consistent. This does not attest to a live deployment."


if __name__ == "__main__":
    try:
        print(check(json.load(sys.stdin)))
    except ValueError as error:
        sys.exit(str(error))
