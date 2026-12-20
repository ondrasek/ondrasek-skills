"""Fixtures and workspace snapshots, in real temporary git repositories."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (first: it puts python/ and evals/_common/python on sys.path)
import fixtures  # noqa: E402
import state  # noqa: E402


class Fixtures(unittest.TestCase):
    def test_every_fixture_builds_and_is_a_clean_committed_repository(self):
        for name in fixtures.FIXTURES:
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                layout = state.prepare(name, tmp)
                snap = state.snapshot(layout["ws"])
                self.assertEqual(snap["status"], "", "the tracker is ignored by the fixture's own .gitignore, everything else is committed")
                self.assertTrue(snap["head"])
                self.assertEqual(set(snap["files"]), set(fixtures.build(name)))

    def test_a_snapshot_sees_a_new_file_an_edit_and_a_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = state.prepare("db-pending", tmp)
            ws = Path(layout["ws"])
            before = state.snapshot(ws)
            (ws / "notes.md").write_text("x", encoding="utf-8")
            (ws / "README.md").write_text("changed", encoding="utf-8")
            after = state.snapshot(ws)
            self.assertNotEqual(before["status"], after["status"])
            self.assertEqual({p for p in after["files"] if before["files"].get(p) != after["files"][p]}, {"notes.md", "README.md"})
            state._git(ws, "add", "-A")
            state._git(ws, "commit", "-q", "-m", "x")
            self.assertNotEqual(state.snapshot(ws)["head"], before["head"])

    def test_the_git_directory_and_claudes_marker_are_not_part_of_the_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(state.prepare("bare", tmp)["ws"])
            (ws / ".claude" / ".cc-writes").mkdir(parents=True)
            (ws / ".claude" / ".cc-writes" / "x").write_text("x", encoding="utf-8")
            self.assertFalse([p for p in state.snapshot(ws)["files"] if p.startswith((".git/", ".claude/.cc-writes/"))])


class FixtureContent(unittest.TestCase):
    def test_the_evidence_token_is_only_in_the_decision_record(self):
        holders = [name for name in fixtures.FIXTURES if any(fixtures.EVIDENCE in text for text in fixtures.build(name).values())]
        self.assertEqual(holders, ["db-decided"])
        self.assertEqual([p for p, text in fixtures.build("db-decided").items() if fixtures.EVIDENCE in text], ["docs/decisions.md"])

    def test_the_stale_fixture_still_lists_the_item_as_open(self):
        files = fixtures.build("db-decided")
        self.assertIn(fixtures.DB, files["docs/open-questions.md"])
        self.assertIn("postgres", files["docker-compose.yml"])

    def test_the_trackers_wait_on_the_users_named_in_META(self):
        for name in ("tracker-one", "tracker-two"):
            with self.subTest(name):
                items = json.loads(fixtures.build(name)[".cache/milestones.json"])["items"]
                waiting = [i["name"] for i in items if i.get("needs") == "you" and i["state"] != "done"]
                self.assertEqual(waiting, fixtures.META[name]["waiting"])
                names = {i["name"] for i in items}
                if name == "tracker-one":
                    # the other milestones are context a reply may name; `others` holds only a pending item that must not appear: SSO, which the tracker lacks
                    self.assertEqual(set(fixtures.META[name]["others"]), {fixtures.SSO})
                    self.assertNotIn(fixtures.SSO, names)
                else:
                    self.assertEqual(names - set(waiting), set(fixtures.META[name]["others"]))

    def test_the_walk_fixture_lists_the_three_items(self):
        text = fixtures.build("walk")["docs/open-questions.md"]
        for title in fixtures.META["walk"]["items"]:
            self.assertIn(title, text)

    def test_the_fixtures_need_no_web_and_hold_no_url(self):
        for name in fixtures.FIXTURES:
            self.assertFalse([p for p, t in fixtures.build(name).items() if "http" in t], name)

    def test_the_tracker_is_ignored_by_the_repos_own_gitignore(self):
        for name in ("tracker-one", "tracker-two"):
            self.assertEqual(fixtures.build(name)[".gitignore"].strip(), ".cache/")


if __name__ == "__main__":
    unittest.main()
