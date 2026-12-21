"""Categorize a turn without logging prompts, provider messages or SQL."""
from audit_records import fingerprint, require
from telemetry import INVOCATION, validate_timing
from oracle_adapter import _elapsed_ms, identifier, read_value


def classify(reply, *, failure=None, expected=()):
    """Return one closed category. Only a verified history can confirm a call."""
    if failure in INVOCATION:
        return failure
    if reply.get("transport"):
        return "transport"
    if not failure and reply.get("history_issue") in {"missing_call", "unexpected_tool"}:
        return reply["history_issue"]
    if not reply.get("verified") or failure:
        return "execution_failed" if failure or reply.get("code") else "unverified"
    calls = reply.get("calls", ())
    if not calls:
        return "missing_call"
    if expected and any(name not in expected for name in calls):
        return "unexpected_tool"
    return _reader_status(reply)


def _reader_status(reply):
    if reply.get("diagnostic") in {"reader_empty", "reader_error", "error_with_sources"}:
        return "reader_error"
    if reply.get("code") or reply.get("status") == "unavailable":
        return "service_error"
    if reply.get("diagnostic") == "abstained":
        return "abstained"
    if reply.get("reason") in {"not_found", "no_text", "ambiguous", "scope"}:
        return reply["reason"]
    return "invoked"


# Interpret the terminal failure in Oracle. Do not fetch model output or infer
# the responsible component from the wrapper's generic ORA error.
_FAILURE = """
    case when h.state='FAILED' then
      case when instr(t.result,'name cannot be NULL')>0 then 'null_name'
           when instr(t.result,'Invalid tool')>0 and instr(t.result,'```')>0 then 'input_fence'
           when instr(t.result,'Invalid tool')>0 and instr(t.result,'Action Input:')>0 then 'input_joined'
           when instr(t.result,'Invalid tool')>0 and instr(t.result,'`')>0 then 'quoted_name'
           when instr(t.result,'Invalid tool')>0 then 'invalid_tool'
           else 'execution_failed' end
    end
"""


def measure(cursor, team, execution, *, diagnostic=None, client_ms=None, server_ms=None):
    """Measure one execution in its owner's session, without reading input text.

    The tool window spans the first start through the last finish. For multiple
    calls this includes the intervening time, and never sums overlapping calls.
    """
    if not execution:
        return None
    cursor.execute(f"""
        select h.team_exec_id,h.state,h.start_date,h.end_date,
               coalesce(x.calls,0),x.first_call,x.last_call,{_FAILURE}
        from user_ai_agent_team_history h
        left join user_ai_agent_task_history t
          on t.team_exec_id=h.team_exec_id and h.state='FAILED' and t.state='FAILED'
        left join (
          select team_exec_id,count(*) calls,
                 case when count(start_date)=count(*) then min(start_date) end first_call,
                 case when count(end_date)=count(*) then max(end_date) end last_call
          from user_ai_agent_tool_history
          where team_exec_id=:execution
          group by team_exec_id
        ) x on x.team_exec_id=h.team_exec_id
        where h.team_name=:team and h.team_exec_id=:execution""",
        team=identifier(team), execution=execution)
    rows = cursor.fetchall()
    if len(rows) != 1:
        return None
    eid, state, start, end, calls, first, last, failure = rows[0]
    if eid != execution or state not in {"FAILED", "SUCCEEDED"}:
        return None
    times = [t for t in (start, first, last, end) if t is not None]
    require(times == sorted(times), "Inconsistent Oracle timestamps")
    result = dict(execution_hash=fingerprint(eid), state=state, reason=failure or "ok",
                  calls=calls, first_ms=_elapsed_ms(start, first), tool_ms=_elapsed_ms(first, last),
                  last_ms=_elapsed_ms(last, end), team_ms=_elapsed_ms(start, end),
                  diagnostic=diagnostic, client_ms=client_ms, server_ms=server_ms)
    validate_timing(result)
    return result


def terminal(cursor, team, matches, *, with_timing=False):
    """Owner session. Bind one isolated team and require an exact project correlation."""
    cursor.execute(f"""
        select h.team_exec_id,h.state,t.input,{_FAILURE}
        from user_ai_agent_team_history h
        join user_ai_agent_task_history t on t.team_exec_id=h.team_exec_id
        where h.team_name=:team""", team=identifier(team))
    found = [(eid, state, why) for eid, state, text, why in cursor
             if matches(read_value(text)) is True]
    if len(found) != 1:
        return None
    eid, state, why = found[0]
    if not eid or state not in {"FAILED", "SUCCEEDED"}:
        return None
    record = dict(execution_hash=fingerprint(eid), state=state, failure=why)
    if with_timing:
        record["timing"] = measure(cursor, team, eid)
    return record


def reconcile(result, evidence):
    """Attach a missing execution hash only to a compatible final observation."""
    if not evidence or evidence["state"] not in {"FAILED", "SUCCEEDED"}:
        return None
    require(result.get("execution_hash") in (None, evidence["execution_hash"]), "Execution mismatch")
    if evidence["state"] == "FAILED":
        require(result["state"] in {"error", "unverified"} and not result["verified"], "Conflicting failure")
    return dict(result, execution_hash=evidence["execution_hash"])
