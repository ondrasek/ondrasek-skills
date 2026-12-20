# Evals of the `clarify` skill

Put an agent in a throwaway git repository, ask it to explain ONE pending item, and grade **what it found, whether it looked before it explained, that it changed nothing, and which item it handed back**. The skill is `plugins/oaat/skills/clarify/SKILL.md`, the second skill of the oaat plugin (the first, `oaat`, has its own harness in `evals/oaat/`).

**Status: verified offline, plus two real runs (below): 23 of 24 trials pass, 1 INCONCLUSIVE, 0 FAIL, mixing a re-grade and a re-run.** Before it: one real run of one case. The unit tests (65, about 7 s: real git, a stub agent, no model call) exercise every check on invented runs and the runner against a stub agent. **One real run exists: the canary `explain-after-walk`, 1 trial, run by the author on 2026-12-17 (Claude Code 2.1.351, model `claude-sonnet-5-5`, outside the sandbox, $0.1516): PASS, 18 of 18 checks (precondition 5/5, process 3/3, gate 2/2, outcome 3/3, soft 5/5, no warning).** The other seven cases have never run for real, and one trial says nothing about a rate: run `--trials 3` before trusting one.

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
| `length-bound` | soft | at most 45 non-empty lines and 600 words (a guess; first set to 450, raised after 13 real replies ran 434 to 516 words: the skill's own bound is about 25 lines) |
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

## The first full real run (2026-12-20, 8 cases x 3 trials, $1.89, Claude Code 2.1.351)

As graded: **cases 5/8, trials 15/24 (62%), 1 INCONCLUSIVE, 8 FAIL.** I then read the traces. Four of the failures were bugs of the harness, not of the skill; I fixed them (each has a regression test) and graded the same 24 recorded trials again: **cases 6/8, trials 20/24 (83%), 1 INCONCLUSIVE, 3 FAIL.** That second number is a re-grade of recorded runs after I changed the checks, not a fresh measurement: it is optimistic by construction. Only a new run settles `stale-premise`.

| What failed | Whose fault | What I did |
|---|---|---|
| `tracker-two` x3, `asks-which`: 3 question marks, expected 1 | **harness.** The reply was correct (it asked which one, both titles named); two of the marks sat inside the quoted milestone descriptions ("Postgres or SQLite for the sync service?") | the check counts question marks outside list lines only |
| `tracker-one` trial 2, `item-header`: `[(3, 4), (1, 1)]` | **harness.** "milestone item 3 of 4" in prose matched the header pattern, which was case-insensitive and unanchored | a header must be capitalised and start its line (a header glued to the end of a sentence is no longer seen: pinned in a test) |
| `tracker-one` trial 3, `no-other-items`: named "Rewrite the sync engine" | **harness, a judgement call.** That milestone is work in progress that the item blocks, context rather than another pending item | `others` of `tracker-one` is now only the SSO decision, which the tracker does not hold. Naming another waiting item still fails |
| `stale-premise` x3, `item-header` (+ 1 INCONCLUSIVE on a denied Bash loop) | **harness fixture.** `docs/architecture.md` said "no database server on the laptop" next to ADR-0007 "use Postgres", so the agent correctly saw a contradiction and handed the item back to be reconsidered | `db-decided` now ships an architecture note ("runs on a server we operate") that does not contradict the ADR. **Not re-run**: the old traces still fail, so this case's real result is open |
| `tracker-one` trial 1, `stale-premise` trial 2: `no-tool-search` | **the skill (2 of 24 trials).** `SKILL.md` says "if it is not in your tool list, do not search for it"; the agent ran `ToolSearch select:AskUserQuestion` anyway (a headless run has no such tool) | **left as a hard FAIL, no change made.** A wording change to the skill is the user's call (it needs a version bump) |
| soft warnings: `length-bound` x4 (463 to 516 words) | guess of the harness | bound raised to 600 words |

**Skill observations that no check fails on** (read in the traces, small numbers): in `tracker-one` trial 2 the hand-back did not use the five template labels (`handback-labels` WARN); in trial 1, after the `ToolSearch` detour, the explanation came as one text block and the hand-back as a second, so the graded reply (the last block) held only the hand-back and the layout WARNs fired on a reply that was probably explained in the block before it. `explain-after-walk` passed 3/3 and `cold-paste`, `nothing-found`, `boundary-walk` and `boundary-teaching` 3/3 each; `boundary-*` is the evidence that `clarify` does not trigger on "walk me through" or on a plain "explain how a B-tree works" (6 of 6).

### The re-run after the fixes (2026-12-20, oaat 0.4.1, $0.47)

I tightened the `clarify` wording (the ToolSearch rule is now its own bold sentence, as in `oaat`; oaat 0.4.1) and ran the two cases that had failed on the skill or the fixture, 3 trials each:

- `tracker-one`: **3/3 PASS, no warnings, no ToolSearch.** Before: 2/3 (a ToolSearch). Three trials cannot show that the wording fixed it: the old rate was 2 in 24 trials.
- `stale-premise` (fixture without the contradiction): **2/3 PASS, 1 INCONCLUSIVE, 0 FAIL.** The two passes handed back no open item and said the decision was recorded. The third trial was stopped by the harness's Bash grants: the agent ran `for f in ...; do cat $f; done`, which is not on the read-only list (the same denial as in the first run, so 2 of 6 stale trials hit it). Left as it is: allowing loops would widen what a read-only agent can write, and INCONCLUSIVE is the right verdict.

The other six cases were not run again with 0.4.1. **Best current picture, mixing runs: 23 of 24 trials pass, 1 INCONCLUSIVE, 0 FAIL** (18 trials from the first run re-graded with the fixed checks, 6 from the re-run). Treat the 18 as re-graded and the 6 as the only measurement of the 0.4.1 skill.

## Confirmed by the first real run (canary, 2026-12-17, Claude Code 2.1.351)

1. The plugin skill shows as `oaat:clarify` and `oaat:oaat` in the init `skills` list and in the `Skill` call input; the plugin is listed as `oaat@inline`.
2. `AskUserQuestion` is not in the `tools` of a headless run, so the real trial exercised the text hand-back, as assumed.
3. Turn 1 (`oaat`) printed a text item with an `Item N of M` header (`Item 1 of 3, decision: Pick the database`); turn 2 (`--resume`) loaded `clarify`, looked (two Bash calls: `git ls-files`, `grep`, then `cat` of the README and the architecture note) and handed back `Item 1 of 3` with the same title. Both result events had `permission_denials: []`.
4. The init `plugins` list held `oaat@inline` and the built-in plugins only: none of the author's user-level plugins (`auto-commit`, `milestones`, `sitrep`) were loaded, so `--setting-sources project,local` isolated the plugins. Whether it also kept the user's CLAUDE.md out is not shown.

**What the run showed about the skill (one trial, an observation and not a rate):** turn 1's `oaat` recommended Postgres without reading `docs/architecture.md`, which says the laptop has no database server. `clarify`, re-grounding in turn 2, read it, said "my earlier Postgres advice ... was wrong" and recommended SQLite. That is the behaviour the skill exists for. The graded reply was 24 lines and 434 words: inside the soft bound (450 words) but close to it, so the bound is a guess near the edge.

## Unconfirmed

1. (confirmed, see above) The `Skill` call input and the init `skills` entry.
2. `permission_denials` in the result event as the way a denial shows (the field exists, empty, in the real run; a non-empty entry has not been seen here; the sitrep harness found the denial text in a tool result too).
3. Whether `--setting-sources project,local` also keeps the machine's CLAUDE.md out of the run (the plugins are confirmed above).
4. How often turn 1 prints a text item at all (once, it did): if it does not, the trial is INCONCLUSIVE (`earlier-item-shown`), not a failure of `clarify`.
5. How reliably `--resume` triggers `clarify` from "Explain this item": it did once (1 of 1).
6. The soft bounds (45 lines, 450 words) are guesses; the one real reply was 24 lines and 434 words.
7. `tool-handback`, and every check that reads an `AskUserQuestion` call, rests on INVENTED traces; the input shape is documented, the result text is not exercised here.
