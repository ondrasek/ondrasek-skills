---
name: clarify
description: Use when the user wants ONE pending decision, question or risk explained, clarified or refined in depth, usually an item the oaat skill raised that they picked "Explain this" on, or one they come back to cold after switching context or agents ("explain this", "clarify", "make it clearer", "refine this", "I lost track", "remind me what this decision is", "what was this about"). Re-orients them on that one item and discusses it until they can decide. Not for general teaching or explaining a topic, and not for walking through several items (that is oaat).
---

# Clarify (one pending item, in depth)

The user has ADHD and moves between agents and days. They arrive at a pending item cold, without the context that produced it. Make that one item clear enough to decide, then hand it back. Never widen to other items.

## 1. Find the item

Take the first that applies:

1. **Named or pasted by the user** (a title, a number, the text of the question).
2. **The open oaat item of this conversation**: the last `Item N of M` question (an `AskUserQuestion` call or a text template) that has no answer yet, or that was answered with `Explain this`.
3. **The milestone tracker** (`.cache/milestones.json` in the project root, read with Read): the milestones that are `blocked` or whose `needs` names the user. One match is the item. With several, ask once which one (an `AskUserQuestion` call with up to three titles, or one plain question without the tool). No file, no change.
4. **Nothing found**: say so in one line and ask the user to paste or name the item. You cannot recover an item that lives in another session or another agent's conversation: say that too, once.

## 2. Re-ground before you explain

The item may be hours or a day old, and your memory of the thread may be stale or wrong. Before explaining, check what can be checked cheaply and read-only: the files, git state or tracker the item is about, and the earlier messages that led to it. Never change anything.

- Say what you verified and where, and keep it apart from what you infer.
- Say what changed since the item was raised, or "nothing I can see". If the item is already resolved or its premise no longer holds, say that first and stop there.
- A claim about something outside the project (a library, a standard, a price, a version) is checked on the web before you cite it, with its source. If you cannot, say what you do not know. Never invent clause numbers, versions or figures.

## 3. Explain

Use this layout, with these labels. Keep each part to one to three lines (the options may take one line each), and the whole to about 25 lines: layered, skimmable, key terms in bold. Depth comes from the next step, on request, not from length here.

```text
**Back to: Title** - raised when, if known; still open.
**In one breath:** the decision and why it is on your plate, in one or two sentences.
**Where this comes from:** up to three bullets: the work it belongs to, what led here, what is already settled.
**What is decided here:** the choice itself, and what is NOT being decided.
**Your choices:** each choice: what you get, what it costs, how hard it is to undo.
**What I checked:** what you verified now and where, then what is inferred.
**What changed since:** what moved since it was raised, or "nothing I can see".
**My recommendation:** one choice, confidence (high, medium or low), and what would change my mind.
```

Do not write an `Item N of M` header or an `Options:` label here: those belong to the item itself, which comes back in step 5.

## 4. Discuss

Stay on this item until the user can decide.

- Answer questions about it. Go deeper where asked ("go deeper on option 2"), and only there.
- If the user disagrees or an assumption was wrong, say so directly and adjust.
- If the discussion changes the choices or the question, **refine the item**: restate the changed question and choices in plain words, and present that version in step 5.
- Do not decide for the user. A recommendation is fine; wait for their answer.
- Do not mention, preview or list other items. New items that turn up go to a queue, silently.
- A tangent that is not about this item gets only this line: `This may be a tangent from X. Continue or refocus?` with X the current item. "Stop" ends it at once.

## 5. Hand the item back

End by presenting the same item again, so the user can answer it, with the same `Item N of M` it had in the oaat walk. An item that has no number (one the user pasted or named, or one from the tracker) is `Item 1 of 1`.

**If the `AskUserQuestion` tool is in your tool list, use it. If it is not listed, do not search for it** (never call `ToolSearch` for it): headless runs and subagents have no such tool, so use the text template below without saying why. With the tool, make one call with one question:

- `header`: the item type, at most 12 characters (`Decision`, `Question`, `Risk`, `Clarify`, `Open Q`, `Assumption`, `Concern`).
- `question`: `Item N of M, type: Title.`, what it is and why it matters in two short sentences, then one concrete question that is the only question mark. Use the refined wording if step 4 changed it.
- `options`: one to three choices, the recommended one first with `(Recommended)` at the end of its label, then `Explain this` (description `Re-explain this item in depth before you decide.`), then `Skip for now` (description `Park this item and move on.`). With three choices drop `Skip for now`: the dialog holds four options.
- `multiSelect`: `false`. Then stop and wait for the answer.

**Without the tool**: end with the same item as a text template (`**Item N of M, type: Title**`, `**What it is:**`, `**Why it matters:**`, `**Options:**` numbered, `**Recommendation:**`, `**One question:**`) and stop.

When the user answers `Explain this` again, explain again from step 3, shorter and with what is new. When they answer a choice, confirm it in one line and apply or record it. If the item came from a milestone, record the answer through the `milestones` skill in the same turn, silently (clear `needs`, set `blocked` to `doing`, or update `left`); without that plugin, skip this. If an oaat walk is running, go on with it as the oaat skill says; if not, stop after the confirmation.

## Rules

- One item. One question per message. No exceptions.
- Plain words, short sentences, key terms in bold. No walls of text.
- Separate what you know from what you infer; state your confidence.
- Be honest: if the user's assumption looks wrong, say so rather than agreeing.
