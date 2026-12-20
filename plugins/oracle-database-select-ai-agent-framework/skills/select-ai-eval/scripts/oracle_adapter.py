"""Oracle DB-API adapter. The application owns its session and its permissions."""
import json
import re


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_$#]{0,127}", value):
        raise ValueError("Use a simple Oracle identifier")
    return value.upper()


def read_value(value):
    return value.read() if hasattr(value, "read") else value


def catalog(cursor):
    """Read only names and status. Do not export prompts or profile attributes."""
    tables = {
        "profiles": ("user_cloud_ai_profiles", "profile_name"),
        "teams": ("user_ai_agent_teams", "agent_team_name"),
        "agents": ("user_ai_agents", "agent_name"),
        "tasks": ("user_ai_agent_tasks", "task_name"),
        "tools": ("user_ai_agent_tools", "tool_name"),
    }
    result = {}
    for key, (view, column) in tables.items():
        cursor.execute(f"select {column},status from {view} order by 1")
        result[key] = cursor.fetchall()
    return result


def graphs(cursor):
    cursor.execute("select object_name,status from user_objects "
                   "where object_type='PROPERTY GRAPH' order by object_name")
    return cursor.fetchall()


def _allowed_tools(names):
    if names is None:
        return None
    if not isinstance(names, (list, tuple, set, frozenset)) or not names:
        raise ValueError("Provide the allowed tools for this case or omit the constraint")
    return {identifier(name) for name in names}


def history(cursor, team, execution, *, owner=None, expected_tools=None):
    """Read DBA history only for an explicitly scoped, authorized cross-schema operator."""
    return _history(cursor, team, execution, owner, _allowed_tools(expected_tools))


def _elapsed_ms(start, end):
    if start is None or end is None or end < start:
        return None
    return round((end - start).total_seconds() * 1000)


def _history(cursor, team, execution, owner, expected_tools):
    if not execution:
        return {"verified": False, "calls": [], "tool_calls": [], "history_issue": None}
    view = "dba" if owner else "user"
    scope = " and t.team_owner=:owner" if owner else ""
    params = {"team": identifier(team), "execution": execution}
    if owner:
        params["owner"] = identifier(owner)
    cursor.execute(f"""select t.state,h.tool_name,h.start_date,h.end_date from {view}_ai_agent_team_history t
        left join {view}_ai_agent_tool_history h on t.team_exec_id=h.team_exec_id
        where t.team_name=:team and t.team_exec_id=:execution{scope} order by h.start_date""", params)
    return _verify_history(cursor.fetchall(), expected_tools)


def _verify_history(rows, expected_tools):
    verified = bool(rows) and all(state == "SUCCEEDED" for state, *_ in rows)
    issue = None
    if verified and expected_tools is not None:
        if any(not name for _, name, *_ in rows):
            issue = "missing_call"
        elif any(name not in expected_tools for _, name, *_ in rows):
            issue = "unexpected_tool"
    calls = [dict(name=name, ms=_elapsed_ms(start, end)) for _, name, start, end in rows if name]
    return dict(verified=verified and not issue, history_issue=issue,
                calls=[call["name"] for call in calls], tool_calls=calls)


def invoke(cursor, question, team, *, authorized, wrapper=None, owner=None, expected_tools=None):
    """Use an existing project ASK(question, thread, consent, team) or native RUN_TEAM."""
    if authorized is not True or not question.strip():
        raise ValueError("An authorized scope and a nonempty question are required")
    import oracledb
    team = identifier(team)
    if owner is not None:
        owner = identifier(owner)
    allowed = _allowed_tools(expected_tools)
    if wrapper:
        parts = wrapper.split(".")
        if len(parts) not in (2, 3):
            raise ValueError("Expected [schema.]package.function")
        fn = ".".join(identifier(v) for v in parts)
        answer = json.loads(read_value(cursor.callfunc(fn, oracledb.DB_TYPE_CLOB,
                                                       [question, None, "Y", team])))
        if answer.get("team") and answer["team"] != team:
            raise ValueError("Unexpected team")
        if answer.get("executionId") and answer.get("team") != team:
            raise ValueError("Execution without expected team")
    else:
        if owner:
            raise ValueError("Use the owning schema for direct RUN_TEAM")
        output = cursor.var(oracledb.DB_TYPE_CLOB)
        execution = cursor.var(str, size=256)
        cursor.execute("""begin :output := dbms_cloud_ai_agent.run_team(
             team_name=>:team,user_prompt=>:prompt,team_exec_id=>:execution); end;""",
             output=output, team=team, prompt=question, execution=execution)
        answer = dict(team=team, executionId=execution.getvalue(), text=read_value(output.getvalue()))
    answer.update(_history(cursor, team, answer.get("executionId"), owner, allowed))
    return answer
