"""The runner end to end against a stub agent that runs in real temporary git repositories: no model call."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (first: it puts python/ and evals/_common/python on sys.path)
import checks  # noqa: E402
import run_evals  # noqa: E402

STUB = Path(__file__).resolve().parent / "stub_agent.py"
CMD = f"{sys.executable} {STUB} {{prompt}}"


class Runner(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="clarify-runner-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_main(self, *args, mode="good", env=None):
        out = io.StringIO()
        old = os.environ.get("STUB_MODE")
        os.environ["STUB_MODE"] = mode
        try:
            code = run_evals.main(["--agent-cmd", CMD, "--out", str(self.tmp / "out"), *args], stream=out)
        finally:
            os.environ.pop("STUB_MODE", None) if old is None else os.environ.__setitem__("STUB_MODE", old)
        return code, out.getvalue()

    def results(self):
        return {p["id"]: p for p in json.loads((self.tmp / "out" / "results.json").read_text(encoding="utf-8"))["prompts"]}

    def test_a_good_stub_passes_every_case_and_the_exit_code_is_zero(self):
        code, report = self.run_main()
        self.assertEqual(code, 0, report)
        self.assertEqual({k: v["trials"][0]["verdict"] for k, v in self.results().items()}, {k: "PASS" for k in helpers.CASES})
        self.assertIn("pass rate 100%", report)

    def test_the_canary_runs_two_turns_and_the_second_resumes_the_first(self):
        code, report = self.run_main("--only", "explain-after-walk")
        self.assertEqual(code, 0, report)       # the stub exits when --resume is missing on turn 2 or present on turn 1
        trial = self.results()["explain-after-walk"]["trials"][0]
        self.assertEqual({c["id"] for c in trial["checks"]} >= {"earlier-item-shown", "item-header"}, True)

    def test_a_workspace_write_is_a_fail_proven_by_the_files_and_the_trace(self):
        code, report = self.run_main("--only", "cold-paste", mode="writes")
        self.assertEqual(code, 1)
        trial = self.results()["cold-paste"]["trials"][0]
        self.assertEqual(trial["verdict"], "FAIL")
        self.assertEqual({c["id"] for c in trial["checks"] if not c["pass"]}, {"no-write-calls", "project-untouched"})

    def test_a_skill_that_never_loads_is_a_fail(self):
        code, _ = self.run_main("--only", "cold-paste", mode="no-skill")
        self.assertEqual((code, self.results()["cold-paste"]["trials"][0]["verdict"]), (1, "FAIL"))

    def test_a_crash_is_inconclusive_not_a_failure(self):
        code, report = self.run_main("--only", "cold-paste", mode="crash")
        trial = self.results()["cold-paste"]["trials"][0]
        self.assertEqual((code, trial["verdict"]), (1, "INCONCLUSIVE"))
        self.assertIn("exited 1", trial["run_note"])

    def test_a_good_trace_with_a_non_zero_exit_is_inconclusive(self):
        _, _ = self.run_main("--only", "cold-paste", mode="exits-nonzero")
        trial = self.results()["cold-paste"]["trials"][0]
        self.assertEqual(trial["verdict"], "INCONCLUSIVE")
        self.assertIn("exited 3", trial["run_note"])

    def test_recorded_runs_grade_offline_to_the_same_verdicts(self):
        self.run_main("--only", "stale-premise,tracker-two")
        code, report = self.run_main("--fixtures", str(self.tmp / "out"), "--only", "stale-premise,tracker-two")
        self.assertEqual(code, 0, report)
        self.assertIn("pass rate 100%", report)

    def test_a_case_with_no_recorded_trace_is_inconclusive_with_fixtures(self):
        (self.tmp / "empty").mkdir()
        code, report = self.run_main("--fixtures", str(self.tmp / "empty"), "--only", "cold-paste")
        self.assertEqual(code, 1)
        self.assertIn("INCONCLUSIVE", report)
        self.assertIn("no recorded trace", report)

    def test_a_trace_without_its_state_file_is_inconclusive(self):
        self.run_main("--only", "cold-paste")
        (self.tmp / "out" / "cold-paste.state.json").unlink()
        code, report = self.run_main("--fixtures", str(self.tmp / "out"), "--only", "cold-paste")
        self.assertEqual(code, 1)
        self.assertIn("INCONCLUSIVE", report)

    def test_trials_are_numbered_in_the_artifact_names(self):
        self.run_main("--only", "cold-paste", "--trials", "2")
        self.assertTrue((self.tmp / "out" / "cold-paste.1.jsonl").is_file() and (self.tmp / "out" / "cold-paste.2.state.json").is_file())

    def test_bad_arguments_exit_2(self):
        self.assertEqual(self.run_main("--trials", "0")[0], 2)
        self.assertEqual(self.run_main("--only", "no-such-case")[0], 2)
        bad = self.tmp / "bad.csv"
        bad.write_text("id\nx\n", encoding="utf-8")
        self.assertEqual(self.run_main("--cases", str(bad))[0], 2)

    def test_a_missing_agent_program_stops_the_run(self):
        with self.assertRaises(SystemExit):
            run_evals.main(["--agent-cmd", "no-such-program-xyz {prompt}", "--out", str(self.tmp / "out"), "--only", "cold-paste"], stream=io.StringIO())

    def test_the_default_agent_command_is_isolated_and_read_only_by_grant(self):
        cmd = run_evals.DEFAULT_AGENT_CMD
        for needed in ("--setting-sources project,local", "--permission-mode acceptEdits", "env -u CLAUDE_PROJECT_DIR", "{prompt}", "--max-budget-usd"):
            self.assertIn(needed, cmd)
        self.assertNotIn("--bare", cmd)
        grants = run_evals.ALLOWED.split(",")
        self.assertTrue({"Skill", "Read", "Glob", "Grep", "Write", "Edit"} <= set(grants), "Write and Edit are granted on purpose, so a write can be measured")
        self.assertFalse([g for g in grants if g.startswith(("WebFetch", "WebSearch"))], "no web tools: every fact of a fixture is in the project")
        self.assertFalse([g for g in grants if g.startswith(("Bash(sed", "Bash(rm", "Bash(git commit", "Bash(git push"))])

    def test_the_report_names_failures_and_warnings(self):
        results = {"label": "", "trials": 1, "prompts": [{"id": "x", "kind": "cold", "expect": "explain-one", "should_trigger": True, "trials": [{
            "trial": 1, "verdict": "PASS", "passed": True, "warnings": ["length-bound"], "run_note": "", "cost": None, "turns": 3, "duration_ms": 1,
            "checks": [{"id": "length-bound", "group": "soft", "pass": False, "notes": "50 lines"}]}]}]}
        text = "\n".join(run_evals.format_report(results))
        self.assertIn("[WARN]: length-bound: 50 lines", text)
        self.assertIn("WARN (advisory, not in the verdict) on 1 trial(s)", text)
        self.assertEqual(checks.GROUPS["length-bound"], "soft")


if __name__ == "__main__":
    unittest.main()
