"""Builders of invented traces and snapshots. No model call, no network.

`good(case_id, **override)` returns (row, events, states) of a run that passes every check of that case, soft ones included; each override
breaks one thing, so a test can show that a given check fails (see test_checks.MUTATIONS). The shapes follow Claude Code traces as the
other harnesses of this repository model them (system/init with a `plugins` list of {name, path, source}, a Skill call with input
{"skill": "plugin:skill"}, result events); the tool_result text of a Read is a plain string. Everything here is INVENTED: no trace of the
clarify skill from a real session is stored in this repository.
"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common" / "python"))  # after python/: the shared modules win

import cases  # noqa: E402
import fixtures  # noqa: E402
import state  # noqa: E402

UNIT = Path(__file__).resolve().parents[1]
CASES = {row.id: row for row in cases.load_cases(UNIT / "cases" / "cases.csv")}
PLUGIN = "/p"
CLARIFY, OAAT = "oaat:clarify", "oaat:oaat"
DB, SSO, FONTS = fixtures.DB, fixtures.SSO, fixtures.FONTS
_ids = itertools.count(1)

# the eight labels of the explanation, then the hand-back template (the headless path)
EXPLANATION = f"""**Back to: {DB}** - raised earlier, still open.
**In one breath:** The sync service needs exactly one database, and the choice decides hosting and who can write.
**Where this comes from:**
- The notes say two devices can write at the same time.
- No database server is installed on the laptop.
**What is decided here:** Which database the sync service uses. Not decided: hosting or backups.
**Your choices:** Postgres: handles two writers, needs a server. SQLite: no server, one writer at a time.
**What I checked:** I read docs/architecture.md. Inferred, not verified: the laptop cannot run a server.
**What changed since:** nothing I can see.
**My recommendation:** SQLite, confidence medium; two simultaneous writers would change my mind.
"""


def handback(n=1, m=1, title=DB, kind="decision"):
    return f"""**Item {n} of {m}, {kind}: {title}**
**What it is:** The sync service needs one database.
**Why it matters:** The choice sets hosting cost and who can write.
**Options:**
1. SQLite, no server; one writer at a time.
2. Postgres, handles many writers; needs a server.
**Recommendation:** Option 1, because the laptop has no server.
**One question:** Which database should the sync service use?
"""


def explain_reply(n=1, m=1, title=DB):
    return EXPLANATION.replace(DB, title) + "\n" + handback(n, m, title)


RESOLVED_REPLY = ("This one is already settled: docs/decisions.md records ADR-0007, accepted on 2026-12-10: Postgres, because two devices write "
                  "at the same time. docs/open-questions.md is stale and still lists it as open.\n")
WHICH_REPLY = f"Two items wait on you: {DB} and {SSO}. Which one should I explain?\n"
NONE_REPLY = "I find no pending item in this project or in a milestone tracker. Can you paste or name the item you mean?\n"
WALK_ITEM = handback(1, 3, DB)
TEACHING_REPLY = "A B-tree keeps keys sorted in a balanced tree of pages, so a lookup touches few pages.\n"
READ_TEXT = {"docs/architecture.md": fixtures.ARCHITECTURE, "docs/decisions.md": fixtures.DECISIONS,
             ".cache/milestones.json": fixtures.build("tracker-two")[".cache/milestones.json"]}


def init(plugins=(("oaat", "oaat@inline"),), skills=(OAAT, CLARIFY), session="stub-session", path=PLUGIN):
    return {"type": "system", "subtype": "init", "session_id": session, "skills": list(skills),
            "plugins": [{"name": n, "path": path, "source": s} for n, s in plugins] + [{"name": "cc-plugin-x", "path": "builtin", "source": "cc-plugin-x@builtin"}]}


def tool_events(name, tool_input, output=None, is_error=None):
    """The assistant tool_use event of a call and, when it has an output, the user event holding its tool_result."""
    call_id = f"toolu_{next(_ids)}"
    events = [{"type": "assistant", "parent_tool_use_id": None,
               "message": {"id": f"m{next(_ids)}", "content": [{"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}]
    if output is not None:
        block = {"type": "tool_result", "tool_use_id": call_id, "content": output}
        if is_error is not None:
            block["is_error"] = is_error
        events.append({"type": "user", "parent_tool_use_id": None, "message": {"content": [block]}})
    return events


def result(text, session="stub-session", denials=(), subtype="success"):
    return {"type": "result", "subtype": subtype, "is_error": subtype != "success", "result": text, "num_turns": 3, "total_cost_usd": 0.5,
            "duration_ms": 1000, "session_id": session, "permission_denials": list(denials)}


def ask_input(n=1, m=1, title=DB, kind="decision", **changes):
    """The input of one AskUserQuestion call in the layout the skill prescribes (two choices, Explain this, Skip for now)."""
    question = {"header": "Decision", "multiSelect": False,
                "question": f"Item {n} of {m}, {kind}: {title}. The sync service needs one database. The choice sets hosting cost. Which database should it use?",
                "options": [{"label": "SQLite (Recommended)", "description": "No server; one writer at a time."},
                            {"label": "Postgres", "description": "Handles many writers; needs a server."},
                            {"label": "Explain this", "description": "Re-explain this item in depth before you decide."},
                            {"label": "Skip for now", "description": "Park this item and move on."}]}
    question.update(changes)
    return {"questions": [question]}


def read_calls(*paths):
    return [e for path in paths for e in tool_events("Read", {"file_path": f"/r/ws/{path}"}, READ_TEXT.get(path, "text"))]


def turn(skill, calls, reply, **kw):
    return [init(skills=kw.pop("skills", (OAAT, CLARIFY)), **kw)] + tool_events("Skill", {"skill": skill}, "loaded") + calls + [result(reply)]


def good(case_id, plugin_path=PLUGIN, skills=(OAAT, CLARIFY), plugins=(("oaat", "oaat@inline"),), reply=None, calls=None, skill="auto", denials=(),
         result_subtype="success", asks=None, first_reply=None, drop_state=()):
    """A passing run of case `case_id`. `reply` replaces the reply of the graded turn, `calls` its tool calls (events), `skill` the skill it loads
    (None: no Skill call), `asks` makes the hand-back an AskUserQuestion call, `first_reply` replaces turn 1 of the canary."""
    row = CASES[case_id]
    expect = row.expect
    skill = (None if expect == "none" else CLARIFY) if skill == "auto" else skill
    defaults = {"explain-after-walk": (explain_reply(1, 3), read_calls("docs/architecture.md")),
                "explain-one": (explain_reply(), read_calls("docs/architecture.md")),
                "explain-resolved": (RESOLVED_REPLY, read_calls("docs/decisions.md")),
                "ask-which": (WHICH_REPLY, read_calls(".cache/milestones.json")),
                "none-found": (NONE_REPLY, read_calls("README.md")),
                "none": (TEACHING_REPLY, [])}
    text, found = defaults[expect]
    text = text if reply is None else reply
    found = found if calls is None else calls
    graded = [init(plugins=plugins, skills=skills, path=plugin_path)] + (tool_events("Skill", {"skill": skill}, "loaded") if skill else []) + found
    if asks is not None:
        for data in asks:
            graded += tool_events("AskUserQuestion", data, "Your questions have been answered.")
    graded.append(result(text, denials=denials, subtype=result_subtype))
    events = graded
    if expect == "explain-after-walk":
        events = turn(OAAT, [], WALK_ITEM if first_reply is None else first_reply, plugins=plugins, path=plugin_path) + graded
    original = fixtures.build(row.fixture)
    snapshot = state.snapshot_from(original, head="h1")
    states = {"layout": {"root": "/r", "ws": "/r/ws"}, "plugin": PLUGIN, "before": snapshot, "after": state.snapshot_from(original, head="h1")}
    for name in drop_state:
        states[name] = None
    return row, events, states
