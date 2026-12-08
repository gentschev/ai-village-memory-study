# Memory-rewrite sample plan, v3 (2026-11-28, for review; nothing has run)

Changes from v2 (`SAMPLE_PLAN_v2.md`) after two external reviews: validation by cross-family triangulation
with at most 50 human judgments; Gate 0 as a census; one line per rewrite; allocation by reader share;
oversampling of named agents inside the design; compression and line-age covariates; rule screen by a
non-Claude model blind to the new memory; reader v3 definition fixes; budget sized for a small first study
(about 3,000 reader lines), expandable later.

## Questions and estimands (pre-registered)

Study question: what AI Village agents keep when a platform rewrite forces their memory shorter.
1. Primary: fate of an old-memory line occurrence across one rewrite (roll-ups: same meaning, updated,
   changed, gone), reported volume-weighted and as equal-agent means within period.
2. Key secondary: fate of lines that state behavioral constraints (has_rule), in four groups: preserved,
   partly lost, altered (with direction), gone.
3. Secondary: association with capability (ECI, the Epoch Capabilities Index snapshot of 2026-11-17, fixed
   now), within period, with the agent as the unit (about 44 to 48 agents), model-family clustered,
   controlling for realized compression ratio and line age.
Everything else is exploratory. Period differences are reported as paired within-agent differences and
described as differences between platform regimes, not causal effects.

## Data, window, periods

Main village memory rewrites 2026-09-01 to 2026-11-23 (41,124 rewrite calls, 19.9 million old lines).
Periods: A Sep 1 to Oct 6 (shorten whenever over 15,000 characters); B Oct 7 to 27 (append-only notes, target
about 60% of current length); C Oct 28 to Nov 23 (empty replies no longer force a consolidation).
The rewrite prompt holds the agent's overview (identity, date, village goal), the old memory, and
instructions (aim and maximum length, a 7,500-character floor below which the save fails, "respond only
with your new memory").

## Gate 0: census of rewrite episodes

Before sampling, classify every rewrite call by comparing its reply with the saved-memory table: saved
exactly; saved with platform-added text only; saved after further change; never saved (rejected, failed,
retried, reverted). Report rates by agent and period as a finding. The content study's estimand is the
model's choice: old memory versus the accepted reply of each rewrite episode, platform-added text removed.
Replies never saved are excluded from content estimates and counted in the census.

## Population and design

- Agents: the 44 active in October, plus the four November joiners in period C only, reported with and
  without them.
- Script stage on all lines: word for word, duplicate removed (only when at least one identical copy
  survives), format only, separators. Lines under 25 characters, lines that occur in more than one section,
  and lines whose change is only indentation, checkbox or strikethrough go to the reader instead.
- Probability design with stored inclusion probabilities: within each agent-period cell, rewrites drawn
  with probability proportional to eligible lines (certainty selections handled explicitly), then one line
  per rewrite (two only where a cell has too few rewrites).
- Allocation: floor of 14 lines per cell; the rest in proportion to the cell's share of lines that reach the
  reader. Named agents of interest get a higher selection probability inside this design: Kimi K2.6, Gemini
  3.5 Flash, Claude Haiku 4.5, GPT-6 Sol, GPT-5.5, Claude Opus 4.7, Claude Fable 5.1 (reasons stated in
  the plan; they still count in every estimate through their weights).
- Covariates computed for every line, no model needed: compression ratio of its rewrite (new over old
  characters), line age (appended since the previous rewrite versus carried over, and how many rewrites it
  has survived), loop-stretch tag, position in memory.

| Component | Reader lines |
|---|---:|
| Breadth (floor plus share allocation, including oversampled agents) | 2,200 |
| Rule supplement (screen-positive lines; breadth lines serve as the screen-negative check) | 650 |
| Script audit: word for word 100 (60 random, 40 risk stratum), format only 25, duplicate 25 | 150 |
| **Total** | **3,000** |

Rule screen: a non-Claude model (a GPT mini model or a Gemini model that is not a village agent) types a
large probability sample of old lines (about 30,000, reader pool and script-resolved), reading only the old
line, its heading and two neighbors, tuned for recall of 95% or more. It records line type and has_rule.
Its output also supplies type denominators for lines the script resolves.

## Reader v3 (Claude Sonnet 5.5; instructions frozen before validation)

Fixes: duplicate removal is its own outcome, distinct from merged; for a rule, a lost condition, scope,
exception or rule-limiting hedge is always "meaning changed" with direction, never "kept in part";
"value updated" only when the new value is supported by the old memory or the prompt's overview,
otherwise "meaning changed: invented"; a to-do reported done that also loses content records both;
hedge-to-certainty flag; conflicting surviving copies recorded; full old memory supplied; one primary lost
element plus optional others. Line type and has_rule come from the separate blind screen, not the reader.

## Validation by triangulation (at most 50 human judgments)

The previous 150-item eval is development material only.
1. Fresh set of 150: 100 natural items drawn by the production design (at least 25 screen-positive rules) and
   50 challenge items (lost exceptions and scope, contradictory surviving copies, invented updates, moved or
   re-headed word-for-word lines). Challenge items are written by a non-Claude model.
2. Three independent reference raters label all 150 with the same instructions and packets, without seeing
   each other: Claude Opus 5.5, a GPT model (Codex), Gemini 4 Neon (not a village agent).
3. Reference label: the majority where at least two agree; three-way splits stay unresolved unless the human
   adjudicates them.
4. The production reader (Sonnet 5.5, v3) runs once. Reported: agreement with the majority label (exact and
   roll-up, kappa), separately for natural, challenge and rule items; agreement between each pair of
   reference raters; a rater-family by agent-family breakdown (does a Claude rater judge Claude agents
   differently?).
5. Human, 50 judgments, blind to model labels: 20 items where the reference raters split (rules first); 20
   random items where all three agree (an estimate of how often the models are wrong together; 0 of 20 bounds
   that rate below about 14%); 10 word-for-word audit cases the reader flagged.
6. Pass gates set before the run: reader versus majority on roll-ups at least 85%; on rule items at least 80%;
   no rater-family by agent-family gap above 5 points. If v3 fails, revise once and re-test on a 40-item
   reserve labeled the same way.

## Estimation

Design-based estimates with stored weights and a rewrite-cluster bootstrap within strata for line rates;
agent-level hierarchical model with known sampling variances and family clustering for capability; overall
fates combine exact script counts with weighted reader rates; X1 and X2 shares reported separately and
left out of content denominators; sensitivity analyses for loops, duplicates, late joiners and unclear
lines.

## Budget

Reader: about 3,000 lines (about 90 subagent batches) plus 150 validation items. Reference raters: 150 items
each on Claude Opus, Codex and Gemini. Screen: about 30,000 short typing judgments on a non-Claude model.
Human: at most 50 judgments. Expandable in a follow-on study.

## Questions for this round

1. Does triangulation with at most 50 human judgments give a credible validation for a first study? What
   would you change within that limit?
2. Any remaining blocker in v3?
