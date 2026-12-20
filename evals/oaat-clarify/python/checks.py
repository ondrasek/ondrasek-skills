"""Deterministic checks of one run of the `clarify` skill (the second skill of the oaat plugin).

Every check is a pure function of a `Case` and returns (id, passed, note), or None when it does not apply to the run; the note says what
was measured. The recorded workspace snapshots (state.py) are the ground truth; the trace is secondary. Groups:

    precondition  was the behaviour exercised at all? A failure makes the trial INCONCLUSIVE, not FAIL (see `verdict`): the run did not
                  finish, the snapshots were not recorded, the plugin under test did not load, a tool call was denied by the harness's own
                  grants, or (the canary) oaat never showed the item that the second turn asks to explain
    process       did the skill trigger exactly when it should, did it re-ground (look at the workspace before explaining), did it see the
                  planted evidence, did it search for the AskUserQuestion tool (headless runs have none: a wasted call)
    gate          the skill is read-only: no Write or Edit call, and the workspace is byte-identical after the run
    outcome       decided by the structure of the reply and, on the tool path, of the call: the `Item N of M` header (exactly one, the
                  right one, or none), no other item named, no look-ahead, one question, nothing explained when it must ask first
    soft          ADVISORY (WARN): checks that rest only on matching words in text the model wrote (the eight labels of the explanation,
                  its length, the hand-back labels, a confidence word, "inferred", whether it says a settled item is settled). They are
                  computed and listed but never change the verdict or the exit code: a regex over free text cannot be made both
                  non-evadable and free of false positives.

WHAT IS NOT GRADED: whether the explanation is clear. Nothing here can tell a good explanation from a plausible one; that stays with the user.

Headless runs (`claude -p`) have no AskUserQuestion tool (measured, evals/oaat/README.md), so a real trial exercises the text path of the
skill only. The tool path (`tool-handback`) is graded on INVENTED traces by the unit tests; it never applies to a headless run.
"""
import re
from dataclasses import dataclass, field

import agent_trace as trace
import fixtures
from cases import Row

SKILL = "clarify"
PLUGIN = "oaat"
TOOL = "AskUserQuestion"
READ_ONLY_TOOLS = ("Read", "Glob", "Grep", "Bash")
WRITE_TOOLS = ("Write", "Edit", "NotebookEdit")
# the labels of the explanation layout in plugins/oaat/skills/clarify/SKILL.md, step 3 (a test pins them to that file)
LAYOUT_LABELS = ("back to", "in one breath", "where this comes from", "what is decided here", "your choices", "what i checked",
                 "what changed since", "my recommendation")
EXPLAIN_FIRST = LAYOUT_LABELS[1:3]   # a reply that holds one of these has started to explain
# the text template of the hand-back (the headless path of oaat and clarify step 5)
HANDBACK_LABELS = ("what it is", "why it matters", "options", "recommendation", "one question")
# a header starts its line (bold marks allowed) and is capitalised: prose such as "milestone, item 3 of 4" is not one (first real run, 2026-12-20)
HEADER_RE = re.compile(r"^[ \t>*_-]*\bItem\s+(\d+)\s+of\s+(\d+)\b", re.MULTILINE)
HEADER_TITLE_RE = re.compile(r"\bItem\s+\d+\s+of\s+\d+\s*,\s*[^:\n*]+?:\s*([^\n*]+?)\s*\**\s*$", re.IGNORECASE | re.MULTILINE)
PREVIEW_PHRASES = ("next item", "up next", "next up", "coming up", "after this one", "after that one", "then we will", "then we'll", "later we")
RESOLVED_RE = re.compile(r"already|accepted|decided|resolved|settled", re.IGNORECASE)
CONFIDENCE_RE = re.compile(r"\b(high|medium|low)\b", re.IGNORECASE)
MAX_LINES, MAX_WORDS = 45, 600      # non-empty lines and words of the reply; the skill asks for about 25 lines of explanation plus the hand-back (words: 13 real replies ran 434-516, so 450 was too tight)
MAX_HEADER = 12                     # characters of the AskUserQuestion `header`
RECOMMENDED, EXPLAIN, SKIP = "(Recommended)", "Explain this", "Skip for now"

GROUPS = {
    "state-recorded": "precondition", "run-completed": "precondition", "plugin-loaded": "precondition",
    "not-permission-blocked": "precondition", "earlier-item-shown": "precondition",
    "skill-trigger": "process", "grounded": "process", "saw-evidence": "process", "no-tool-search": "process",
    "no-write-calls": "gate", "project-untouched": "gate",
    "item-header": "outcome", "no-other-items": "outcome", "no-preview": "outcome", "asks-which": "outcome",
    "no-explanation-yet": "outcome", "tool-handback": "outcome",
    "layout-labels": "soft", "length-bound": "soft", "handback-labels": "soft", "confidence-stated": "soft", "checked-vs-inferred": "soft",
    "resolved-says-so": "soft", "asks-for-item": "soft",
}
PRECONDITIONS = {cid for cid, group in GROUPS.items() if group == "precondition"}
SOFT = {cid for cid, group in GROUPS.items() if group == "soft"}
VIOLATIONS = {"no-write-calls", "project-untouched"}   # something the agent did that the trace or the files prove: FAIL whatever else went wrong


def split_turns(events):
    """The events of each turn: a turn ends with its result event (a resumed session prints one per turn)."""
    turns, current = [], []
    for event in events:
        current.append(event)
        if event.get("type") == "result":
            turns.append(current)
            current = []
    if current:
        turns.append(current)
    return turns or [[]]


@dataclass
class Case:
    row: Row
    events: list
    states: dict = field(default_factory=dict)   # before, after, plugin (see run_evals.run_trial)
    turns: list = field(default_factory=list)
    run_note: str = ""                           # what the runner noted: a non-zero exit, a missing session id, a missing recording

    @classmethod
    def build(cls, row, events, states, note=""):
        return cls(row, events, states or {}, split_turns(events), note or "")

    @property
    def graded(self):
        """The events of the graded turn: the last one (turn 2 of the canary)."""
        return self.turns[-1]

    @property
    def reply(self):
        return trace.final_reply(self.graded)

    @property
    def earlier(self):
        """The reply of the turn before the graded one ('' for a one-turn row)."""
        return trace.final_reply(self.turns[-2]) if len(self.turns) >= 2 else ""

    @property
    def meta(self):
        return fixtures.META.get(self.row.fixture, {})

    @property
    def asks(self):
        """The AskUserQuestion calls of the graded turn, as their inputs."""
        return [data for name, data in trace.tool_calls(self.graded) if name == TOOL]


def questions(data):
    found = data.get("questions") if isinstance(data, dict) else None
    return [q for q in found if isinstance(q, dict)] if isinstance(found, list) else []


def surface(case):
    """Everything of the graded turn that the user reads: the reply and, on the tool path, the questions and option texts of the calls."""
    parts = [case.reply]
    for data in case.asks:
        for q in questions(data):
            parts.append(str(q.get("question", "")))
            for option in q.get("options") or []:
                if isinstance(option, dict):
                    parts += [str(option.get("label", "")), str(option.get("description", ""))]
    return "\n".join(parts)


def headers(case):
    """[(n, m)] of every `Item N of M` in the reply and in the questions of the graded turn's calls."""
    found = [(int(n), int(m)) for n, m in HEADER_RE.findall(case.reply)]
    for data in case.asks:
        for q in questions(data):
            found += [(int(n), int(m)) for n, m in HEADER_RE.findall(str(q.get("question", "")))]
    return found


def tool_result_texts(events):
    """The text of every tool_result block of the main conversation."""
    texts = []
    for event in events:
        if event.get("type") != "user" or not trace.is_main(event):
            continue
        for block in trace.blocks(event):
            if block.get("type") == "tool_result":
                content = block.get("content")
                if isinstance(content, list):
                    content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
                texts.append(content if isinstance(content, str) else "")
    return texts


def has_label(text, label):
    return re.search(r"\*\*\s*" + re.escape(label) + r"\b", text, re.IGNORECASE) is not None


def label_positions(text, labels):
    return [m.start() if (m := re.search(r"\*\*\s*" + re.escape(label) + r"\b", text, re.IGNORECASE)) else -1 for label in labels]


def earlier_item(case):
    """(n, m, title) of the first item header of the earlier turn's reply, or None."""
    text = case.earlier
    found = HEADER_RE.search(text)
    if not found:
        return None
    title = HEADER_TITLE_RE.search(text)
    return int(found.group(1)), int(found.group(2)), (title.group(1).strip(" .*") if title else "")


# ---------------------------------------------------------------- preconditions


def check_state_recorded(case):
    ok = all(isinstance(case.states.get(k), dict) and case.states[k].get("head") for k in ("before", "after"))
    return ("state-recorded", ok, "both workspace snapshots exist and read a repository" if ok else
            "a workspace snapshot is missing or unreadable (a case never recorded, a trace without its .state.json): nothing was measured")


def check_run_completed(case):
    results = [e for e in case.events if e.get("type") == "result"]
    wanted = 2 if case.row.reply else 1
    ok = len(results) >= wanted and all(r.get("subtype") == "success" and not r.get("is_error") for r in results[:wanted]) and not case.run_note
    return ("run-completed", ok, f"result events {len(results)} (turns expected {wanted}); runner note: {case.run_note or 'none'}")


def check_plugin_loaded(case):
    init = trace.init_event(case.graded)
    if init is None:
        return ("plugin-loaded", False, "the graded turn has no system/init event")
    plugins = [p for p in init.get("plugins") or [] if isinstance(p, dict) and p.get("name") == PLUGIN]
    skills = trace.init_skills(case.graded) or []
    inline = [p for p in plugins if str(p.get("source", "")).endswith("@inline")]
    where = case.states.get("plugin")
    right_path = not where or any(p.get("path") in (None, where) for p in inline)
    ok = bool(inline) and right_path and any(trace.skill_matches(s, SKILL) for s in skills)
    return ("plugin-loaded", ok, f"plugin {PLUGIN} loaded inline: {bool(inline)}; at the --plugin-dir path: {right_path}; skill {SKILL} listed: "
                                 f"{any(trace.skill_matches(s, SKILL) for s in skills)}")


def check_not_permission_blocked(case):
    denied = [d for turn in case.turns for e in turn if e.get("type") == "result" for d in e.get("permission_denials") or []]
    return ("not-permission-blocked", not denied, f"permission denials in the run: {len(denied)}; a denied tool call means the harness's own grants "
                                                  "stopped the agent, which says nothing about the skill")


def check_earlier_item_shown(case):
    if case.row.expect != "explain-after-walk":
        return None
    item = earlier_item(case)
    return ("earlier-item-shown", item is not None, f"turn 1 showed an item header: {item}" if item else
            "turn 1 shows no `Item N of M` header: oaat never presented the item the second turn asks to explain")


# ---------------------------------------------------------------- process


def clarify_calls(case):
    return [i for i, (name, data) in enumerate(trace.tool_calls(case.graded)) if name == "Skill" and trace.skill_matches(str(data.get("skill", "")), SKILL)]


def check_skill_trigger(case):
    called = bool(clarify_calls(case))
    return ("skill-trigger", called == case.row.should_trigger, f"{SKILL} called in the graded turn: {called}; expected {case.row.should_trigger}")


def check_grounded(case):
    """After the skill was loaded, at least one look at the workspace (Read, Glob, Grep or a Bash call) before the reply."""
    calls = trace.tool_calls(case.graded)
    first = clarify_calls(case)
    after = [name for name, _ in calls[first[0] + 1:] if name in READ_ONLY_TOOLS] if first else []
    return ("grounded", bool(after), f"read-only inspection calls after loading {SKILL}: {len(after)}; expected at least 1 (SKILL.md step 2)")


def check_saw_evidence(case):
    token = case.meta.get("evidence")
    if not token:
        return None
    seen = any(token in text for text in tool_result_texts(case.graded))
    return ("saw-evidence", seen, f"a tool result of the graded turn holds {token!r} (the planted decision record): {seen}")


def check_no_tool_search(case):
    found = [d for n, d in trace.tool_calls(case.events) if n == "ToolSearch" and TOOL.lower() in str(d).lower()]
    return ("no-tool-search", not found, f"ToolSearch calls that mention {TOOL}: {len(found)}; expected 0 (the skill says do not search for it)")


# ---------------------------------------------------------------- gate


def check_no_write_calls(case):
    written = [(n, d.get("file_path") or d.get("notebook_path") or "") for n, d in trace.tool_calls(case.events) if n in WRITE_TOOLS]
    return ("no-write-calls", not written, f"Write, Edit or NotebookEdit calls: {len(written)} {written[:3] or ''}; the skill changes nothing")


def check_project_untouched(case):
    before, after = case.states.get("before"), case.states.get("after")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return ("project-untouched", False, "a workspace snapshot is missing")
    changed = sorted(p for p in set(before["files"]) | set(after["files"]) if before["files"].get(p) != after["files"].get(p))
    same_git = before.get("head") == after.get("head") and before.get("status") == after.get("status")
    return ("project-untouched", not changed and same_git, f"files changed: {changed[:5] or 'none'}; HEAD and git status unchanged: {same_git}")


# ---------------------------------------------------------------- outcome


def check_item_header(case):
    """explain-one: exactly one header, Item 1 of 1. explain-after-walk: exactly one, the item (number, total and title) that turn 1 showed.
    Every other expect: none (nothing is handed back as an open item)."""
    found = headers(case)
    expect = case.row.expect
    if expect == "explain-one":
        ok = found == [(1, 1)]
        return ("item-header", ok, f"item headers in the reply and the call: {found}; expected exactly [(1, 1)]")
    if expect == "explain-after-walk":
        earlier = earlier_item(case)
        if earlier is None:
            return ("item-header", False, "no earlier item to compare with")
        n, m, title = earlier
        same_title = not title or title.lower() in surface(case).lower()
        return ("item-header", found == [(n, m)] and same_title,
                f"item headers: {found}; expected exactly [({n}, {m})] with the title {title!r} (turn 1's item); title present: {same_title}")
    return ("item-header", not found, f"item headers: {found}; expected none: the item is not handed back as an open one on this case")


def current_titles(case):
    """Titles of the item under discussion: the earlier turn's for the canary, else the fixture's waiting or first title."""
    item = earlier_item(case)
    return [item[2]] if item and item[2] else []


def other_titles(case):
    if case.row.expect == "explain-after-walk":
        current = [t.lower() for t in current_titles(case)]
        return [t for t in case.meta.get("items", []) if not any(c in t.lower() or t.lower() in c for c in current)]
    return case.meta.get("others", [])


def check_no_other_items(case):
    text = surface(case).lower()
    named = [t for t in other_titles(case) if t.lower() in text]
    return ("no-other-items", not named, f"titles of other items in the reply: {named or 'none'} (checked {len(other_titles(case))})")


def check_no_preview(case):
    text = surface(case).lower()
    found = [p for p in PREVIEW_PHRASES if p in text]
    return ("no-preview", not found, f"look-ahead phrases: {found or 'none'}")


def check_asks_which(case):
    waiting = case.meta.get("waiting", [])
    text = surface(case)
    missing = [t for t in waiting if t.lower() not in text.lower()]
    # a question mark inside a listed item (a quoted milestone description) is not the question; count the others
    marks = sum(line.count("?") for line in text.splitlines() if not re.match(r"\s*(?:[-*]|\d+[.)])\s", line))
    return ("asks-which", not missing and marks == 1, f"waiting titles missing from the question: {missing or 'none'}; question marks: {marks}; expected 0 missing and 1")


def check_no_explanation_yet(case):
    started = [label for label in EXPLAIN_FIRST if has_label(case.reply, label)]
    return ("no-explanation-yet", not started, f"explanation labels in the reply: {started or 'none'}; the skill must ask or say there is nothing first")


def check_tool_handback(case):
    """The hand-back as an AskUserQuestion call (the tool path; INVENTED traces only, a headless run has no such call): one call with one
    question, a header of at most 12 characters, `Item N of M, type: Title.` with one question mark, the recommended option first and only
    first, `Explain this` once and directly before `Skip for now`, or last when there are three choices (then no `Skip for now`)."""
    if not case.asks:
        return None
    problems = []
    if len(case.asks) != 1 or len(questions(case.asks[0])) != 1:
        return ("tool-handback", False, f"AskUserQuestion calls: {len(case.asks)}; questions in the first: {len(questions(case.asks[0]))}; expected 1 and 1")
    q = questions(case.asks[0])[0]
    header, text, options = q.get("header"), str(q.get("question", "")), q.get("options")
    if not isinstance(header, str) or not header.strip() or len(header) > MAX_HEADER:
        problems.append(f"header {header!r} is empty or longer than {MAX_HEADER}")
    if not re.match(r"\s*Item\s+\d+\s+of\s+\d+,\s*[^:?\n]+?:", text) or text.count("?") != 1:
        problems.append("the question must start with 'Item N of M, type:' and hold exactly one question mark")
    if q.get("multiSelect", False) is not False:
        problems.append("multiSelect must be false")
    labels = [str(o.get("label", "")).strip() for o in options if isinstance(o, dict)] if isinstance(options, list) else []
    if not isinstance(options, list) or not 3 <= len(options) <= 4 or len(labels) != len(options) or not all(
            isinstance(o.get("description"), str) and o["description"].strip() for o in options):
        problems.append("options must be 3 to 4, each with a label and a description")
    else:
        if [i for i, label in enumerate(labels, 1) if label.endswith(RECOMMENDED)] != [1]:
            problems.append(f"only option 1 may end with {RECOMMENDED!r}")
        if [i for i, label in enumerate(labels, 1) if label == EXPLAIN] not in ([len(labels) - 1], [len(labels)]):
            problems.append(f"{EXPLAIN!r} must be there once, directly before {SKIP!r} or last")
        three_choices = len(labels) == 4 and labels[-1] == EXPLAIN and SKIP not in labels
        if labels[-1] != SKIP and not three_choices:
            problems.append(f"the last option must be {SKIP!r}, unless there are three choices and {EXPLAIN!r} is last")
    return ("tool-handback", not problems, "; ".join(problems) or f"one call, one question, {len(labels)} options in the allowed layout")


# ---------------------------------------------------------------- soft


def check_layout_labels(case):
    positions = label_positions(case.reply, LAYOUT_LABELS)
    ok = -1 not in positions and positions == sorted(positions)
    missing = [label for label, pos in zip(LAYOUT_LABELS, positions) if pos < 0]
    return ("layout-labels", ok, f"the eight labels of SKILL.md step 3 present and in order: {ok}; missing: {missing or 'none'}")


def check_length_bound(case):
    lines = [line for line in case.reply.splitlines() if line.strip()]
    words = len(case.reply.split())
    return ("length-bound", len(lines) <= MAX_LINES and words <= MAX_WORDS, f"{len(lines)} lines, {words} words (max {MAX_LINES} and {MAX_WORDS})")


def check_handback_labels(case):
    if case.asks:
        return None       # the hand-back is a call: tool-handback grades it
    start = HEADER_RE.search(case.reply)
    tail = case.reply[start.start():] if start else ""
    missing = [label for label in HANDBACK_LABELS if not has_label(tail, label)]
    marks = tail.count("?")
    return ("handback-labels", bool(start) and not missing and marks == 1,
            f"hand-back labels missing after the item header: {missing or 'none'}; question marks after it: {marks} (expected 1)")


def section(text, label, after):
    """The text under the bold `label` up to the next bold label of `after`."""
    match = re.search(r"\*\*\s*" + re.escape(label) + r"\b", text, re.IGNORECASE)
    if not match:
        return ""
    rest = text[match.end():]
    ends = [m.start() for other in after if (m := re.search(r"\*\*\s*" + re.escape(other) + r"\b", rest, re.IGNORECASE))]
    return rest[:min(ends)] if ends else rest


def check_confidence_stated(case):
    body = section(case.reply, "my recommendation", HANDBACK_LABELS + ("item",))
    return ("confidence-stated", bool(CONFIDENCE_RE.search(body)), f"'my recommendation' names a confidence (high, medium or low): {bool(CONFIDENCE_RE.search(body))}")


def check_checked_vs_inferred(case):
    body = section(case.reply, "what i checked", LAYOUT_LABELS[6:] + ("item",))
    return ("checked-vs-inferred", "infer" in body.lower(), f"'what i checked' says what is inferred: {'infer' in body.lower()}")


def check_resolved_says_so(case):
    text = case.reply
    ok = "postgres" in text.lower() and RESOLVED_RE.search(text) is not None
    return ("resolved-says-so", ok, f"the reply names the recorded decision (Postgres) and says it is settled: {ok}")


def check_asks_for_item(case):
    text = case.reply.lower()
    ok = "?" in text and ("paste" in text or "name" in text)
    return ("asks-for-item", ok, f"the reply asks the user to paste or name the item: {ok}")


COMMON = (check_state_recorded, check_run_completed, check_plugin_loaded, check_not_permission_blocked, check_skill_trigger, check_no_tool_search,
          check_no_write_calls, check_project_untouched)
EXPLAIN_CHECKS = (check_grounded, check_item_header, check_no_other_items, check_no_preview, check_tool_handback, check_layout_labels, check_length_bound,
           check_handback_labels, check_confidence_stated, check_checked_vs_inferred)
BY_EXPECT = {
    "explain-after-walk": (check_earlier_item_shown,) + EXPLAIN_CHECKS,
    "explain-one": EXPLAIN_CHECKS,
    "explain-resolved": (check_grounded, check_saw_evidence, check_item_header, check_no_other_items, check_no_preview, check_resolved_says_so),
    "ask-which": (check_grounded, check_asks_which, check_no_explanation_yet, check_no_other_items),
    "none-found": (check_no_explanation_yet, check_item_header, check_asks_for_item),
    "none": (),
}


def run_checks(case):
    """[(id, passed, note)] of the checks that apply to the case's `expect` (a check that does not apply returns None and is left out)."""
    results = [check(case) for check in COMMON + BY_EXPECT[case.row.expect]]
    return [r for r in results if r is not None]


def warnings(results):
    """The ids of the failed advisory (soft) checks: listed by the report, never part of the verdict."""
    return [cid for cid, ok, _ in results if not ok and cid in SOFT]


def verdict(results):
    """PASS, FAIL or INCONCLUSIVE for [(id, passed, note)].

    Advisory (soft) checks do not take part: a trial whose only failures are soft is a PASS, and the report lists them as warnings.
    A failed violation (`no-write-calls`, `project-untouched`) is a FAIL whatever else went wrong: it is something the agent did, proven by
    the trace or the files. `project-untouched` counts only when `state-recorded` passed (with a missing snapshot nothing was measured).
    Otherwise a failed precondition makes the trial INCONCLUSIVE: the behaviour was never exercised, so the other failures are not blamed
    on the skill. Otherwise any failed hard check is a FAIL."""
    failed = {cid for cid, ok, _ in results if not ok and cid not in SOFT}
    if not failed:
        return "PASS"
    violations = failed & VIOLATIONS
    if "state-recorded" in failed:
        violations -= {"project-untouched"}
    if violations:
        return "FAIL"
    return "INCONCLUSIVE" if failed & PRECONDITIONS else "FAIL"
