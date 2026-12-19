"""Prepare and validate a local, private Oracle Select AI evaluation project."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from oracle_adapter import catalog, graphs


def local(root, child):
    root = root.resolve()
    expected = root / child
    path = expected.resolve()
    if path != expected or not path.is_relative_to(root) or path == root:
        raise ValueError("Use a path inside the designated directory")
    return path


def create(path, content):
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            f.write(content)


def init(root):
    root = root.resolve()
    # A nested project can also belong to a parent Git worktree.
    if any((p / ".git").exists() for p in (root, *root.parents)):
        folders = [".source", ".oci", ".select-ai"]
        if subprocess.check_output(["git", "ls-files", "--", *folders], cwd=root):
            raise ValueError("Review tracked private data before initialization")
        ignore = local(root, ".gitignore")
        patterns = [".oci/", ".source/", ".select-ai/", "*.pem", "*.p12", "*.sso", "*.jks"]
        old = ignore.read_text(encoding="utf8").splitlines() if ignore.exists() else []
        missing = [p for p in patterns if p not in old]
        if missing:
            with ignore.open("a", encoding="utf8") as f:
                f.write("\n" + "\n".join(missing) + "\n")
        for folder in folders:
            if subprocess.run(["git", "check-ignore", "-q", "--", folder + "/"], cwd=root).returncode:
                raise ValueError("Verify exclusions for project data")
    for folder in (".source/documents", ".source/questions", ".oci", ".select-ai"):
        local(root, folder).mkdir(mode=0o700, parents=True, exist_ok=True)
    create(local(root, ".source/README.md"), "# Origen privado\n\nDocumenta el corpus, alcance y permisos antes del ensayo.\n")
    create(local(root, ".source/questions/cases.jsonl"), "")
    create(local(root, ".select-ai/config.json"), json.dumps(dict(documents="documents",
           questions="questions/cases.jsonl", oci_profile=None, wallet=None, team=None), indent=2)+"\n")


def files(root):
    cfg = json.loads(local(root, ".select-ai/config.json").read_text(encoding="utf-8-sig"))
    source = local(root, ".source")
    docs = local(source, cfg["documents"])
    questions = local(source, cfg["questions"])
    if not docs.is_dir() or not questions.is_file() or not local(source, "README.md").read_text(encoding="utf8").strip():
        raise ValueError("Missing local evidence")
    return cfg, docs, questions


def questions_from(path):
    seen = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        i = case["id"]
        if type(i) is not int or i <= 0 or i in seen or not isinstance(case["q"], str) or not case["q"].strip():
            raise ValueError("Invalid question or duplicate case")
        seen.add(i)
        yield case


def inspect(root):
    cfg, docs, questions = files(root)
    corpus = hashlib.sha256()
    count = 0
    for doc in sorted(docs.rglob("*")):
        if doc.is_file() and doc.suffix.lower() == ".pdf":
            path = local(docs, doc)
            with path.open("rb") as f:
                if b"%PDF-" not in f.read(1024):
                    raise ValueError("Invalid PDF signature")
                f.seek(0)
                h = hashlib.sha256()
                for block in iter(lambda: f.read(1024*1024), b""):
                    h.update(block)
            corpus.update(path.relative_to(docs).as_posix().encode()+b"\0"+h.digest())
            count += 1
    result = dict(documents=count, questions=sum(1 for _ in questions_from(questions)),
                  corpus=corpus.hexdigest(), cases=hashlib.sha256(questions.read_bytes()).hexdigest())
    result.update(check_credentials(root, cfg))
    return result


def check_credentials(root, cfg):
    result = {}
    if cfg.get("oci_profile"):
        config = configparser.ConfigParser(interpolation=None)
        path = local(root, ".oci/config")
        config.read(path, encoding="utf-8-sig")
        profile = config[cfg["oci_profile"]]
        if not all(profile.get(key) for key in ("tenancy", "user", "fingerprint", "key_file", "region")):
            raise ValueError("Incomplete OCI profile")
        key = Path(os.path.expandvars(profile["key_file"])).expanduser()
        if not key.is_absolute():
            key = path.parent / key
        if not key.is_file():
            raise ValueError("OCI signing key not found")
        result["oci_key_present"] = True
    if cfg.get("wallet"):
        wallet = local(root, cfg["wallet"])
        if not all((wallet / n).is_file() for n in ("tnsnames.ora", "ewallet.pem")):
            raise ValueError("Incomplete Oracle Thin wallet")
        result["wallet_present"] = True
    return result


def connect(root, cfg):
    import oracledb
    if not all(os.environ.get(v) for v in ("DB_USER", "DB_PASSWORD", "DB_DSN")):
        raise ValueError("Use the database credentials of the authorized environment")
    options = {}
    if cfg.get("wallet"):
        folder = str(local(root, cfg["wallet"]))
        options.update(config_dir=folder, wallet_location=folder,
                       wallet_password=os.environ.get("DB_WALLET_PASSWORD"))
    return oracledb.connect(user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                            dsn=os.environ["DB_DSN"], **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init","doctor","inventory","graphs"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.action == "init":
        init(root)
    if args.action in ("init","doctor"):
        return inspect(root)
    cfg, _, _ = files(root)
    with connect(root, cfg) as db, db.cursor() as c:
        return graphs(c) if args.action == "graphs" else catalog(c)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except Exception as exc:
        print("Check project paths, permissions, configuration and dependencies:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
