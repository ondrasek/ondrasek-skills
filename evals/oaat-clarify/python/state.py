"""Workspace state: the ground truth of the evals.

A trace says what the agent claims to have done; the files say what it did. The workspace is snapshotted before the first turn and after the
last one, so that recorded runs grade offline and the checks stay pure functions: every file under the workspace (not `.git`) with its sha256,
plus the git HEAD and `git status`. The skill is read-only: nothing may change.

A trial lives in one temporary root: root/ws is the workspace and the agent's cwd, root/hooks is an empty hooks directory for the fixture repo.
"""
import hashlib
import os
import subprocess
from pathlib import Path

import fixtures

# Claude Code's own write-tracking marker; nothing else under .claude/ is ignored, so a .claude/settings.json still counts.
IGNORED_PREFIX = ".claude/.cc-writes/"
# the user's git configuration must not reach the throwaway repository; the repository's own local config is what the agent sees
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def _git(cwd, *args):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env={**os.environ, **GIT_ENV})
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def prepare(name, root):
    """Build the trial layout under `root`: fixture `name` as a committed, clean git repository in root/ws plus root/hooks.

    Returns {"root", "ws"} as resolved path strings. The agent itself may run git here, so identity, signing and hooks are set in the
    repository's local config, not on a command line.
    """
    root = Path(root).resolve()
    ws, hooks = root / "ws", root / "hooks"
    for directory in (ws, hooks):
        directory.mkdir()
    for rel, content in fixtures.build(name).items():
        path = ws / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    _git(ws, "init", "-q", "-b", "main")
    for key, value in (("user.name", "eval"), ("user.email", "eval@example.invalid"), ("commit.gpgsign", "false"),
                       ("tag.gpgsign", "false"), ("core.hooksPath", str(hooks))):
        _git(ws, "config", key, value)
    _git(ws, "add", "-A")
    _git(ws, "commit", "-q", "-m", "fixture")
    return {"root": str(root), "ws": str(ws)}


def snapshot_from(files, head="", status=""):
    """A snapshot built from {path: text}; the same shape `snapshot` returns (used by the unit tests)."""
    return {"files": {path: hashlib.sha256(text.encode("utf-8")).hexdigest() for path, text in files.items()}, "head": head, "status": status}


def snapshot(ws):
    """The state of the workspace at `ws`: {"files": {path: sha256}, "head", "status"}."""
    ws = Path(ws)
    files = {}
    for path in sorted(ws.rglob("*")):
        rel = path.relative_to(ws).as_posix()
        if rel == ".git" or rel.startswith(".git/") or not path.is_file() or rel.startswith(IGNORED_PREFIX):
            continue
        files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    try:
        head, status = _git(ws, "rev-parse", "HEAD").strip(), _git(ws, "status", "--porcelain")
    except RuntimeError:
        head, status = "", ""
    return {"files": files, "head": head, "status": status}
