# ondrasek-skills

Claude Code plugin marketplace (`ondrasek-skills`) holding personal agent skills.

## Structure

- `.claude-plugin/marketplace.json` — catalog; every plugin must be listed here.
- `plugins/<name>/.claude-plugin/plugin.json` — plugin manifest.
- `plugins/<name>/skills/<skill>/SKILL.md` — skills; `description` frontmatter drives triggering.
- `plugins/<name>/agents/<agent>.md` — subagents (type `<plugin>:<agent>`).

- `tests/milestones/` — unit tests of the `milestones` plugin (script, statusline, `hooks/` reminder).
- `tests/auto-commit/`, `tests/block-force-push/` — tests of the two git hook plugins (`plugins/<name>/hooks/`).
- `evals/_common/` — `agent_trace.py` and `runner_cmd.py`, imported by all seven harnesses; never copy them into a harness.
- `evals/<plugin>/` — evals for `oaat` (ported from the PA015 sample), `oaat-clarify` (its second skill, `clarify`), `agent-md-audit`, `auto-commit`, `block-force-push`, `milestones`, `sitrep`: workspace-state ground truth, fixtures built in code, PASS/FAIL/INCONCLUSIVE. `second-opinion` (agent + skill, prompt only) has no tests or evals yet.

## Rules

- After any change run `claude plugin validate . --strict`; fix all errors and warnings.
- Adding or removing a plugin: update `marketplace.json` and the plugin table in `README.md`.
- Keep `version` in `plugin.json` and `marketplace.json` in sync; bump on user-visible changes.
- Skill directory name must match the `name` in its `SKILL.md`.
- Run `python3 -m unittest discover -s tests/milestones`, `make -C evals/oaat test` and `make -C evals/oaat-clarify test` (offline) after touching `milestones` or `oaat`.
- After touching any plugin or its evals run `make -C evals/<plugin> test` (offline); after touching `evals/_common` run `make -C evals/_common test-all`.
- Never run `make -C evals/<plugin> eval` unasked: it spends model calls (and web fetches) on the user's account.
- Never commit a live `CLAUDE.md`, `AGENTS.md`, `.claude/` or `.cache/milestones.json` under `evals/`: the harnesses build fixtures in code.
- Plugin names cannot start with `claude-`, `anthropic-` or `cc-plugin-`: the validator rejects them.
- `oaat` and `sitrep` read `.cache/milestones.json` and write it only through the `milestones` skill; never hardcode another plugin's path.
- A plugin cannot register a statusline: it is a user setting (recipe in `README.md`).
- Bash commands containing force-push text (even in a heredoc) are blocked by the user-level force-push hook: write such test data and docs with the Write or Edit tool.
