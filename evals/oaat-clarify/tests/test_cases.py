"""The case table: validation, and what the shipped table covers."""
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (first: it puts python/ and evals/_common/python on sys.path)
import cases  # noqa: E402
import fixtures  # noqa: E402

HEADER = "id,should_trigger,kind,fixture,expect,prompt,reply\n"


class Shipped(unittest.TestCase):
    def setUp(self):
        self.rows = cases.load_cases(helpers.UNIT / "cases" / "cases.csv")

    def test_every_expect_and_kind_is_exercised(self):
        self.assertEqual({r.expect for r in self.rows}, set(cases.EXPECTS))
        self.assertEqual({r.kind for r in self.rows}, set(cases.KINDS))

    def test_every_fixture_is_used(self):
        self.assertEqual({r.fixture for r in self.rows}, set(fixtures.FIXTURES))

    def test_the_two_boundary_cases_must_not_trigger_clarify_and_the_others_must(self):
        self.assertEqual({r.id for r in self.rows if not r.should_trigger}, {"boundary-walk", "boundary-teaching"})

    def test_only_the_canary_has_a_second_turn(self):
        self.assertEqual({r.id for r in self.rows if r.reply}, {"explain-after-walk"})

    def test_a_triggering_prompt_does_not_name_the_skill_or_the_label(self):
        for r in self.rows:
            with self.subTest(r.id):
                self.assertNotIn("clarify", (r.prompt + r.reply).lower().replace("clarify this pending decision", "").replace("clarify the pending decision", ""))
                self.assertNotIn("oaat", (r.prompt + r.reply).lower())

    def test_the_boundary_walk_prompt_is_the_canarys_first_turn(self):
        by = {r.id: r for r in self.rows}
        self.assertEqual(by["boundary-walk"].prompt, by["explain-after-walk"].prompt)


class Validation(unittest.TestCase):
    def load(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.csv"
            path.write_text(HEADER + body, encoding="utf-8")
            return cases.load_cases(path)

    def bad(self, body, needle):
        with self.assertRaises(ValueError) as caught:
            self.load(body)
        self.assertIn(needle, str(caught.exception))

    def test_a_valid_row(self):
        self.assertEqual(self.load("a,true,cold,bare,none-found,hello,\n")[0].expect, "none-found")

    def test_problems_are_named(self):
        self.bad("A,true,cold,bare,none-found,p,\n", "id must be")
        self.bad("a,true,cold,bare,none-found,p,\na,true,cold,bare,none-found,p,\n", "duplicate id")
        self.bad("a,yes,cold,bare,none-found,p,\n", "should_trigger")
        self.bad("a,true,odd,bare,none-found,p,\n", "kind must be")
        self.bad("a,true,cold,nowhere,none-found,p,\n", "fixture must be")
        self.bad("a,true,cold,bare,odd,p,\n", "expect must be")
        self.bad("a,true,cold,bare,none,p,\n", "expect=none goes with should_trigger=false")
        self.bad("a,false,cold,bare,none-found,p,\n", "expect=none goes with should_trigger=false")
        self.bad("a,true,canary,walk,explain-after-walk,p,\n", "a reply is required")
        self.bad("a,true,cold,bare,none-found,p,second\n", "not allowed otherwise")
        self.bad("a,true,cold,bare,none-found, ,\n", "prompt is empty")

    def test_the_columns_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.csv"
            path.write_text("id,prompt\na,b\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                cases.load_cases(path)


if __name__ == "__main__":
    unittest.main()
