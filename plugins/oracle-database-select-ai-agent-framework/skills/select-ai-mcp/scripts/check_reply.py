"""Classify an offline AI Document Analyzer result without echoing its contents."""
import json
import sys


def text(value):
    return isinstance(value, str) and bool(value.strip())


def positive_integer(value):
    return type(value) is int and value > 0


def payload(result):
    """Accept the decoded object or a single MCP text block containing JSON."""
    if not isinstance(result, dict):
        raise ValueError
    if "content" not in result and "isError" not in result:
        return result
    blocks = result.get("content")
    if not (isinstance(blocks, list) and len(blocks) == 1 and isinstance(blocks[0], dict)
            and blocks[0].get("type") == "text" and text(blocks[0].get("text"))):
        raise ValueError
    body = blocks[0]["text"]
    if type(result.get("isError", False)) is not bool:
        raise ValueError
    if result.get("isError"):
        if "HTTP 401" in body or "ADB-00015" in body:
            return {"status": "unauthenticated"}
        return {"status": "tool_error"}
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError
    return data


def evidence(data, rows):
    claims = data.get("claims")
    if not isinstance(claims, list) or not claims:
        return "missing_claims"
    for row in rows:
        if not text(row.get("filename")) or not positive_integer(row.get("page")):
            return "missing_citation"
    for claim in claims:
        if not isinstance(claim, dict) or not text(claim.get("text")):
            return "missing_claims"
        index = claim.get("source")
        if not positive_integer(index) or index > len(rows):
            return "invalid_reference"
    return "document_sources"


def catalog(names):
    if not isinstance(names, list):
        return "invalid_catalog"
    if not all(text(n) and n == n.strip() and n != "*" for n in names):
        return "invalid_catalog"
    if len(names) != len(set(names)):
        return "invalid_catalog"
    if not names:
        return "no_teams"
    return "single_team" if len(names) == 1 else "choose_team"


def team_answer(data, team):
    if team == "*":
        if data.get("status") == "teams":
            return catalog(data.get("teams"))
        return "unexpected_result"
    if data.get("status") != "sources":
        return "unexpected_result"
    if data.get("team") != team:
        return "team_mismatch"
    if not text(data.get("executionId")):
        return "missing_execution"
    rows = data.get("rows")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return "invalid_rows"
    if data.get("metric") == "sql":
        return "sql_rows"
    if data.get("metric") == "evidence":
        return evidence(data, rows)
    return "unexpected_result"


def classify(tool, result, team=None):
    """The expected team must come from the request, never from the response."""
    data = payload(result)
    status = data.get("status")
    if data.get("code") == "ADB-00015":
        return "unauthenticated"
    if status in ("denied", "invalid", "unavailable", "consent", "unclear", "stale",
                  "activated", "unauthenticated", "tool_error"):
        return status
    if tool == "READ_DOCUMENT" and team is None and "status" not in data:
        if text(data.get("file")) and positive_integer(data.get("page")) and text(data.get("text")):
            return "document_page"
        return "missing_citation"
    if tool != "ASK_TEAM" or not text(team):
        return "unexpected_result"
    return team_answer(data, team)


if __name__ == "__main__":
    try:
        code = classify(**json.load(sys.stdin))
    except (ValueError, TypeError, RecursionError):
        code = "invalid_input"
    print(code)
    sys.exit(0 if code in ("document_page", "document_sources", "sql_rows",
                           "single_team", "choose_team") else 1)
