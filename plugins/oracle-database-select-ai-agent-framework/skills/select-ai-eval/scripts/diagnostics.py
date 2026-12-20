"""Categorize a turn without logging prompts, provider messages or SQL."""
from campaign import fingerprint, require
from oracle_adapter import identifier, read_value


def classify(reply, *, failure=None, expected=()):
    """Return one closed category. Only a verified history can confirm a call."""
    if failure in {"null_name", "invalid_tool", "input_fence", "input_joined", "quoted_name"}:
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


def terminal(cursor, team, matches):
    """Owner session. Bind one isolated team and require an exact project correlation."""
    cursor.execute("""
        select h.team_exec_id,h.state,t.input,
          case when instr(t.result,'Invalid qualified name - name cannot be NULL')>0 then 'null_name'
               when instr(t.result,'Invalid tool')>0 and instr(t.result,'Action Input:')>0
                 then case when instr(t.result,'```')>0 then 'input_fence' else 'input_joined' end
               when instr(t.result,'Invalid tool')>0 and instr(t.result,'`')>0 then 'quoted_name'
               when instr(t.result,'Invalid tool')>0 then 'invalid_tool'
               when h.state='FAILED' then 'execution_failed' end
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
    return dict(execution_hash=fingerprint(eid), state=state, failure=why)


def reconcile(result, evidence):
    """Attach a missing execution hash only to a compatible final observation."""
    if not evidence or evidence["state"] not in {"FAILED", "SUCCEEDED"}:
        return None
    require(result.get("execution_hash") in (None, evidence["execution_hash"]), "Execution mismatch")
    if evidence["state"] == "FAILED":
        require(result["state"] in {"error", "unverified"} and not result["verified"], "Conflicting failure")
    return dict(result, execution_hash=evidence["execution_hash"])
