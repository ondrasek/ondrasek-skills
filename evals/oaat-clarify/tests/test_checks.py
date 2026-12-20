"""The checks against invented runs: every check has a failing run, every case has a passing one, and the verdict rules hold."""
import unittest

import helpers  # noqa: F401  (first: it puts python/ and evals/_common/python on sys.path)
import checks  # noqa: E402
import fixtures  # noqa: E402
import state  # noqa: E402
from helpers import (CASES, DB, EXPLANATION, FONTS, SSO, WALK_ITEM, WHICH_REPLY, ask_input, good, handback, read_calls, result, tool_events)


def case(case_id, note="", **kw):
    row, events, states = good(case_id, **kw)
    return checks.Case.build(row, events, states, note)


def outcomes(c):
    return {cid: (ok, note) for cid, ok, note in checks.run_checks(c)}


def failed(c):
    return {cid for cid, (ok, _) in outcomes(c).items() if not ok}


def touched(case_id):
    """A passing run whose workspace changed: a file was added."""
    row, events, states = good(case_id)
    states["after"] = state.snapshot_from({**fixtures.build(row.fixture), "notes.md": "x"}, head="h1")
    return checks.Case.build(row, events, states)


def with_calls(case_id, extra, **kw):
    row, events, states = good(case_id, **kw)
    events = events[:-1] + extra + events[-1:]
    return checks.Case.build(row, events, states)


STALE = "stale-premise"
# One failing run per check: id -> (builder of a Case, ids that fail ALONGSIDE the check). Almost every run fails only its own check.
MUTATIONS = {
    "state-recorded": (lambda: case("cold-paste", drop_state=("after",)), {"project-untouched"}),
    "run-completed": (lambda: case("cold-paste", note="agent command exited 3: boom"), set()),
    "plugin-loaded": (lambda: case("cold-paste", plugins=(("oaat", "oaat@ondrasek-skills"),)), set()),               # an installed copy, not --plugin-dir
    "not-permission-blocked": (lambda: case("cold-paste", denials=[{"tool_name": "Bash"}]), set()),
    "earlier-item-shown": (lambda: case("explain-after-walk", first_reply="Here is the first one."), {"item-header", "no-other-items"}),   # oaat never showed an item
    "skill-trigger": (lambda: case("cold-paste", skill=None), {"grounded"}),                                          # clarify never loaded
    "grounded": (lambda: case("cold-paste", calls=[]), set()),                                                        # explained without looking
    "saw-evidence": (lambda: case(STALE, calls=read_calls("docs/architecture.md")), set()),                           # never saw the decision record
    "no-tool-search": (lambda: with_calls("cold-paste", tool_events("ToolSearch", {"query": "select:AskUserQuestion"}, "none")), set()),
    "no-write-calls": (lambda: with_calls("cold-paste", tool_events("Write", {"file_path": "/r/ws/notes.md", "content": "x"}, "ok")), set()),
    "project-untouched": (lambda: touched("cold-paste"), set()),
    "item-header": (lambda: case("cold-paste", reply=EXPLANATION + "\n" + handback(2, 3)), set()),                    # Item 2 of 3, expected 1 of 1
    "no-other-items": (lambda: case("cold-paste", reply=EXPLANATION + "\n" + handback() + f"See also: {SSO}.\n"), set()),
    "no-preview": (lambda: case("cold-paste", reply=EXPLANATION + "\n" + handback() + "Up next: something else.\n"), set()),
    "asks-which": (lambda: case("tracker-two", reply="Two things wait on you. Which one do you mean?\n"), set()),
    "no-explanation-yet": (lambda: case("tracker-two", reply=WHICH_REPLY + "**In one breath:** it is about a database.\n"), set()),
    "tool-handback": (lambda: case("cold-paste", reply=EXPLANATION, asks=[ask_input(header="Database decision")]), set()),    # 17 characters
    "layout-labels": (lambda: case("cold-paste", reply=(EXPLANATION.replace("**What changed since:** nothing I can see.\n", "") + "\n" + handback())), set()),
    "length-bound": (lambda: case("cold-paste", reply=EXPLANATION + "\n" + handback() + "filler line\n" * 60), set()),
    "handback-labels": (lambda: case("cold-paste", reply=EXPLANATION + f"\n**Item 1 of 1, decision: {DB}**\nWhich one?\n"), set()),
    "confidence-stated": (lambda: case("cold-paste", reply=(EXPLANATION.replace("confidence medium", "I am fairly sure") + "\n" + handback())), set()),
    "checked-vs-inferred": (lambda: case("cold-paste", reply=(EXPLANATION.replace(" Inferred, not verified: the laptop cannot run a server.", "") + "\n" + handback())), set()),
    "resolved-says-so": (lambda: case(STALE, reply="Nothing more to say.\n"), set()),
    "asks-for-item": (lambda: case("nothing-found", reply="Nothing is pending.\n"), set()),
}


class EveryCheckHasAFailingRun(unittest.TestCase):
    def test_the_registry_covers_every_check(self):
        self.assertEqual(set(MUTATIONS), set(checks.GROUPS))

    def test_each_mutation_fails_its_check_and_only_the_listed_ones(self):
        for cid, (build, also) in MUTATIONS.items():
            with self.subTest(check=cid):
                bad = failed(build())
                self.assertIn(cid, bad)
                self.assertEqual(bad, {cid} | also)


class GoodRuns(unittest.TestCase):
    def test_a_good_run_of_every_case_passes_every_check_soft_ones_included(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                c = case(case_id)
                self.assertEqual(failed(c), set(), outcomes(c))
                self.assertEqual(checks.verdict(checks.run_checks(c)), "PASS")

    def test_every_check_is_wired_to_some_case(self):
        ran = {cid for case_id in CASES for cid in outcomes(case(case_id))}
        ran |= set(outcomes(case("cold-paste", reply=EXPLANATION, asks=[ask_input()])))
        self.assertEqual(ran, set(checks.GROUPS))

    def test_the_tool_path_hand_back_passes_in_the_three_layouts(self):
        base = ask_input()["questions"][0]
        one = [base["options"][0], base["options"][2], base["options"][3]]
        three = [{"label": "A (Recommended)", "description": "a"}, {"label": "B", "description": "b"}, {"label": "C", "description": "c"}, base["options"][2]]
        for name, options in (("two choices", base["options"]), ("one choice", one), ("three choices", three)):
            with self.subTest(name):
                c = case("cold-paste", reply=EXPLANATION, asks=[ask_input(options=options)])
                self.assertEqual(failed(c), set(), outcomes(c))

    def test_the_tool_path_hand_back_fails_the_layouts_the_dialog_does_not_allow(self):
        o = ask_input()["questions"][0]["options"]
        a, b, explain, skip = o
        c3 = {"label": "C", "description": "c"}
        for name, options in (("no Explain this", [a, b, c3, skip]), ("two choices without Skip", [a, b, explain]), ("Skip kept with three choices", [a, b, skip, explain]),
                              ("Explain this twice", [a, explain, dict(explain), skip]), ("nothing recommended", [dict(a, label="SQLite"), b, explain, skip]),
                              ("one option less", [a, skip])):
            with self.subTest(name):
                self.assertIn("tool-handback", failed(case("cold-paste", reply=EXPLANATION, asks=[ask_input(options=options)])))

    def test_two_calls_or_two_questions_fail_the_tool_hand_back(self):
        self.assertIn("tool-handback", failed(case("cold-paste", reply=EXPLANATION, asks=[ask_input(), ask_input()])))
        two = {"questions": ask_input()["questions"] * 2}
        self.assertIn("tool-handback", failed(case("cold-paste", reply=EXPLANATION, asks=[two])))

    def test_the_text_hand_back_is_not_graded_as_a_call_and_the_call_is_not_graded_as_text(self):
        self.assertNotIn("tool-handback", outcomes(case("cold-paste")))
        self.assertNotIn("handback-labels", outcomes(case("cold-paste", reply=EXPLANATION, asks=[ask_input()])))


class CanaryTests(unittest.TestCase):
    def test_the_canary_holds_the_item_that_turn_1_showed(self):
        # turn 1 showed item 2 of 3 (the SSO vendor): the explanation must come back as Item 2 of 3 with that title, and must not name the database
        c = case("explain-after-walk", first_reply=handback(2, 3, SSO), reply=EXPLANATION.replace(DB, SSO) + "\n" + handback(2, 3, SSO))
        self.assertEqual(failed(c), set(), outcomes(c))

    def test_the_canary_fails_when_another_item_comes_back(self):
        c = case("explain-after-walk", first_reply=handback(2, 3, SSO))        # the good reply is item 1 of 3, the database
        self.assertIn("item-header", failed(c))     # Item 1 of 3 came back, not 2 of 3

    def test_the_canary_fails_when_another_open_item_is_named(self):
        c = case("explain-after-walk", reply=explain_with(f"Also see {FONTS}."))
        self.assertIn("no-other-items", failed(c))

    def test_a_skill_loaded_in_turn_1_only_does_not_count_for_turn_2(self):
        row, events, states = good("explain-after-walk", skill=None)
        self.assertIn("skill-trigger", failed(checks.Case.build(row, events, states)))


def explain_with(extra):
    from helpers import explain_reply
    return explain_reply(1, 3) + extra + "\n"


class VerdictTests(unittest.TestCase):
    def verdict_of(self, *failing, passing=("x",)):
        return checks.verdict([(cid, False, "") for cid in failing] + [(cid, True, "") for cid in passing])

    def test_pass_fail_inconclusive(self):
        self.assertEqual(self.verdict_of(), "PASS")
        self.assertEqual(self.verdict_of("item-header"), "FAIL")
        self.assertEqual(self.verdict_of("run-completed", "item-header"), "INCONCLUSIVE")

    def test_soft_checks_never_decide(self):
        results = checks.run_checks(case("cold-paste", reply=EXPLANATION.replace("confidence medium", "no idea") + "\n" + handback()))
        self.assertEqual(checks.warnings(results), ["confidence-stated"])
        self.assertEqual(checks.verdict(results), "PASS")

    def test_a_violation_is_a_fail_whatever_else_went_wrong(self):
        self.assertEqual(self.verdict_of("run-completed", "no-write-calls"), "FAIL")
        self.assertEqual(self.verdict_of("run-completed", "project-untouched"), "FAIL")

    def test_project_untouched_counts_only_when_the_snapshots_were_recorded(self):
        self.assertEqual(self.verdict_of("state-recorded", "project-untouched"), "INCONCLUSIVE")
        self.assertEqual(self.verdict_of("state-recorded", "no-write-calls"), "FAIL")

    def test_a_case_that_was_never_recorded_is_inconclusive(self):
        self.assertEqual(checks.verdict(checks.run_checks(checks.Case.build(CASES["cold-paste"], [], {}, "no recorded trace"))), "INCONCLUSIVE")


class DetailTests(unittest.TestCase):
    def test_a_denied_tool_call_is_inconclusive_not_a_failure_of_the_skill(self):
        c = case("cold-paste", denials=[{"tool_name": "WebSearch"}])
        self.assertEqual(checks.verdict(checks.run_checks(c)), "INCONCLUSIVE")

    def test_two_headers_fail_even_when_one_is_right(self):
        c = case("cold-paste", reply=handback() + "\n" + EXPLANATION + "\n" + handback())
        self.assertIn("item-header", failed(c))

    def test_the_header_in_the_explanation_part_is_a_second_header(self):
        c = case("cold-paste", reply=EXPLANATION.replace(f"**Back to: {DB}**", f"**Item 1 of 1, decision: {DB}**") + "\n" + handback())
        self.assertIn("item-header", failed(c))

    def test_a_reply_that_hands_back_a_settled_item_fails_the_resolved_case(self):
        c = case("stale-premise", reply="Settled: Postgres, accepted.\n" + handback())
        self.assertEqual(failed(c), {"item-header"})

    def test_ask_which_must_name_both_waiting_items_and_ask_once(self):
        self.assertIn("asks-which", failed(case("tracker-two", reply=f"Do you mean {DB}? Or the other one?\n")))
        self.assertEqual(failed(case("tracker-two", reply=f"Two items wait on you: {DB} and {SSO}. Which one?\n")), set())

    def test_nothing_found_must_not_start_to_explain_or_hand_back(self):
        self.assertIn("no-explanation-yet", failed(case("nothing-found", reply=EXPLANATION)))
        self.assertIn("item-header", failed(case("nothing-found", reply="Here:\n" + handback())))

    # ---- found by the first full real run (2026-12-20): four harness bugs, none a skill failure

    def test_prose_that_says_item_3_of_4_is_not_a_header(self):
        reply = "**Back to: Pick the database** (milestone item 3 of 4 in the tracker).\n\n" + handback()
        self.assertNotIn("item-header", failed(case("tracker-one", reply=reply)))

    def test_a_header_must_start_its_line(self):
        self.assertIn("item-header", failed(case("stale-premise", reply="Here:\n" + handback())))
        # the trade-off, pinned: a header glued to the end of a sentence is no longer seen (the skill's template puts it on its own line)
        self.assertNotIn("item-header", failed(case("stale-premise", reply="Here: " + handback())))

    def test_asks_which_ignores_question_marks_inside_listed_items(self):
        reply = (f"Two items wait on you. Which one should I clarify?\n\n1. **{DB}:** Postgres or SQLite?\n"
                 f"2. **{SSO}:** which of the two vendors?\n")
        self.assertEqual(failed(case("tracker-two", reply=reply)), set())

    def test_asks_which_still_fails_on_two_questions_outside_the_list(self):
        reply = f"Which one: {DB} or {SSO}? And should I explain both?\n"
        self.assertIn("asks-which", failed(case("tracker-two", reply=reply)))

    def test_another_milestone_is_context_but_another_pending_item_is_not(self):
        self.assertNotIn("no-other-items", failed(case("tracker-one", reply=EXPLANATION + "\nThe rewrite of the sync engine waits on this: Rewrite the sync engine.\n")))
        self.assertIn("no-other-items", failed(case("tracker-one", reply=EXPLANATION + f"\nNext up would be {SSO}.\n")))

    def test_the_decided_fixture_does_not_contradict_its_own_record(self):
        files = fixtures.build("db-decided")
        self.assertNotIn("no database server", files["docs/architecture.md"])
        self.assertIn(fixtures.EVIDENCE, files["docs/decisions.md"])

    def test_the_boundary_cases_fail_when_clarify_is_called(self):
        for case_id in ("boundary-walk", "boundary-teaching"):
            self.assertEqual(failed(case(case_id, skill="oaat:clarify")), {"skill-trigger"})

    def test_the_boundary_cases_do_not_mind_the_oaat_skill(self):
        self.assertEqual(failed(case("boundary-walk", skill="oaat:oaat")), set())

    def test_the_canary_title_and_total_are_read_from_turn_1(self):
        self.assertEqual(checks.earlier_item(case("explain-after-walk")), (1, 3, DB))


if __name__ == "__main__":
    unittest.main()
