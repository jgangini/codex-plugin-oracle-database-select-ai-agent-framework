"""Recover interrupted owner-side trials without resending or grading missing replies."""
from pathlib import Path
import re

from campaign import ARMS, Campaign, create, fingerprint, read, require, validate
from diagnostics import reconcile, terminal
from sandbox import Sandbox, _cleanup, _owner, _verify


def _identity(cursor):
    cursor.execute("""select sys_context('USERENV','DB_UNIQUE_NAME'),
         sys_context('USERENV','CON_NAME'),sys_context('USERENV','SESSION_USER'),
         sys_context('USERENV','CURRENT_SCHEMA') from dual""")
    row = cursor.fetchone()
    require(row and all(row) and row[2] == row[3], "Connect as the schema owner")
    return fingerprint(row)


def _scope(run):
    if isinstance(run, Campaign):
        folder = run.folder
        require(Campaign(folder).sha == run.sha == fingerprint(run.plan), "Campaign changed")
        return fingerprint([str(folder.resolve()), run.sha]), run.sha
    folder = Path(run)
    study = read(folder / "study.json")
    return fingerprint([str(folder.resolve()), study]), study["plan"]


def _ledgers(run):
    if isinstance(run, Campaign):
        return [(0, run)]
    folder = Path(run)
    study = read(folder / "study.json")
    trials = []
    for index in range(study["repetitions"] + 1):
        name = "full" if index == study["repetitions"] else f"pilot-{index}"
        marker = folder / (name + ".started.json")
        path = folder / name
        if marker.exists() or path.exists():
            ledger = Campaign(path)
            require(index == len(trials) and read(marker) == {"plan": ledger.sha}, "Trial marker changed")
            trials.append((index, ledger))
    require(trials, "Missing initial trial")
    return trials


def _binding(env):
    return fingerprint([env._entries, env.owned])


def checkpoint(path, run, envs):
    """Seal one private receipt before inference. Explicit retirement now owns cleanup."""
    require(set(envs) == set(ARMS), "Both trials required")
    scope, _ = _scope(run)
    owner = _identity(envs["A"].cursor)
    teams = {}
    for arm, env in envs.items():
        require(_identity(env.cursor) == owner and env._made == env.owned, "Unexpected owner or objects")
        env.verify()
        require(all(_owner(env.cursor, *key) == env._marker for key in env.owned),
                "Temporary marker changed")
        teams[arm] = dict(tag=env.tag, marker=env._marker, binding=_binding(env))
    require(teams["A"]["tag"] != teams["B"]["tag"], "Expected distinct teams")
    create(Path(path), dict(version=1, scope=scope, owner=owner, teams=teams))
    for env in envs.values():
        env.defer_cleanup()


def _restore(path, run, cursor, configs, authorized, retiring=False):
    require(authorized is True, "Recovery authorization required")
    saved = read(path)
    scope, plan = _scope(run)
    require(saved["version"] == 1 and saved["scope"] == scope and saved["owner"] == _identity(cursor),
            "Wrong owner or study")
    envs = {}
    for arm in ARMS:
        meta = saved["teams"][arm]
        cfg = configs[arm]
        shared = cfg.get("shared_tools")
        if arm == "B" and shared == "A":
            shared = envs["A"].tools
        env = Sandbox(cursor, cfg["bundle"], cfg["profile"], cfg["functions"], meta["tag"], shared)
        require(meta["binding"] == _binding(env), "Trial configuration changed")
        marker = meta["marker"]
        require(re.fullmatch(r"Temporary test [0-9a-f]{32}", marker), "Invalid trial marker")
        env._marker, env._made = marker, []
        if not retiring:
            env._check_profile()
        for kind, name, attrs in env._entries:
            if (kind, name) in env.owned:
                actual = _owner(cursor, kind, name, missing=False)
                if retiring and actual is False:
                    continue  # A previous cleanup may have disconnected partway through.
                require(actual == marker, "Temporary marker changed")
                env._made.append((kind, name))
            elif retiring:
                continue  # Shared resources are never cleanup targets.
            _verify(cursor, kind, name, attrs)
        envs[arm] = env
    require(envs["A"].team != envs["B"].team, "Expected distinct teams")
    return envs, plan


def resume(path, run, cursor, configs, snapshot, expected_key, extract_key, *, authorized):
    """Reconcile reservations only. Correlation keys must uniquely identify a turn."""
    envs, plan = _restore(path, run, cursor, configs, authorized)
    study = None if isinstance(run, Campaign) else read(Path(run) / "study.json")
    pending = {}
    seen = set()

    def recover(arm, case):
        key = expected_key(index, arm, case)
        require(isinstance(key, str) and key.strip(), "Missing exact correlation key")
        evidence = terminal(cursor, envs[arm].team, lambda text: text is not None and extract_key(text) == key)
        if evidence is None:
            return None
        require(evidence["execution_hash"] not in seen, "Reused execution")
        seen.add(evidence["execution_hash"])
        failed = evidence["state"] == "FAILED"
        return reconcile(dict(arm=arm, case=case, state="error" if failed else "unverified",
                              verified=False, ms=None, route=evidence["failure"] or "transport"), evidence)

    def current():
        now = validate(snapshot())
        require(fingerprint(now) == plan, "Context drift during recovery")
        if study and index < study["repetitions"]:
            ids = study["pilot"]
            return dict(now, cases=[c for c in now["cases"] if c["id"] in ids],
                        max_turns=len(ids) * len(ARMS))
        return now

    trials = _ledgers(run)
    for _, ledger in trials:
        for records in ledger._observations()[0].values():
            seen.update(r["execution_hash"] for r in records if r["execution_hash"])
    for index, ledger in trials:
        pending[index] = ledger.resume(current, recover)
    return envs, pending[0] if isinstance(run, Campaign) else pending


def retire(path, run, cursor, configs, *, authorized):
    """After all workers stop, remove only the checked temporary objects, tools last."""
    envs, _ = _restore(path, run, cursor, configs, authorized, retiring=True)
    for _, ledger in _ledgers(run):
        require(not ledger.report()["reconcile_without_retry"], "Resolve reservations first")
    for kind in ("team", "task", "agent", "tool"):
        for env in envs.values():
            for key in env._made:
                if key[0] == kind:
                    _cleanup(cursor, [key], env._marker)
