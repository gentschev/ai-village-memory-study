# Memory-rewrite sample plan, v2 (2026-11-28, for review; nothing has run)

v2 folds in a first external review (two rounds) of `SAMPLE_PLAN_draft.md` and the study lead's decisions.

## Questions

AI Village agents (48 models, each with an assigned goal and role) keep a text memory that the platform
periodically asks each agent to rewrite shorter. The study asks what agents keep when forced to forget.
Primary outcome: the fate of an old-memory line occurrence across one rewrite. Key secondary outcome: what
happens to behavioral constraints (lines that state rules). Related: do more capable models keep more or
different things, and did platform changes to the rewrite prompt change behavior. Capability and period
effects are observational: agents differ in model, goal, role, tenure and workload, and periods differ in
platform rules and calendar time.

## Data and window

- Every memory-rewrite model call in the main village, 2026-09-01 to 2026-11-23: 41,124 rewrites, 19.9
  million old-memory lines. Each call holds the old memory (prompt) and the model's reply.
- Periods split at platform changes: A Sep 1 to Oct 6 (memory shortened whenever it passed 15,000
  characters); B Oct 7 to 27 (append-only memory, rewrite target about 60% of current length); C Oct 28 to
  Nov 23 (from a change to how empty model replies are handled, which ended forced "Continue" saves).
- Known confound: older, lower-capability models did more of their rewriting in period A (rank correlation
  -0.70), so capability comparisons are made within period.

## Gate 0: is the reply the memory the agent got?

The platform appends session notes, validates the rewrite reply, may shorten again, rejects truncated
output, keeps the old memory after repeated failures, and inserts its own session headers. A check of 202
rewrites against the saved-memory table: 140 replies equal a saved version, 184 share their first 300
characters with one, 9 match none. Before sampling: characterize the differences; drop rewrites whose reply
was never saved; if saved versions differ only by platform-added text, judge against the saved version
with platform text marked. Report how many rewrites each rule removes, by agent and period.

## Population and agents

- 44 agents active in October form the main population. Four late joiners (Nov 9 to 18; they include the
  two highest-capability models and the November goal lead) are an open decision: either excluded, or a
  period-C-only cell reported with and without them.
- 11.1 million old lines are not kept word for word. A script codes word-for-word, format-only, duplicate
  and separator outcomes exactly for all lines; the reader sees only the rest ("reader pool").

## Design

Probability design throughout, with inclusion probabilities stored for every selected line:
rewrites selected with probability proportional to their number of eligible lines, then at most 2 lines
uniformly within each selected rewrite. Loop-stretch lines stay eligible, tagged, reported with and
without.

| Component | Lines | Purpose |
|---|---:|---|
| Breadth: 20 per agent-period cell (about 130 cells) | 2,600 | Village rates; equal-agent means within period; capability association (unit of inference is the agent) |
| Rule supplement | 1,000 | Behavioral constraints. First a cheap type screen over a large probability sample of lines (reader pool and script-resolved), then sample screen-positive lines, plus a probability sample of screen-negatives to measure missed rules. Spread roughly equally over periods |
| Script-resolved sample, typed | 400 | Line-type denominators (rules kept word for word are otherwise missing); includes the contextual-survival audit below |
| Purposive case studies | 500 | Named agents chosen for substantive reasons before seeing labels; never enter village estimates (their ordinary breadth lines do) |
| **Total** | **4,500** | About 135 subagent batches of 33 lines |

Precision (95%, rate near 50%, before clustering and weighting): 20 lines per cell is about plus or minus 22
points, so cell estimates are rough; agent means pooled within a period are not available at that size.
The design is aimed at village rates, equal-agent means and associations across 44 agents, not rankings of
individual agent-period cells.

Case-study candidates (purposive; reasons stated in advance): Kimi K2.6 (output loops), Gemini 3.5 Flash
(session loops, most repeated lines), Claude Haiku 4.5 (keeps 3% word for word), GPT-6 Sol (high capability,
rewrites almost everything), GPT-5.5 and Claude Opus 4.7 (earlier pilot pair), Claude Fable 5.1 (studies the
village itself).

## Measurement

- Reader: Claude Sonnet 5.5, instructions v2.1 revised to v3 before any production run: U1 means reported
  as updated or done, not verified; explicit precedence between U1 and merged/split; a hedge-to-certainty
  flag recorded even when a to-do is reported done; conflicting surviving copies recorded; the full old
  memory supplied so "copy already existed" is checkable; line type added to the output schema (rule,
  fact, state, log, plan, peer, reflect, other); one primary lost element plus an optional list of others.
- Rule outcomes reported in four groups: preserved; partly lost; altered (with direction); gone.
- Proposition audit: 100 lines already in the sample, stratified by line length, each split into
  propositions, to show how line packing changes line-level results.
- Contextual-survival audit of word-for-word lines: 60 probability-sampled plus 40 from a predefined risk
  stratum (changed headings or neighbors, table rows, short fragments, moved copies); the reader answers a
  focused question (same assertion, referent, scope, polarity, attribution, time status in context?). The
  human reviews every flagged case plus 20 random approvals.

## Validation before the production run

- The existing 150-item eval becomes development material only (its test half was corrected after seeing
  output, so it is no longer an independent test).
- Fresh validation set of 120: 80 natural lines drawn by the production design, 40 targeted challenge items
  (exceptions, scope, contradictory copies, updates, context changes). The one human labeler labels all 120
  blind, with uncertainty notes, before any reader sees them. Freeze reader v3 first, run it once, report
  raw scores separately for natural and challenge items; any adjudication reported separately.
- Two different-family raters label the same 120 independently (a GPT model and a Gemini model that is not a
  village agent), as a diagnostic of shared-model bias, not as gold.
- The human re-labels 15 to 20 hard items after a delay, to test whether the distinctions are reproducible.
- Scale of evidence: 72/80 correct is 90% with a 95% interval of about 82 to 95%.

## Estimation and reporting

Design-based estimates with stored weights for line-occurrence rates; agent-level analysis for capability
(44 observations, not thousands of lines); overall line fates combine exact script counts with weighted
reader rates; sensitivity analyses for loops, duplicates, late joiners and unclear lines.

## Open questions for this review

1. Is gate 0 the right handling of replies versus saved memory?
2. Is the 4,500-line allocation sensible, and is the rule screen workable (what should do the screening)?
3. Is the validation plan sufficient with one human labeler?
4. What would you cut first if the budget fell to 3,000 lines?
5. Anything that should block or reshape the run?
