"""The live oaat plugin of this repository is the skill under test: the runner and the checks point at it."""
import json
import re
import unittest

import run_evals

PLUGIN = run_evals.BUNDLED_PLUGIN
SKILL = run_evals.BUNDLED_SKILL
MANIFEST = PLUGIN / ".claude-plugin" / "plugin.json"
MARKETPLACE = PLUGIN.parents[1] / ".claude-plugin" / "marketplace.json"


class LiveSkillTests(unittest.TestCase):
    def test_the_runner_points_at_the_live_plugin(self):
        self.assertEqual(PLUGIN.name, "oaat")
        self.assertTrue(SKILL.is_file(), SKILL)
        self.assertTrue(MANIFEST.is_file(), MANIFEST)

    def test_the_manifest_names_the_plugin_oaat(self):
        self.assertEqual(json.loads(MANIFEST.read_text(encoding="utf-8"))["name"], "oaat")

    def test_the_skill_text_names_itself_oaat(self):
        self.assertRegex(SKILL.read_text(encoding="utf-8"), re.compile(r"^name: oaat$", re.M))

    def test_the_marketplace_lists_the_plugin_at_the_manifest_version(self):
        version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
        entry = next(p for p in json.loads(MARKETPLACE.read_text(encoding="utf-8"))["plugins"] if p["name"] == "oaat")
        self.assertEqual(entry["version"], version)


CLARIFY = PLUGIN / "skills" / "clarify" / "SKILL.md"


class ClarifySkillTests(unittest.TestCase):
    """The second skill of the plugin. Its own harness is evals/oaat-clarify; these keep it consistent with oaat."""

    def setUp(self):
        self.text = CLARIFY.read_text(encoding="utf-8")
        self.oaat = SKILL.read_text(encoding="utf-8")

    def test_the_directory_and_the_frontmatter_name_agree(self):
        self.assertRegex(self.text, re.compile(r"^name: clarify$", re.M))
        self.assertEqual(CLARIFY.parent.name, "clarify")

    def test_the_description_is_anchored_on_one_pending_item_and_excludes_teaching_and_walks(self):
        description = re.search(r"^description: (.+)$", self.text, re.M).group(1)
        for needle in ("Explain this", "I lost track", "Not for general teaching", "not for walking through several items"):
            self.assertIn(needle, description)

    def test_both_skills_use_the_same_fixed_option_labels_and_descriptions(self):
        for fixed in ("`Explain this`", "`Re-explain this item in depth before you decide.`", "`Skip for now`", "`Park this item and move on.`",
                      "three choices drop `Skip for now`"):
            for name, text in (("oaat", self.oaat), ("clarify", self.text)):
                self.assertIn(fixed, text, f"{fixed} missing in {name}")

    def test_oaat_routes_explain_this_to_clarify(self):
        self.assertIn("`oaat:clarify`", self.oaat)
        self.assertIn("`Explain this`", self.oaat)

    def test_the_explanation_layout_does_not_look_like_an_item_template(self):
        """The eval harness reads an `Item N of M` header plus an `Options:` label as a fallback item (checks.is_template_item)."""
        layout = re.search(r"```text\n(.*?)```", self.text, re.S).group(1)
        self.assertNotRegex(layout, r"Item\s+\d+\s+of\s+\d+|Item N of M")
        self.assertNotIn("**Options:**", layout)
        self.assertLessEqual(len(layout.splitlines()), 10)


if __name__ == "__main__":
    unittest.main()
