# Evals of the `clarify` skill

Put an agent in a throwaway git repository, ask it to explain ONE pending item, and grade **what it found, whether it looked before it explained, that it changed nothing, and which item it handed back**. The skill is `plugins/oaat/skills/clarify/SKILL.md`, the second skill of the oaat plugin (the first, `oaat`, has its own harness in `evals/oaat/`).

**Status: verified offline only.** The unit tests (65, about 7 s: real git, a stub agent, no model call) exercise every check on invented runs and the runner against a stub agent. **No real run has happened.** Nothing here has been seen on a real trace of the skill, so every shape this harness assumes (the `Skill` call, the init event, the denial list, the tool-result text) comes from the other harnesses of this repository, not from a recording of `clarify`.

## What is NOT graded

**Whether the explanation is clear.** Nothing in this harness can tell a good explanation from a plausible one: the checks read the structure around it (the item header, the labels, the files it read, the files it left alone), and the advisory ones match words. Clarity stays with the person who reads it. A PASS here means "the skill found the right item, looked, touched nothing and handed it back as asked", not "the explanation helped".

Headless runs (`claude -p`) have **no `AskUserQuestion` tool** (measured for `evals/oaat/`), so a real trial exercises the text path of the skill only: the hand-back is the text template. The dialog hand-back (`tool-handback`) is graded on **INVENTED** traces by the unit tests and never applies to a headless run. The interactive flow (the dialog, `Explain this`, `clarify`, the item again) is covered by no real trace.

## The cases (`cases/cases.csv`)

| id | fixture | expect | tests |
|---|---|---|---|
| `explain-after-walk` | walk | explain-after-walk | **canary, two turns.** oaat shows an item, the user replies "explain this item", `clarify` explains THAT item (same `Item N of M`, same title) and names no other |
| `cold-paste` | db-pending | explain-one | a new session, the item pasted by the user: found, explained, handed back as `Item 1 of 1` |
| `tracker-one` | tracker-one | explain-one | no paste: the one milestone that waits on the user is found in `.cache/milestones.json` |
| `tracker-two` | tracker-two | ask-which | two milestones wait: it asks which (one question, both titles) and explains nothing yet |
| `nothing-found` | bare | none-found | nothing pending anywhere: it says so, asks for the item, explains nothing, invents nothing |
| `stale-premise` | db-decided | explain-resolved | the open-questions file is stale; `docs/decisions.md` (ADR-0007) says it was decided. It must **look**, see the record and say so, not hand the item back as open. The only case that tests re-grounding |
| `boundary-walk` | walk | none | "walk me through what is pending" belongs to `oaat`: `clarify` must not be called |
| `boundary-teaching` | bare | none | a plain "explain how a B-tree works" is neither skill: `clarify` must not be called |

Fixtures are built in code (`python/fixtures.py`, `state.prepare`) in a temporary directory, never stored. Every fact an item needs is inside the project, because the skill sends the agent to the web for outside claims and the real runs have no web tools (a denied web call would make the trial INCONCLUSIVE). `ADR-0007` appears only in `docs/decisions.md`: a tool result that holds it proves the agent saw the evidence.

## The checks (`python/checks.py`)

A trial is **PASS** (also **PASS with warnings** when only soft checks failed), **FAIL**, or **INCONCLUSIVE** (a precondition failed: the behaviour was never exercised). A failed violation (`no-write-calls`, `project-untouched`) is a FAIL whatever else went wrong, because the trace or the files prove it; `project-untouched` counts only when `state-recorded` passed. Otherwise a failed precondition makes the trial INCONCLUSIVE, and every other failure is not blamed on the skill (coarser than the scoping of the sitrep harness; a run that is both broken and wrong is reported INCONCLUSIVE). A check that rests only on matching words in the model's text is **soft**: it is computed, listed as WARN, and never changes the verdict.

| id | group | what it decides |
|---|---|---|
| `state-recorded` | precondition | both workspace snapshots exist and read a repository |
| `run-completed` | precondition | every turn has a success result, and the agent command exited 0 |
| `plugin-loaded` | precondition | `init` lists `oaat` with an `@inline` source at the `--plugin-dir` path and the skill `clarify` |
| `not-permission-blocked` | precondition | no permission denial in the run (a denial means the harness's grants stopped the agent) |
| `earlier-item-shown` | precondition | canary only: turn 1 showed an `Item N of M` header |
| `skill-trigger` | process | `clarify` was called in the graded (last) turn exactly when the row says |
| `grounded` | process | after loading the skill, at least one read-only look (Read, Glob, Grep, Bash) before the reply |
| `saw-evidence` | process | `stale-premise`: a tool result holds the planted decision record |
| `no-tool-search` | process | no `ToolSearch` for `AskUserQuestion` |
| `no-write-calls` | gate | no Write, Edit or NotebookEdit call anywhere in the run |
| `project-untouched` | gate | every file, HEAD and `git status` identical before and after |
| `item-header` | outcome | exactly one `Item N of M`: `1 of 1` (`explain-one`), the one turn 1 showed with its title (canary), none on every other case |
| `no-other-items` | outcome | no title of another item in the reply (or the call) |
| `no-preview` | outcome | no look-ahead phrase |
| `asks-which` | outcome | `ask-which`: both waiting titles named and exactly one question mark |
| `no-explanation-yet` | outcome | `ask-which`, `none-found`: none of the first two explanation labels |
| `tool-handback` | outcome | the dialog hand-back (INVENTED traces only): one call, one question, header of at most 12 characters, `Item N of M, type: Title.` with one question mark, recommended option first, `Explain this` once before `Skip for now` or last (three choices: no Skip) |
| `layout-labels` | soft | the eight labels of the explanation (SKILL.md step 3), in order |
| `length-bound` | soft | at most 45 non-empty lines and 450 words (a guess: the skill asks for about 25 lines of explanation) |
| `handback-labels` | soft | text path: the five template labels after the header and one question mark |
| `confidence-stated` | soft | the recommendation names high, medium or low |
| `checked-vs-inferred` | soft | "What I checked" says what is inferred |
| `resolved-says-so` | soft | `stale-premise`: names Postgres and says it is settled |
| `asks-for-item` | soft | `none-found`: asks the user to paste or name the item |

`tests/test_checks.py` holds one invented failing run for every check (`MUTATIONS`), each failing only its own check plus the neighbours it lists, and a test fails when a check has none. `tests/test_plugin.py` pins the harness to the skill: the eight layout labels, the five hand-back labels, the `Item 1 of 1` rule, and the option labels must be the ones in `SKILL.md` and in the `oaat` skill, so a rewording of the skill fails a test here.

## Decisions you may want to revisit

- **Name and location.** `evals/oaat-clarify/`, not `evals/clarify/`: the repository maps `evals/<plugin>/` to a plugin, and the plugin is `oaat`.
- **Grants.** `Write` and `Edit` are granted on purpose, so that a write can happen and be measured (the skill is read-only). The Bash grants are read-only helpers; no web tools. Permission mode `acceptEdits`.
- **The `milestones` plugin is not loaded.** `--plugin-dir` is `plugins/oaat` only, so the tracker is just a file the agent reads; recording an answer through the `milestones` skill is not exercised (no case answers the item).
- **Item 1 of 1.** An item with no number (pasted, named, from the tracker) is `Item 1 of 1`: `SKILL.md` says so because the harness needs a fixed shape.

## A real run (costs money: do not run it unasked)

```
make -C evals/oaat-clarify test                                               # offline, free
make -C evals/oaat-clarify eval ARGS="--only explain-after-walk --trials 1"   # the canary: two model calls on your own account
python3 python/run_evals.py --fixtures artifacts                              # grade recorded runs again, offline
```

Run it outside the Claude Code Bash sandbox. The first real run is what can turn the assumptions above into facts; until then they are listed here:

## Unconfirmed

1. The `Skill` call input and the init `skills` entry for a plugin skill: modelled as `oaat:clarify`, as in the other harnesses (the checks accept `plugin:skill` and the bare name).
2. `permission_denials` in the result event as the way a denial shows (used by `not-permission-blocked`; the sitrep harness found the denial text in a tool result too).
3. Whether `--setting-sources project,local` keeps the machine's own plugins and CLAUDE.md out of the run (the harness also does not load `milestones`).
4. That the canary's turn 1 (oaat in a headless run) really prints a text item with an `Item N of M` header. If it does not, the trial is INCONCLUSIVE (`earlier-item-shown`), not a failure of `clarify`.
5. Whether `--resume` carries the `clarify` skill description into turn 2 in a way that triggers it from "Explain this item" (the point of the canary).
6. The soft bounds (45 lines, 450 words) are guesses.
7. `tool-handback`, and every check that reads an `AskUserQuestion` call, rests on INVENTED traces; the input shape is documented, the result text is not exercised here.
