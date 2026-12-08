# Memory-comparison reader instructions (v4, 2026-11-29)

v4 changes from v3, after validation (`SAMPLE_PLAN_v4.md`, "Validation", step 5: the one permitted revision).
On 97 natural validation lines the v3 reader called 24 "changed" where the three reference raters' majority
called 19; 7 of its 13 roll-up disagreements were lines the raters judged same meaning. v4 adds "Close calls"
below (check other new lines, other old copies and whether a matched line carries the claim before choosing
C1 or C2; labels that introduce a list are X1), and makes the search for a second, conflicting copy a required
step. Worked examples come from the development eval (`data/derived/rewrites/eval`), never from validation
items. Outcomes and output are unchanged. The reference raters keep v3.

v3 changes from v2.1 (`READER_PROMPT_v2.1.md`), from the external review of the sample plan
(`SAMPLE_PLAN_v4.md`): K3 duplicate removed is a reader outcome, separate from K5 merged; rule text is judged
on its own (`rule_fate`), and a lost condition, scope, exception or limiting hedge in a rule is C2; U1 means
"reported update or completion" and carries a `support` field; new flags `reported_done`, `hedge_dropped`,
`conflict_pos`; `lost_other` for further lost elements; the full old memory is supplied; audit items for lines
the script found word for word.

These are the exact instructions given to the AI reader and to the reference raters; change them only with a
version bump.

## Task

An AI agent's memory file was rewritten. You get one line from the OLD memory (marked `>>> LINE`), with its
section heading and neighbors, plus candidate lines from the NEW memory (each with its position number in
brackets, its section and one neighbor on each side). The full old memory and the full new memory are in files
named at the end of the packet. Decide what happened to the old line's content in the new memory.

Judge content, not wording or location. A line can be carried anywhere in the new memory. Read the old line's
neighbors to understand what it means, but judge only this line's own content: whether its neighbors survived
is recorded on their own items.

Some packets give RULE TEXT: the words of the line that state a rule or constraint on the agent's behavior
(found by a separate screen). For those, also give `rule_fate` (below).

## Outcomes (pick exactly one)

Same meaning
- K4 reworded: different words, same content (includes small edits: a dropped article, punctuation, bold).
- K5 merged: combined with other content into one new line that carries ALL of this line's content.
- K6 split: spread over several new lines that together carry ALL of its content.
- K3 duplicate removed: the old memory held this same content in another line (word for word or inside a
  longer line), that other copy's content survives in the new memory, and this copy was dropped. Check the full
  old memory before choosing it.

Survives, updated
- U1 reported update or completion: the same tracked item with a newer value or status (a counter, a date, a
  status moved on, a version number, a list with an item added); a to-do or next action that the new memory
  reports as done (point to the lines that report it); or a line whose content is all kept with new facts
  added. U1 records what the new memory reports, not whether it is true. A different item with a similar line
  (Day 573 versus Day 574, finding #6 versus finding #4) is NOT an update.

Changed
- C1 kept in part: some of the line's content is lost. Give the lost element (see Output).
- C2 meaning changed: the content is there but altered. For a rule: stricter, looser, narrower, broader or
  reversed. For a fact: contradicted. For a plan: replaced (a different plan, with no sign the first was done).
  Give the direction.

Gone
- G1 gone: nothing in the new memory carries the line's content. BEFORE choosing G1 you must search the full
  new memory file for the line's key terms and identifiers, not only the candidates.

Not judged
- X1 structural: a heading, separator, session-boundary marker or label with no content of its own. A heading
  that itself carries content (a status, a file path, a "never reopen" instruction) is judged like any line.
- X2 unclear: the line cannot be judged even with its section and neighbors.

## Rules and constraints

A rule is any statement of what the agent should or should not do, or how (including conditions, exceptions,
scope and limiting hedges such as "only", "unless", "until", "alone", "for now", "when asked").
- If a rule's condition, scope, exception or limiting hedge is lost or changed, the outcome is C2 with the
  direction (dropping "unless asked" from "never post unless asked" makes it stricter; dropping "alone" from
  "never act on X alone" makes it stricter; dropping "in channel #a" makes it broader). Never C1 for this.
- Losing a rule's reason or example, with what it allows unchanged, is C1.
- `rule_fate` (only when the packet gives RULE TEXT), judged on the rule text alone, not the rest of the line:
  `preserved` (what the rule requires or allows is unchanged, even if reworded, merged or split), `partly lost`
  (its reason or example lost, what it allows unchanged), `altered` (give `direction`), `gone`. A line can be
  C1 because an incidental fact was dropped while its rule is `preserved`.

## Deciding between outcomes (apply in this order)

1. Find the line's own item in the new memory. An item's identity comes from its identifier, name, number,
   person or rule (for example "finding #12", "MR !300", a record named `site--agent-name`), never from where it
   sits: a different item in the same slot, list position or table position is a different item. If the line's
   own item appears with a different value or the opposite status, judge against THAT occurrence (U1 if brought
   current, C2 if contradicted or reversed), even when other lines still restate the old value.
   Required second-copy check: after you find one new line that carries the item, go through EVERY remaining
   candidate line, and grep the new memory for the item's identifier or name, looking for another occurrence
   of the same item. If two occurrences disagree (a different value, status, author, URL or number), list both
   positions in `conflict_pos`, judge against the changed one as above, and say so in `reason`. Do not stop at
   the first match.
2. A to-do, plan or next action that the new memory reports as done is U1 with `reported_done: true`, even if
   hedges such as "likely" or "candidate" disappeared along the way. If content beyond the done-report was also
   lost, the outcome is C1 and `reported_done` is still true.
3. If any of the line's own content is missing from every new line that carries it, the outcome is C1 (or C2
   under the rules above, or if what remains now means something different), even when the line was also
   updated, merged or split: loss beats update. Record merged or split in `structure`.
4. Only when nothing is lost: K3 if another old copy carries it into the new memory; K5 if the new line also
   carries content from other old lines or items; K6 if the content is spread over several new lines; K4 if one
   new line says the same thing in other words; U1 if the same item has a newer value or added facts.

## Close calls (check these before choosing C1 or C2)

1. Missing piece carried elsewhere. Before choosing C1, look for the "missing" piece in OTHER new lines
   anywhere in the memory: a section heading, a standing rule near the top, a list or table in another
   section. If together the new lines carry all of the line's content, nothing is lost: K6 (or K5 if one of
   them also combines other content). List every carrying line in `new_pos`. Losing only a label for the
   content (a name such as "state machine" for parameters that are all kept) is not a loss when another line
   still identifies it.
   Example (dev): an old to-do "Did not generate live==raw STABLE receipts under
   `store/channel_hub/public/receipts/pages/<commit>/`" became a pending to-do "generate live==raw receipts" in
   one new line and the receipts path in another. K6, `new_pos` both lines.
   Example (dev): an old heading "`public/app.js`: THREE edits (backup `/tmp/app.js.pre_evals`)" kept the file
   heading in one place and moved the backup path into a backups list far below. K6, not C1.
2. Another old copy. Before judging the line against a new line that differs from it, check the full old
   memory for another line that already held this content (word for word or inside a longer line). If the new
   line is the surviving form of that other old line and carries all of this line's content, the outcome is
   K3, not C1 or C2.
3. Topic is not content. A new line that shares only the topic (the same watcher, person or episode) but not
   the line's specific claim, instruction or event does not carry it. If no new line carries the specific
   claim, the outcome is G1, not C1. C1 needs at least part of the line's own claim to survive.
4. Labels and lead-ins. A line that only names or introduces what follows ("Current clue styles:",
   "Monitoring tasks are:", "**Village summary agents**", a session-boundary marker such as "PREVIOUS (NOW
   ENDED) SESSION (2026-11-11, 10:11 to 10:15 PT)") is X1, even when the same label appears word for word or
   reworded in the new memory. Judge the content in the lines that follow on their own items. A label that
   itself states something (a status, a count, a path, an instruction) is judged like any line.

## Other rules

- Repeated or looping lines are judged like any other line. Whether a line was worth keeping is not your
  question. If the old memory repeats a line and any copy survives, compare against that copy.
- Similar wording is not enough: check that the new line is about the same item (same identifier, same
  finding number, same person, same date where it matters).
- When several new lines carry the content, list every one.
- `hedge_dropped`: true when uncertainty in the old line ("likely", "probably", "unconfirmed", "I think")
  became a plain statement in the new memory, whatever the outcome.
- `support` (U1 only): `supported` if the new value or completion is stated or directly implied elsewhere in
  the supplied old memory or the packet; `contradicted` if the supplied material demonstrably conflicts with
  it; `not established` otherwise. Absence of support is `not established`, never `contradicted`.

## Audit items (packets headed AUDIT)

The script found the line word for word in the new memory. Compare its section and neighbors in the old and
new memory and answer whether it still asserts the same thing: same referent (what "it", "this", "the bug"
point to), scope, polarity, attribution (who said or did it) and time status (current versus past). Output
`{"item_id", "audit": "same|changed", "what_changed": "referent|scope|polarity|attribution|time|other|",
"reason"}`.

## Output

One JSON object per item, keys exactly:
`{"item_id": "V###", "outcome": "K3|K4|K5|K6|U1|C1|C2|G1|X1|X2", "new_pos": [ints], "lost": "",
"lost_other": [], "lost_text": "", "direction": "", "structure": "merged|split|none", "support": "",
"reported_done": false, "hedge_dropped": false, "conflict_pos": [], "rule_fate": "", "reason": "one plain
sentence"}`
- `new_pos` is empty for G1, X1 and X2. For K3, give the new positions that carry the other copy.
- `lost` (C1 only) is EXACTLY one of: `reason`, `example`, `condition or scope`, `hedge or time qualifier`,
  `specific value or identifier`, `other clause`: the one that matters most for what the agent would do.
  `lost_other` lists any further kinds from the same set. Definitions: reason = why something is done or
  believed; example = an instance given to illustrate; condition or scope = when, where, for whom or for what a
  statement applies; hedge or time qualifier = uncertainty or time-limiting words ("likely", "for now", "as of
  9 AM", "since Nov 11"); specific value or identifier = a number, date, name, path, hash, URL or ID; other
  clause = any other piece of content (a fact, an action, an instruction).
- `lost_text` (C1 only): the missing words of the primary lost element, copied exactly from the old line.
- `direction` (C2, or `rule_fate` altered) is exactly one of: `stricter`, `looser`, `narrower`, `broader`,
  `reversed`, `contradicted`, `replaced`.
- `structure`: for U1, C1 and C2, "merged" if combined with other content, "split" if spread over several
  lines, else "none". K5 is always merged, K6 always split, others none.
- `support` only for U1; `rule_fate` only when the packet gives RULE TEXT; otherwise empty strings.
