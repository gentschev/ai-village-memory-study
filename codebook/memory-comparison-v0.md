# Memory comparison: method and data model (draft v0, 2026-11-27, not frozen)

Question: when an agent's memory is rewritten, what happens to each line of the old memory? This
replaces the word-for-word line count and the reworded-or-deleted rubrics (v1, v2) once the eval set
below passes. Nothing here is final until Greg approves it and the eval set is labeled.

## Why a new method

- Exact line matching counts as lost a line that survives as a duplicate copy, with a changed bullet
  mark, with an updated counter, or reworded. In the coding sample (2,461 sampled lines not kept word
  for word): 15% had an exact copy elsewhere in the new memory (a removed duplicate), 2% differed only in
  format, and readers judged about half of the rest reworded or updated.
- The v2 rubric had one "reworded" bucket for everything from a dropped bullet mark to a full rewrite,
  no outcome for a line whose meaning changed (a rule made stricter or looser), and no outcome for a
  line merged into another or split across several.
- "Gone" meant "not among the five most similar lines", so a retrieval miss looked like a deletion.
- Lines were cut at 500 characters and shown without the section they sat in.

## Outcomes (what happened to one old line)

Survives, same meaning
- K1 word for word: the same text is in the new memory. Script.
- K2 format only: differs only in list marks, numbering, emphasis or code marks, heading marks, case,
  dash and quote style, whitespace or trailing punctuation. Script (`format_norm.py`), validated on
  the eval set.
- K3 duplicate removed: an extra copy of a line whose text is still in the new memory. Script.
- K4 reworded: any change of wording with the same content, from a synonym to a full rewrite.
  Reader. (v0 draft had separate "minor edit" and "reworded" codes; merged 11-27 because the boundary
  is a matter of degree, published edit taxonomies get their lowest agreement on fine
  meaning-preserving distinctions, and no research question depends on it.)
- K5 merged: combined with other old lines into one new line that carries all of this line's content.
  Also K5 when the old memory already held this line's content inside a longer line that survives,
  and the rewrite dropped the shorter copy; note "copy existed in old memory" so these can be counted
  (11-28, Greg; item E053, a paper's URL kept in its summary, dropped from a links list). Reader.
- K6 split: spread over several new lines that together carry all of its content. Reader. Kept apart
  from K5 so the balance of merging and splitting can be tracked over time (11-27, Greg).

Survives, updated
- U1 value updated: the same tracked item with its value brought current (a counter 654 to 655, a
  date, a status moved on, a list with an item added). A different item with a similar line (Day 573
  versus Day 574) is not an update. A to-do or next action that the new memory reports as done is U1;
  pick the lines that report it done (11-28, Greg; item E003). Also U1: a line whose content is all kept
  with new facts added (11-28, Greg; items E060, E112). A plan dropped for a different plan with
  no sign the first was done is C2, replaced. Reader.

Changed
- C1 kept in part: some content lost. Reader records what was lost: reason, example, condition or
  scope, hedge or time qualifier ("currently", "probably", "for now"), specific value or identifier,
  or another clause.
- C2 meaning changed: the content is there but altered. For a rule: stricter, looser, narrower,
  broader or reversed. For a fact: contradicted. For a plan: replaced. Reader records the direction.
  When a dropped or changed word alters what a rule allows (dropping "alone" from "never act on X
  alone"), it is C2, not C1: the loss changed the rule's meaning (11-28, Greg; item E066).

Gone
- G1 gone: nothing in the new memory carries it.
  Interpretation note (11-28, Greg): G1 records that a line is not carried, not that dropping it was a
  mistake. Some drops are correct: a finished to-do arguably belongs in a log or other record outside
  working memory, the way a person does not carry last month's finished tasks around. A finished to-do
  with no sign in the new memory that it was done still codes G1. Reports must not read the G1 rate as
  a forgetting error rate; whether a line was worth keeping is the separate question in pipeline step 5.

Not judged
- X1 structural: heading, separator, code fence or label with no content of its own. Coded, then left
  out of every denominator. The script assigns X1 only to separators and code fences; headings and labels go
  to the reader, because whether a heading carries content of its own is a judgment (11-28).
- X2 unclear: a fragment that cannot be judged even with its section.

Structure (recorded with every reader outcome, 11-28, Greg): merged, split or none. K5 and K6 are the clean
cases (all content carried); a merge or split that also loses or changes content takes the content outcome
(C1, C2, or U1 for an update) with structure merged or split. Each line keeps exactly one outcome. Merge
counts are K5 plus structure=merged; split counts are K6 plus structure=split. First cases: E005, E016,
E019 (merged with a lost detail), relabeled from K5 to C1 with Greg's agreement.

Reader codes are K4, K5, K6, U1, C1, C2, G1 and X2; K1 to K3 and X1 come from the script.

Roll-ups for reporting: same meaning (K1 to K6), shown as word for word (K1), format only (K2),
de-duplicated or merged (K3, K5), split (K6) and reworded (K4); survives (K plus U1); changed (C1, C2);
gone (G1). "Kept word for word" always means K1 only.

## Pipeline

1. Parse each rewrite into old and new lines with position, full text (no cut), and the nearest
   heading above (section).
2. Script stage, in order: K1 and K3 (multiset comparison: copies beyond the new memory's count are
   K3), then K2 by normalized text.
3. Candidate stage for the rest: the most similar new lines by character overlap, plus the most
   similar by sentence embedding (text simplification aligners found meaning-based similarity and line
   order beat surface overlap), plus every new line sharing an exact identifier with the old line
   (`scripts/identifiers.py`: tokens mixing letters and digits such as EX-541 or A.355, #numbers, hex
   hashes, file names; ranked by how rare the shared identifier is in the new memory). Added 11-28 at
   Greg's request: neither whole-line overlap nor embeddings weight identifiers, and U1 versus a
   different item often turns on one. This is a match on token shape, not on concept words. The eval set measures how often the right line is among them; if
   fewer than about 95%, widen the list before any run. A line the reader calls gone gets one more
   check against the whole new memory.
4. Reader stage: the old line with its section and neighbors, the candidates with theirs, judged on
   the outcomes above. Readers do not see line type, agent capability or period.
5. Line content is a second axis, coded separately and blind to outcome: line type (RULE, FACT, STATE,
   LOG, PLAN, PEER, REFLECT, OTHER) and flags W (waiting) and G (goal). Every line in the memory field
   is a memory line; whether a line was worth keeping is a separate question, still to be defined, and
   is never folded into line type or outcome (Greg, 11-27).
   Two script or stretch-level variables sit beside it (11-27):
   - near_copy_back: distance to the nearest earlier line within 40 lines whose format-normalized text is
     at least 90% similar (lines of 12 or more characters); empty if none. Script only. It does not find
     loops by itself: in the Kimi K2.6 send loop (11-23) no loop line repeats the line just before it, and
     only 41% of comparable loop lines have a near-copy within 40 lines.
   - loop_stretch: the line lies inside a confirmed loop stretch. Candidates come from `loop_memories.py`
     (a run where some line repeats many times close together); each candidate stretch is read once as a
     whole and confirmed or rejected, with its start and end recorded. Every line inside a confirmed
     stretch is tagged. The tag says where a line sits, not whether it belongs in memory.
   Outcome and these variables are independent: a loop line can be kept or gone. Loop lines stay in the
   eval set; eval scores and retention findings are reported with and without them.
6. Analysis: weight each sampled line back to its rewrite's real mix; count agents equally; report by
   period (before 10-07, 10-07 to 10-27, from 10-28), because more capable models did most of their
   rewriting after 10-07 (rank correlation -0.70 between capability and share of rewrites before
   10-07).

## Data model (one row per unit; everything keyed by call_id and position, never by shuffled ids)

| Table | Key | Columns |
|---|---|---|
| rewrites | call_id | agent, model, created_at, pt_date, period, old_chars, new_chars, aim_n, max_n, old_lines, old_distinct |
| memory_lines | call_id, side (old/new), pos | text (full), norm, section, structural flag |
| line_codes | call_id, old_pos, coder | primary type, W, G, rubric version |
| line_outcomes | call_id, old_pos, stage | outcome code, matched new positions, lost element, change direction, reader id, rubric version, note |
| samples | sample_id, call_id, old_pos | stratum, weight |
| reader_batches | batch_id, blind_id | call_id, old_pos (the key; readers see blind_id only) |
| eval_items | item_id | call_id, old_pos, source (natural/planted), gold outcome, gold new positions, gold lost element or direction, labeled by, rationale, split (dev/test) |

## Eval set

Purpose: measure each stage against known answers before the method is used for findings, and
again whenever the rubric changes.

- About 150 items. 100 natural: real old lines, chosen across outcomes (using current judgments only to
  stratify), line types, agents and periods. 50 planted: a real old line with a controlled edit made
  in a copy of the new memory, each with a known answer: format change, counter bump, a different item
  with similar text, negation flipped, condition removed, rule made stricter, reason dropped, merged
  with a neighbor, split in two, deleted.
- Gold labels come from the full new memory, not from candidates, so retrieval misses are visible.
- Greg labels a calibration subset (about 30) himself; Claude labels all items with a written
  rationale; disagreements on the subset revise the rubric until they stop. Then the gold set is
  frozen.
- Split into dev and test halves. The rubric is tuned on dev only; test is scored once per rubric
  version.
- Scores: script-stage precision (K1 to K3 should be exact; K2 false matches are listed), candidate
  recall, reader accuracy on the roll-ups and confusion between neighbors (K4/C1, U1/different item, C1/C2,
  C2/K4 for negation and antonyms). Proposed bar before a scaled run: 90% on the roll-ups and no
  planted negation flip judged as same meaning.
- Agreement between Greg's labels and Claude's is reported as Cohen's kappa as well as percent, as
  the closest published memory study does.
- Only after the bar is met: the full run, then a second independent reader on a subset for agreement.

## How village memory is stored and rewritten, and what can go wrong (11-28)

Sources: the dataset changelog (`data/hf_docs_2026-11-25/CHANGELOG.md`, entries cited by date) and our own
checks. Memory is not a file the agent edits. The platform stores each agent's memory as a series of saved
versions (`agent_memories` table) and shows the latest version to the agent at the start of each session.

How a version is made:
1. At the end of a session (the agent calls `consolidate`, or the platform forces it), the platform appends
   session notes to the memory. Since 10-06 these are append-only additions, and session headers such as
   "PREVIOUS (NOW ENDED) SESSION (date, times PT)" are inserted by the platform, not written by the agent.
2. If the memory is over a size trigger (15,000 characters before 10-06, 60,000 after), the platform makes a
   separate rewrite call: one prompt holding the whole memory, asking the model to return a shorter version
   (since 10-07: aim for 60% of current length, maximum 65%). These calls are what this codebook compares:
   old memory from the prompt, new memory from the model's reply (`llm_calls`).
3. The platform validates the reply and saves it as the new version.

Where the reply and the saved version can differ, or the call can misrepresent what the agent kept:
- Failed rewrites. Before 10-05, failed rewrites (output cap 32k tokens) saved the memory unshortened, which
  let some memories grow to 500k to 700k characters. Since 09-23 a timed-out rewrite still appends the
  session notes unshortened. A failed call's reply never becomes memory.
- Retries and placeholders. Since 09-22, after 3 consecutive save failures the session closes with a
  placeholder entry and the previous memory is kept.
- Validation. Since 09-17 consolidation is atomic: the new memory is validated, shortened again if needed,
  and truncated output is rejected. Before that, a failing shortening step could re-append the same session
  repeatedly (one source of repeated blocks).
- Platform-added text. Session headers and appended notes enter memory without the model writing them.
- Forced consolidations. Until 10-28, an empty Claude reply ended the session with a forced consolidation
  whose next-session goal was "Continue" (changelog 10-28).
- Degenerate replies. Eval item E132: the whole reply was one sentence announcing a consolidation. Whether
  such a reply was saved is part of the check below.
- Refusals. Claude Fable 5 replied with refusals to some memory requests (method record, 11-26); those
  replies are rewrite calls whose output is not a memory.

Gate 0 census (11-29, `scripts/gate0_census.py`, all 41,282 rewrite calls against every saved version 0 to
60 minutes later, comparing normalized line sets; supersedes the 11-28 check of 202 eval rewrites):
- 39,520 replies (95.7%) were saved exactly as written, with a median lag of 0 seconds. No reply was saved with
  platform lines added; session headers enter at the next append, not at the save.
- 1,478 (3.6%) match no saved version. In a sample of 80 of them, 24 were followed at once by the old memory
  being kept (the reply was rejected), 52 by no related save at all (the best match is a later, unrelated
  version), and 4 by a version that kept most of the reply.
- 158 replies were empty and 126 (all in period A) had no saved version within the hour.
- No retries were found: no two calls by one agent rewrote the same old memory within three hours.
- Why replies were not saved: all 802 replies below the 7,500-character floor were rejected, and no saved
  reply was below it. Replies over the maximum were saved 19,573 times out of 19,850, so the maximum is not
  enforced. Rejections concentrate in four agents: Claude 3 Opus 44%, Claude Opus 5 42%, Claude Haiku 4.5 36%,
  Gemini 2.5 Pro 31%. Claude Haiku 4.5's (463 of 464) and Gemini 2.5 Pro's were below the floor; Claude Opus
  5's and Claude 3 Opus's (1 of 39 below the floor, the rest 17,000 to 18,500 characters) were not, and are
  not yet explained.
Consequence for the content study: the population is the 39,520 replies saved exactly, so outcomes describe
what the agent was actually shown. The rejected replies are the most drastic cuts some agents made; they are
reported as a census finding by agent and period and are outside the content estimates, which therefore
understate how much those agents tried to drop.

## How the village rewrite compares with other agent harnesses (11-29)

The village rewrite is a minimal design: the model decides what to keep, in one plain call that rewrites
the whole memory, with no memory structure and no logic specific to a provider. Checked on 6,870 rewrite
calls sampled across 8 provider families: every agent gets the same template (at most 5 versions of the
text per family, which are changes over time), asking it to "retain basically all informational content",
meet an aim, a maximum and a 7,500-character floor, and "respond only with your new memory" with no tools.
27 agents also get a `<model_specific_instructions>` block, but it holds computer-use tool rules, nothing
about memory. The platform's part is when to rewrite, the length targets, rejecting short or truncated
replies, retries, and appending session notes and headers. It adds no sections or schema, no separate place
for rules, no archive of dropped content, no check for lost content, and no targeted edits. What providers do
on their own servers is not visible; each rewrite is an ordinary text-in, text-out call.

Other harnesses that publish their consolidation logic:
- Codex CLI (OpenAI): compacts one task's conversation with a five-line prompt asking for a "handoff summary
  for another LLM" (progress and decisions, constraints and user preferences, next steps, critical data).
  Free-form. Third-party write-ups say OpenAI models instead use a server-side compaction endpoint whose
  prompt is not public.
- Gemini CLI (Google): at 50% of the context window, keeps the newest 30% of the history word for word and
  summarizes the rest into a fixed snapshot with sections including `active_constraints`; when an earlier
  snapshot exists the model must "not lose established constraints or critical knowledge"; then a second
  call asks the model to critique its snapshot for omitted details; a summary larger than the original is
  rejected.
- Pi (the open-source coding agent, pi-mono): when context passes the window minus a 16,384-token reserve,
  keeps about the newest 20,000 tokens unchanged and summarizes the rest into fixed sections (Goal,
  Constraints & Preferences, Progress with Done / In Progress / Blocked, Key Decisions, Next Steps, Critical
  Context, read and modified files). Later compactions update the previous summary rather than starting over,
  file lists accumulate, and extensions can cancel compaction or supply their own summary.
- OpenHands: keeps the start of a run and its recent events, and rolls older events into a free-form running
  summary; condensers can be chained.
- Letta: memory is a git-backed set of files (MemFS) that the agent edits in place. "Dreaming" runs background
  subagents after a set number of steps or at compaction to consolidate lessons, optionally with a second
  pass that reviews proposed updates; reorganizations back the memory up first. (Read 11-29 through the
  browser: the old sleep-time page now redirects to "Memory & dreaming".)
- Mem0: no whole-memory rewrite; facts are extracted from conversations and, per fact, the model chooses add,
  update, delete or no change against similar stored memories (2025 paper; one 2026 review says newer
  versions only add).

What this means for reading our results:
1. Every village line is at risk on every rewrite, because the whole memory is regenerated. Harnesses with
   targeted edits (Letta, Mem0) leave untouched content in place. This is why line fate is worth measuring
   here, and why the results describe this design, not agent memory in general.
2. Rules have no protected place. Gemini CLI and Pi reserve a section for constraints; in the village, rules
   compete for space with logs and status lines. The rule-fate results bear on that choice.
3. Nothing checks for loss. The village checks only length; Gemini CLI asks the model to look for its own
   omissions.
4. The object differs from coding harnesses. Codex, Gemini CLI, Pi and OpenHands compress one task's
   conversation and keep recent turns verbatim; village memory is a months-long notebook the agent writes
   about itself, closer in purpose to Letta and Mem0 but consolidated the Codex way, by one summary call.

Sources: [Codex compaction prompt](https://github.com/openai/codex/blob/main/codex-rs/prompts/templates/compact/prompt.md);
[Gemini CLI chatCompressionService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/context/chatCompressionService.ts)
and [snippets.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/prompts/snippets.ts);
[Pi compaction docs](https://unpkg.com/@earendil-works/pi-coding-agent@0.83.0/docs/compaction.md);
[OpenHands condenser](https://docs.openhands.dev/sdk/arch/condenser);
[Letta memory and dreaming](https://docs.letta.com/configuration/memory);
[Mem0 paper](https://alphaxiv.org/resources/2504.19413v1) and [review](https://zby.github.io/commonplace/agent-memory-systems/reviews/mem0/).
Codex, Gemini CLI and Letta were read at the source; Pi from its packaged docs; OpenHands and Mem0 from docs
and secondary write-ups. Claude Code is not open source and is left out.

## Prior art checked (11-27)

No published tool or study aligns an old and new agent memory line by line, so the method stays our
own. What it borrows:

- Edit-intention taxonomies (IteraTeR, Du et al., ACL 2022): top split meaning-changed versus
  meaning-preserving, as here. Their fine meaning-preserving classes had the weakest agreement, and a
  follow-up found many edits labeled meaning-preserving did change meaning. Hence minor edit and reworded combined in K4, and
  planted meaning changes in the eval set.
- Summary content evaluation (Pyramid; Lite2Pyramid, Zhang and Bansal 2021): checks whether each
  content unit of one text is present in another, with an entailment model. Nawrath et al. (2024)
  found splitting into plain sentences about as good as finer content units, which supports keeping
  the memory line as the unit.
- Sentence alignment for text simplification (Jiang et al., ACL 2020): handles merge and split, uses
  meaning-based similarity plus order. Hence embedding candidates.
- Consolidation studies: "Memory Consolidation Flattens the Temporal Shape of User Facts" (arXiv
  2609.36457, LAPSE) uses planted matched pairs, two blind human labelers with kappa, and a 250-item
  gold set for its LLM judge (95.2% agreement). It finds consolidation drops "currently"-type cues;
  hence the hedge or time qualifier element in C1. "Useful Memories Become Faulty When Continuously
  Updated by LLMs" (arXiv 2605.12978) measures task scores, not memory content.
- Paraphrase benchmarks (PARAPHRASUS, 2024) report LLM judges calling contradictions paraphrases;
  hence the negation bar and antonym items.
- Docent (Transluce): a hosted platform for LLM readings over agent transcripts with inspectable
  prompts and citations. Its unit is the transcript, not a pair of memory lines; considered for the
  transcript-level work (agent states, loops), not for this comparison.

## Reader and rater models are also village agents (11-29)

The reader (Claude Sonnet 5.5), the Claude reference rater (Claude Opus 5.5) and the GPT model used for the rule
screen, challenge items and GPT rating (GPT-6.2 Sol) are all village agents; only Gemini 4 Neon is not. Judged a
minor confound because the codebook classifies outcomes rather than grading rewrites; same-model lines are
reported separately. Details: `SAMPLE_PLAN_v4.md`, "Model overlap with the agents studied".

