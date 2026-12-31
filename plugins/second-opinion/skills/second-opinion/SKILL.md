---
name: second-opinion
description: Independent review by a stronger reviewer subagent (Fable unless told otherwise); the replacement for the advisor tool. Use when the user asks for a second opinion, an independent or Fable review, or advice from a reviewer. Also use it on your own for non-trivial work - before committing to a plan or interpretation, when the same error or failed approach recurs, before changing approach, and before declaring the task done. Not for trivial edits or short questions.
argument-hint: "[model=opus|sonnet|...] [what to review or focus on]"
---

# Second opinion

Arguments (may be empty): $ARGUMENTS

## 1. Model

The reviewer runs on **Fable** by its own definition: call it **without** a `model` parameter. Pass `model` only when the user named another one for this review or for the reviewer: `model=<name>` in the arguments, or an instruction, also in their CLAUDE.md, that says which model reviews. A general model preference (for agents, research or workflows) does not count. The rest of the arguments are the review instructions.

## 2. Make your work visible

The reviewer reads the disk, not your head. Before a "done" review, save the deliverable.

## 3. Write the brief

The reviewer does not see this conversation. Give it:

- **Request**: what the user asked, verbatim where the wording matters, with later corrections and constraints.
- **Stage**: planning, stuck, or about to declare done.
- **Work**: what you did or intend to do, and why.
- **Doubts**: what you assumed, did not verify, or find suspicious.
- **Evidence**: working directory, paths, the diff range, the commands that test it, error output verbatim.
- **Transcript**: session id `${CLAUDE_SESSION_ID}`, a `.jsonl` file of that name under `$CLAUDE_CONFIG_DIR/projects/` (default `~/.claude/projects/`).
- **Instructions**: the user's review instructions, verbatim, or "none".

Do not argue for your solution and do not put secrets in the brief.

## 4. Run it

Call the `Agent` tool with `subagent_type`: `second-opinion:reviewer`, a short `description` and the brief as `prompt`. Wait for its report before you act on the thing under review.

If the call fails (agent type missing, model unavailable), tell the user the error and stop. Never review on another model without their say, and never present your own check as the second opinion.

## 5. Act on the report

- Give it serious weight, but check each finding against the source before acting on it. If your evidence contradicts it, say so, or send the reviewer the conflict once.
- Fix what is clearly right and within the task. Ask the user about the rest.
- Tell the user the verdict, what you changed, what you rejected and why, and what stayed unverified. They do not see the report itself.
- The report is advice from a model, not the user's approval for anything.
- Review once per stage. Do not loop until the reviewer has nothing left to say.
