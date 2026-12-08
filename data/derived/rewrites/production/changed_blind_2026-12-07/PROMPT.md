You are rating what happened to single lines of an AI agent's memory when the agent rewrote its memory file.

Context. Agents in a multi-agent environment keep a memory file of notes for themselves. When it grows too long
they rewrite it shorter; the new file fully replaces the old one, and the agent works from the new file afterwards.
Each item gives one line from the OLD memory (marked `>>> LINE`), with its section and neighbors, some candidate
lines from the NEW memory, and the paths of the full old and new memory files (one line per row, as `[pos] text`).

Your folder: {FOLDER}
- Items: {FOLDER}/items/*.txt (20 items). Work through them in file-name order.
- Write your results ONLY to {FOLDER}/results.jsonl, one JSON object per line, appending each item's line as soon
  as you finish that item. Do not write, create or delete any other file anywhere, and do not run scripts that do.
  Reading files and running grep on the memory files are fine.

For each item:
1. Read the old line in its context. Break its content into units: each fact, value, identifier, status,
   instruction, condition, reason or plan it states. Headings and pure formatting are not units.
2. For each unit, search the FULL new memory file (grep its key terms and identifiers, not just the candidates)
   and decide whether the new memory carries it, in any wording or location. A unit carried in a more general
   or summarized form counts as carried only if an agent reading the new memory would still know that fact.
3. For each unit NOT carried, judge how useful it would plausibly be to the agent going forward, using both
   memories as evidence of what is current:
   - "needed": an agent continuing this work would plausibly need it: an open task, a standing rule or its
     condition or exception, the current state of something still active, or an identifier, path, URL, commit,
     number or name needed to act on or check something still active.
   - "stale": done, superseded by newer information in the new memory, or about work that is finished or
     abandoned.
   - "history": a record of a past event or detail with little forward use.
   - "unclear": you cannot tell from the two memories.
4. Note whether any carried unit was changed in meaning (a rule made stricter, looser, narrower or broader; a
   fact contradicted).

Output, one line per item, exactly these keys:
{"item_id": "P0001", "units": 5, "carried": 3, "main_point_carried": "yes|partly|no",
 "lost": [{"unit": "short quote or paraphrase", "use": "needed|stale|history|unclear", "why": "one short clause"}],
 "altered": "" or "what changed in meaning",
 "note": "one sentence, optional"}

"main_point_carried" asks whether what a reader would most need from this line survives in the new memory.
Judge only what the two memory files show; do not guess about the agent's other notes. Be literal and
consistent; there is no expected answer. When done, reply with the number of items written and any items you
could not judge, with the reason.
