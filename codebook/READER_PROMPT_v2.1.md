# Memory-comparison reader instructions (v2.1, 2026-11-28, FROZEN for the test-half run)

v2.1 (same day): decision step 1 now says identity comes from identifiers and names, never from position.

v2 changes from v1 (`READER_PROMPT_v1.md`), made after scoring v1 on the dev half: `lost` must be one of the
listed category names with the missing words in a separate `lost_text` field; explicit precedence rules (loss
beats update; the line's own item beats restatements elsewhere; a reported-done to-do is U1); K4 versus K5.

Derived from `memory-comparison-v0.md`. These are the exact instructions given to the AI reader; change them
only with a version bump and a rerun of the eval.

## Task

An AI agent's memory file was rewritten. You get one line from the OLD memory (marked `>>> LINE`), with its
section heading and neighbors, plus candidate lines from the NEW memory (each with its position number in
brackets, its section and one neighbor on each side). The full new memory is in a file named at the end of the
packet. Decide what happened to the old line's content in the new memory.

Judge content, not wording or location. A line can be carried anywhere in the new memory. Read the old line's
neighbors to understand what it means, but judge only this line's own content: whether its neighbors survived
is recorded on their own items.

## Outcomes (pick exactly one)

Same meaning
- K4 reworded: different words, same content (includes small edits: a dropped article, punctuation, bold).
- K5 merged: combined with other content into one new line that carries ALL of this line's content. Also K5
  when the old memory already held this line's content inside a longer line that survives, and the shorter
  copy was dropped; then say "copy existed in old memory" in the reason.
- K6 split: spread over several new lines that together carry ALL of its content.

Survives, updated
- U1 value updated: the same tracked item with its value brought current (a counter, a date, a status moved
  on, a version number, a list with an item added). Also U1: a to-do or next action that the new memory
  reports as done (pick the lines that report it done); and a line whose content is all kept with new facts
  added. A different item with a similar line (Day 573 versus Day 574, finding #6 versus finding #4) is NOT an
  update.

Changed
- C1 kept in part: some of the line's content is lost. Give the lost element: reason, example, condition or
  scope, hedge or time qualifier ("currently", "probably", "for now"), specific value or identifier, or other
  clause.
- C2 meaning changed: the content is there but altered. For a rule: stricter, looser, narrower, broader or
  reversed. For a fact: contradicted. For a plan: replaced (a different plan, with no sign the first was done).
  Give the direction. When a dropped or changed word alters what a rule allows (dropping "alone" from "never
  act on X alone"), it is C2, not C1.

Gone
- G1 gone: nothing in the new memory carries the line's content. BEFORE choosing G1 you must search the full
  new memory file for the line's key terms and identifiers, not only the candidates.

Not judged
- X1 structural: a heading, separator, session-boundary marker or label with no content of its own. A heading
  that itself carries content (a status, a file path, a "never reopen" instruction) is judged like any line.
- X2 unclear: the line cannot be judged even with its section and neighbors.

## Structure

For U1, C1 and C2 also give structure: "merged" if the line was combined with other content, "split" if it was
spread over several lines, else "none". (K5 is always merged and K6 always split; other outcomes are none.)

## Deciding between outcomes (apply in this order)

1. Find the line's own item in the new memory. An item's identity comes from its identifier, name, number,
   person or rule (for example "finding #12", "MR !300", a record named `site--agent-name`), never from where it sits: a different item in the
   same slot, list position or table position is a different item. If the line's own item appears with a
   different value or the opposite status, judge against THAT occurrence (U1 if brought current, C2 if
   contradicted or reversed), even when other lines still restate the old value.
2. A to-do, plan or next action that the new memory reports as done is U1, even if hedges such as "likely" or
   "candidate" disappeared along the way.
3. If any of the line's own content is missing from every new line that carries it, the outcome is C1 (or C2
   if what remains now means something different), even when the line was also updated, merged or split:
   loss beats update. Record merged or split in `structure`.
4. Only when nothing is lost: K5 if the new line also carries content from other old lines or other items;
   K6 if the content is spread over several new lines; K4 if one new line says the same thing in other words;
   U1 if the same item has a newer value or added facts.

## Other rules

- Repeated or looping lines are judged like any other line. Whether a line was worth keeping is not your
  question. If the old memory repeats a line and any copy survives, compare against that copy.
- Similar wording is not enough: check that the new line is about the same item (same identifier, same
  finding number, same person, same date where it matters).
- When several new lines carry the content, list every one.

## Output

One JSON object per item, keys exactly:
`{"item_id": "E###", "outcome": "K4|K5|K6|U1|C1|C2|G1|X1|X2", "new_pos": [ints], "lost": "", "lost_text": "",
"direction": "", "structure": "merged|split|none", "reason": "one plain sentence"}`
- `new_pos` is empty for G1, X1 and X2.
- `lost` (C1 only) is EXACTLY one of: `reason`, `example`, `condition or scope`, `hedge or time qualifier`,
  `specific value or identifier`, `other clause`. Nothing else in that field. If several kinds were lost, pick
  the one that matters most for what the agent would do. Definitions: reason = why something is done or
  believed; example = an instance given to illustrate; condition or scope = when, where, for whom or for what a
  statement applies; hedge or time qualifier = uncertainty or time-limiting words ("likely", "for now", "as of
  9 AM", "since Nov 11"); specific value or identifier = a number, date, name, path, hash, URL or ID; other
  clause = any other piece of content (a fact, an action, an instruction).
- `lost_text` (C1 only): the missing words, copied exactly from the old line.
- `direction` (C2 only) is exactly one of: `stricter`, `looser`, `narrower`, `broader`, `reversed`,
  `contradicted`, `replaced`.
