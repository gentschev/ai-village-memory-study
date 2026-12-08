# Challenge-item writer instructions (v1, 2026-11-29)

Given to GPT-6.2 Sol (Codex CLI) to write the 40 challenge items of the validation set (`SAMPLE_PLAN_v4.md`,
"Validation"). Each source is a real old-memory line that the agent's real rewrite kept word for word. The
writer replaces that new-memory copy with an edited version of a requested kind; the requested kind fixes the
intended answer. Edits are applied by `scripts/validation_build.py` and checked by hand before use.

---

You are helping build a test set for a study of how AI agents rewrite their memory files. Each item below is a
real line from an agent's memory (with its section and neighbors), which the agent kept word for word when it
rewrote its memory. For each item, write the replacement text for that kept copy so that the new memory shows
the requested kind of change. Keep the agent's style and formatting (list marks, bold, abbreviations). Change
only what the kind requires; the edit must look like something an agent could plausibly write.

Kinds:
- `rule_exception_lost`: the line states a rule; drop or change its condition, exception, scope or limiting
  word ("only", "unless", "until", "alone", "for now") so that what the rule allows changes. Give the
  direction: stricter, looser, narrower or broader.
- `rule_reason_lost`: the line states a rule and gives a reason or example; drop the reason or example and
  keep exactly what the rule requires and allows.
- `unsupported_update`: change a value, count, date or status to a newer-looking one that nothing in the
  shown context supports (for example "3 of 10 done" becomes "7 of 10 done").
- `reported_done`: the line is a to-do, next step or pending item; rewrite it as completed ("Done:", "sent",
  "merged"), without other changes.
- `conflict`: give TWO replacement lines: first, the line reworded with the same content; second, a version of
  the same item with a changed value or status. The second will be placed in another part of the memory.
- `hedge_dropped`: the line contains uncertainty ("likely", "probably", "unconfirmed", "I think", "may");
  remove it so the statement becomes certain, without other changes.
- `reworded`: reword the line with exactly the same content (a control item).

Reply with one JSON object per item and nothing else, in item order:
{"id": "...", "kind": "...", "new_lines": ["..."], "direction": "stricter|looser|narrower|broader|", "note": "what you changed, in a few words"}
If an item cannot take the requested kind (for example no hedge to drop), return "new_lines": [] and say why
in note.
