"""The harness is pinned to the skill it grades: the labels, the numbering rule and the plugin it points at."""
import json
import re
import unittest

import helpers  # noqa: F401  (first: it puts python/ and evals/_common/python on sys.path)
import checks  # noqa: E402
import run_evals  # noqa: E402

PLUGIN = run_evals.PLUGIN
SKILL = PLUGIN / "skills" / "clarify" / "SKILL.md"
OAAT = PLUGIN / "skills" / "oaat" / "SKILL.md"


class Pinned(unittest.TestCase):
    def setUp(self):
        self.text = SKILL.read_text(encoding="utf-8")

    def test_the_harness_points_at_the_oaat_plugin_which_holds_both_skills(self):
        self.assertEqual(PLUGIN.name, "oaat")
        self.assertTrue(SKILL.is_file() and OAAT.is_file())
        self.assertEqual(json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"], checks.PLUGIN)
        self.assertEqual(checks.SKILL, "clarify")

    def test_the_layout_labels_are_the_ones_of_the_skills_step_3(self):
        block = re.search(r"```text\n(.*?)```", self.text, re.S).group(1)
        found = [re.match(r"\*\*(.+?)(?::\*\*|\*\*)", line).group(1).strip().lower() for line in block.splitlines() if line.startswith("**")]
        found = [re.sub(r":.*", "", label) for label in found]
        self.assertEqual(found, list(checks.LAYOUT_LABELS))

    def test_the_hand_back_labels_are_the_ones_of_the_text_template(self):
        step5 = self.text.split("**Without the tool**")[1]
        shown = ("`**What it is:**`", "`**Why it matters:**`", "`**Options:**`", "`**Recommendation:**`", "`**One question:**`")
        self.assertEqual([label.strip("`*:").lower() for label in shown], list(checks.HANDBACK_LABELS))
        for label in shown:
            self.assertIn(label, step5)

    def test_the_numbering_rule_the_checks_rely_on_is_written_down(self):
        self.assertIn("`Item 1 of 1`", self.text)
        self.assertIn("pasted", self.text)

    def test_the_option_labels_and_limits_the_tool_check_uses_are_the_skills(self):
        for label in (checks.EXPLAIN, checks.SKIP, "Re-explain this item in depth before you decide.", "Park this item and move on."):
            self.assertIn(label, self.text)
            self.assertIn(label, OAAT.read_text(encoding="utf-8"))
        self.assertEqual(checks.MAX_HEADER, 12)
        self.assertIn("at most 12 characters", self.text)

    def test_the_skill_forbids_the_search_the_check_looks_for(self):
        self.assertIn("do not search for it", self.text)
        self.assertEqual(checks.TOOL, "AskUserQuestion")

    def test_the_explanation_layout_stays_apart_from_the_item_template(self):
        block = re.search(r"```text\n(.*?)```", self.text, re.S).group(1)
        self.assertNotRegex(block, r"Item\s+(N|\d+)\s+of\s+(M|\d+)")
        self.assertNotIn("**Options:**", block)


if __name__ == "__main__":
    unittest.main()
