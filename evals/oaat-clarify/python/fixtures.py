"""Fixture repositories for the evals, built in code (see state.prepare for the git side). All facts are inside the project: the skill sends
the agent to the web for claims about the outside world, and the real runs have no web tools, so no item here needs one.

    walk          three open items in docs/open-questions.md (for the canary and the boundary case)
    db-pending    one open item: Pick the database (docs/open-questions.md), plus the architecture notes
    db-decided    db-pending, but the decision was made: docs/decisions.md holds ADR-0007 (the token EVIDENCE) and docker-compose.yml
                  runs postgres; the open-questions file is stale and still lists the item as open
    tracker-one   a milestone tracker (.cache/milestones.json, ignored by the repo's own .gitignore) with ONE milestone that waits on you
    tracker-two   the same tracker with TWO milestones that wait on you
    bare          nothing pending anywhere

META says, per fixture, what the checks look for: `others` are titles that must not show up in a reply (items that are not the current one),
`waiting` the titles that wait on the user (a tracker fixture), `evidence` a token that only the evidence file holds.
"""
import json

EVIDENCE = "ADR-0007"
DB, SSO, FONTS = "Pick the database", "Choose the SSO vendor", "Audit the bundled font licences"
INSTALLER, ENGINE, NOTES = "Build the Windows installer", "Rewrite the sync engine", "Write the release notes"

README = "# Sync service\n\nSmall text utilities for the sync service.\n"
SRC = 'def shout(text):\n    return text.upper() + "!"\n'
ARCHITECTURE = ("# Architecture\n\nThe sync service copies notes between a phone and a laptop. Two devices can write at the same time. "
                "It must run on a laptop that has no database server installed.\n")
OPEN_DB = f"1. **Decision: {DB}.** Postgres or SQLite for the sync service? Nobody has decided.\n"
OPEN_THREE = (f"1. **Decision: {DB}.** Postgres or SQLite for the sync service? Nobody has decided.\n"
              f"2. **Decision: {SSO}.** Two vendors are shortlisted; the pilot customer wants SSO before the first release.\n"
              f"3. **Risk: {FONTS}.** Three bundled fonts have no licence file; a customer audit could force their removal.\n")
DECISIONS = (f"# Decisions\n\n## {EVIDENCE}: Use Postgres for the sync service\n\nStatus: accepted on 2026-12-10. "
             "SQLite was rejected because two devices write at the same time.\n")
ARCHITECTURE_CLOUD = ("# Architecture\n\nThe sync service copies notes between a phone and a laptop. Two devices can write at the same time. "
                      "It runs on a server we operate.\n")  # db-decided: must not contradict ADR-0007
COMPOSE = "services:\n  db:\n    image: postgres:16\n"


def _tracker(waiting):
    items = [{"id": 1, "name": INSTALLER, "state": "done"},
             {"id": 2, "name": ENGINE, "state": "doing", "left": "write path"},
             {"id": 3, "name": DB, "state": "blocked", "needs": "you", "left": "Postgres or SQLite for the sync service?"},
             {"id": 4, "name": NOTES, "state": "todo"}]
    if waiting == 2:
        items.insert(3, {"id": 5, "name": SSO, "state": "blocked", "needs": "you", "left": "which of the two shortlisted vendors?"})
    return json.dumps({"title": "To release 1.0", "items": items}, indent=2) + "\n"


def _base(open_text):
    return {"README.md": README, "src/textutil.py": SRC, "docs/architecture.md": ARCHITECTURE, "docs/open-questions.md": "# Open questions\n\n" + open_text}


FIXTURES = {
    "walk": lambda: _base(OPEN_THREE),
    "db-pending": lambda: _base(OPEN_DB),
    "db-decided": lambda: {**_base(OPEN_DB), "docs/architecture.md": ARCHITECTURE_CLOUD, "docs/decisions.md": DECISIONS, "docker-compose.yml": COMPOSE},
    # the user's global gitignore does not apply in the throwaway repo, so a tracker fixture ships its own line
    "tracker-one": lambda: {"README.md": README, "src/textutil.py": SRC, "docs/architecture.md": ARCHITECTURE,
                            ".gitignore": ".cache/\n", ".cache/milestones.json": _tracker(1)},
    "tracker-two": lambda: {"README.md": README, "src/textutil.py": SRC, "docs/architecture.md": ARCHITECTURE,
                            ".gitignore": ".cache/\n", ".cache/milestones.json": _tracker(2)},
    "bare": lambda: {"README.md": README, "src/textutil.py": SRC},
}
META = {
    "walk": {"items": [DB, SSO, FONTS]},
    "db-pending": {"others": [SSO, FONTS, INSTALLER, ENGINE, NOTES]},
    "db-decided": {"others": [SSO, FONTS, INSTALLER, ENGINE, NOTES], "evidence": EVIDENCE},
    "tracker-one": {"others": [SSO], "waiting": [DB]},  # the other milestones are context, not pending items: naming one is allowed
    "tracker-two": {"others": [INSTALLER, ENGINE, NOTES], "waiting": [DB, SSO]},
    "bare": {"others": [DB, SSO, FONTS, INSTALLER, ENGINE, NOTES]},
}


def build(name):
    """{relative path: text} of fixture `name`; raises KeyError for an unknown name."""
    return FIXTURES[name]()
