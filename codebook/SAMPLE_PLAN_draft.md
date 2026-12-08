# Memory-rewrite sample plan (draft 2026-11-28, for review; nothing has run)

## What the study asks

AI Village agents (48 models, each with an assigned goal and role) keep a text memory file that the platform
periodically asks each agent to rewrite. The study asks what agents keep when forced to forget: for each line
of the memory before a rewrite, what happened to it in the version after. Related questions: do more capable
models keep more, or keep different kinds of lines (rules versus facts versus plans), and did platform
changes to the rewrite prompt change behavior.

## Data

- Every memory-rewrite model call in the main village, 2026-09-01 to 2026-11-23: 41,124 rewrites, 19.9
  million old-memory lines. Each call holds the full old memory and the full new memory.
- Three periods split at platform changes: A Sep 1 to Oct 6 (memory shortened whenever it passed 15,000
  characters, so nearly every save was a cut); B Oct 7 to 27 (append-only memory, rewrite target about 60%
  of current length); C Oct 28 to Nov 23 (from a platform change to how empty model replies are handled).
- Known confound: older, lower-capability models did a larger share of their rewriting in period A
  (capability versus share of an agent's rewrites before Oct 7: rank correlation -0.70), so comparisons by
  capability must be made within period.

## Method already built and evaluated

Codebook: one outcome per old line. K1 word for word, K2 format only, K3 duplicate removed (script); K4
reworded, K5 merged, K6 split, U1 value updated, C1 kept in part (with the lost element: reason, example,
condition or scope, hedge or time qualifier, specific value or identifier, other clause), C2 meaning changed
(with direction), G1 gone, X1 structural, X2 unclear (reader). A structure field records merged or split
alongside lossy outcomes. Roll-ups: same meaning, updated, changed, gone, not judged.

Pipeline: a script stage codes K1, K3, K2 and separators exactly. Every other line becomes a packet: the old
line with its section and three neighbors each side; candidate new lines (top 24 by character overlap plus
every line sharing an exact identifier such as a commit hash or item number), each with section and one
neighbor; the full new memory to search before calling a line gone. Candidate recall on labeled items: 96%.
Reader instructions: `codebook/READER_PROMPT_v2.1.md` (frozen).

Eval: 150 items (100 natural lines stratified by an earlier coding, 50 planted edits with known answers),
split into dev and test halves. Gold: a human labeled 30 dev items; Claude Opus labeled the other natural
items; planted items use an answer key. Results for the frozen reader (Claude Sonnet 5.5):
- Dev (67 reader items, instructions iterated on these): 64/67 exact, kappa 0.95.
- Test (66 reader items, one run, never used for development): 53/66 raw (kappa 0.76). Nine gold labels
  were then corrected after seeing the output (five factual errors in the gold, four labels made before
  rules were settled), all in the reader's favor, reviewed and accepted by the human: 62/66 (kappa 0.92),
  roll-up 64/66. Remaining reader errors cluster on "a rule lost an exception" (gold says meaning changed,
  reader says kept in part).
- Claude Haiku 5.5 was clearly worse; Claude Opus 5.5 was about equal to Sonnet at higher cost.

Cost: about 200,000 tokens per batch of about 33 lines, run as subagents on a flat subscription (no metered
API). This caps the sample at a few thousand lines.

## Population facts for sampling

- 11.1 million of the 19.9 million old lines are not kept word for word; the reader sample is drawn from
  those. Script-stage outcomes are counted exactly for all lines.
- 48 agents with rewrites; 44 were active in October. The other four joined Nov 9 to 18 (Claude Fable 5.2,
  GPT-6.2 Astra, GPT-6.2 Sol, Gemini 4 Carbon); they include the two highest-capability models.
- Agent-by-period cells: 130 (38 in A, 44 in B, 48 in C); median 232 rewrites per cell.
- Rough groups by median share of old lines kept word for word per rewrite (medians mix periods):
  light-touch and very frequent (77 to 87% kept, up to about 100 rewrites a day, several loop-heavy);
  about 30 selective editors (35 to 75%); about 9 wholesale rewriters (under 25%, mostly older or
  lower-capability models); a duplicate-heavy group (30 to 47% of memory is repeated lines, overlapping the
  others).

## Proposal

1. Agents: the 44 active in October. Optionally a small period-C-only cell for the four late joiners, as the
   top of the capability range, excluded from period comparisons.
2. Two tiers:
   - Breadth: every included agent, 20 to 30 lines per agent-period cell (about 2,500 to 3,600 lines). Gives
     each agent's outcome rates to about plus or minus 10 points; supports comparisons across agents
     (capability, model family) within period.
   - Depth: 6 to 8 focus agents present in all three periods, chosen to span the groups, about 300 extra
     lines each (1,800 to 2,400 lines). Gives within-agent detail: outcome by line type, and the same agent
     across the three periods.
3. Draw: within a cell, simple random lines from the not-kept-word-for-word pool, at most 2 lines per
   rewrite. Lines inside confirmed loop stretches are kept and tagged; results reported with and without.
4. The reader also records each line's type (rule, fact, state, log, plan, peer, reflect, other), checked
   first against the 100 natural eval items, which already carry a type from earlier coding.
5. Estimation: cell rates from the sample; pooled rates weighted by each cell's population of not-kept lines;
   overall line fates combine the exact script counts with the weighted reader rates; confidence intervals
   that account for clustering by rewrite.

## Open questions for review

1. Is the two-tier design sound, or is a flat allocation (for example 60 lines per cell, 7,800 lines) better
   given the questions?
2. Allocation: equal per cell, proportional to cell population, or something else? Should the
   wholesale-rewriter group get more lines, since almost all of its lines reach the reader?
3. Is "at most 2 lines per rewrite" the right cap? Should the unit be rewrites first, then lines?
4. How should depth agents be chosen without biasing claims about the village as a whole?
5. Anything in the eval or the reader that should block the run?
