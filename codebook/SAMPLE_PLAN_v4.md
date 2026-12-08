# Memory-rewrite sample plan, v4 (2026-11-29, approved to run)

v4 folds in the third external review (Codex, GPT; Gemini 4 Neon) of `SAMPLE_PLAN_v3.md` and the study
lead's limits: a small first study of 10 to 20 human hours in total, at most 50 human judgments, subscription
compute only (no metered API, so no API batch mode). Where the reviewers asked for more than that allows, the
item is listed under "Deferred" with the limitation it leaves.

## Questions and estimands (pre-registered)

Study question: what AI Village agents keep when the platform makes them rewrite their memory shorter.
1. Primary: the fate of an old-memory line occurrence across one accepted rewrite (roll-ups: same meaning,
   updated, changed, gone), volume-weighted and as equal-agent means, within period.
2. Key secondary: the fate of lines that state behavioral constraints (has_rule). Reported as preserved, partly
   lost, altered (with direction) and gone, judged on the rule-bearing text of the line; losing an incidental
   fact from a line whose rule is intact is not "rule partly lost".
3. Secondary: association with capability (ECI, the Epoch Capabilities Index snapshot of 2026-11-17), within
   period, the agent as the unit. The main result is unadjusted for realized compression (compression is an
   outcome of rewriting); a compression-adjusted association is reported separately as a conditional result.
   Assigned length limits from the prompt are covariates. Treated as exploratory: few model families, so
   results are shown with and without family adjustment, with the agent count per period.
Everything else is exploratory. Period differences are differences between platform regimes, not effects.

## Data, window, periods

Main village memory rewrites 2026-09-01 to 2026-11-23: 41,283 rewrite calls (41,124 with a non-empty
reply), 19.9 million old lines. Periods: A Sep 1 to Oct 6 (shorten whenever memory passes 15,000
characters); B Oct 7 to 27 (append-only notes, target about 60% of current length); C Oct 28 to Nov 23 (empty
replies no longer force a consolidation). The full prompt and reply of every call are saved locally
(`scripts/rewrite_texts.py`), so the census, the script stage and the sample all read one local copy.

## Gate 0: census of rewrite episodes

An episode is one rewrite request and its retries: calls by one agent on the same old memory within three
hours. For every call, `scripts/gate0_census.py` finds the best-matching saved memory version 0 to 60 minutes
later and records, separately:
- installed: exact; reply plus added lines (platform headers or appended notes); reply changed; nothing saved;
  empty reply;
- what changed before installation (the added and missing lines, characterized from a sample of 400);
- later reversal: the old memory saved again within 24 hours.
The accepted reply of an episode is the first call whose reply was installed. (Census result, 11-29: 95.7% of replies were saved exactly and no reply was saved with lines added, so the
content population is the replies saved exactly; details in `memory-comparison-v0.md`.) The content estimand is
**content fate in accepted rewrite episodes**: old memory against the accepted reply, platform-added lines
removed. Episodes with no installed reply are reported in the census, not in content estimates. Rates by agent
and period are a finding in their own right.

## Population and design

- Agents: the 44 active in October; the four November joiners in period C only, reported with and without.
- Script stage on every line (exact textual classifications, not semantic fates): word for word, duplicate
  removed (only when an identical copy survives), format only, separators. Lines are compared after collapsing
  whitespace, so indentation changes count as word for word; checkbox and strikethrough changes are never
  format only. Lines under 25 characters and lines found in more than one section go to the reader.
- Breadth sample: within each agent-period cell, rewrites drawn with probability proportional to their number
  of reader-pool lines (certainty selections handled explicitly), then one line per rewrite (two where a cell
  has too few rewrites). Floor of 14 lines per cell; the rest in proportion to the cell's reader-pool share.
  Oversampled inside the design, with weights: Kimi K2.6, Gemini 3.5 Flash, Claude Haiku 4.5, GPT-6 Sol,
  GPT-5.5, Claude Opus 4.7, Claude Fable 5.1.
- Covariates for every line, no model needed: compression ratio of its rewrite, textual line age (whether the
  exact text was present one rewrite earlier, and for how many consecutive rewrites; this is textual, not
  semantic, survival), loop-stretch tag, position in memory.

| Component | Reader lines |
|---|---:|
| Breadth (floor plus share, including oversampled agents) | 2,200 |
| Rule supplement: screen-positive lines, separate stratum | 650 |
| Script audit: word for word 100 (60 random, 40 risk stratum), format only 25, duplicate 25 | 150 |
| **Total** | **3,000** |

## Rule screen

GPT-6.2 Sol through the Codex CLI types about 10,000 probability-sampled old lines (reader pool and
script-resolved), seeing only the line, its heading and two neighbors: line type (rule, fact, state, log, plan,
peer, reflect, other), has_rule, and the rule-bearing words. Tuned toward recall. Its counts are predicted
type denominators, not exact ones, and its 95% recall is a target until measured. Measurement: Gemini 4 Neon
types has_rule blind on the breadth and script-audit samples (both pools), and the human records has_rule on
the 50 human items. Screen misses are estimated in both pools from those probability samples.

## Reader v3 (Claude Sonnet 5.5; frozen before validation)

Changes from v2.1: duplicate removal is its own outcome, distinct from merged; for the rule-bearing text of a
line, a lost condition, scope, exception or rule-limiting hedge is "meaning changed" with direction, never
"kept in part"; "value updated" becomes "reported update or completion", with a separate support field
(supported in the supplied context, contradicted in it, or not established; contradiction only for a
demonstrable conflict); a reported-done to-do that also loses content records both; hedge-to-certainty flag;
conflicting surviving copies recorded; full old memory supplied; one primary lost element plus optional others.
Batches of about 33 lines per subagent, as validated (dev 64 of 67, test 62 of 66 exact).

## Validation (at most 50 human judgments)

The 150-item eval used so far is development material only.
1. Fresh set: 100 natural items drawn by the production design (at least 25 screen-positive rules) and 40
   challenge items (lost exceptions and scope, contradictory surviving copies, unsupported updates, moved
   word-for-word lines) made by GPT-6.2 Sol from real old lines. Natural and challenge results are always
   reported separately.
2. Three reference raters label all 140 blind to each other: Claude Opus 5.5, GPT-6.2 Sol (Codex CLI), Gemini 4
   Neon, the two CLI raters both at medium reasoning effort (Gemini's high-effort variant took about four times
   longer for the same labels on a test). Reference label: the majority where at least two agree; three-way splits stay unresolved unless the
   human adjudicates them. This is model consensus with a limited human audit, not ground truth.
3. The production reader runs once. Reported: agreement with the majority and, separately, with the GPT plus
   Gemini consensus (no Claude rater); exact and roll-up, kappa; pairwise rater agreement; a rater-family by
   agent-family table as exploratory, with counts.
4. Human, 50 judgments, blind to every model label, first labels kept; has_rule recorded on each:
   - 25 drawn at random from the 100 natural items (the only estimate of reader error against a human);
   - 15 rule cases (exceptions, scope, updates, conflicting copies), reference-rater disagreements first;
   - 5 word-for-word audit cases the reader flagged as changed in context;
   - 5 random word-for-word audit cases the reader approved.
5. Gates, set now: reader against the majority on natural items, roll-up agreement at least 85% (weighted);
   on rule items, detection of loss or alteration and correct preservation reported separately, each at
   least 80%. If v3 fails, revise once and re-check on a 40-item reserve labeled by the three raters only; that
   is a consensus check, not new human validation.
   Used once, 11-29: v3 met the rule gates and missed the weighted roll-up gate (82%), and it leaned toward
   "changed" (24 of 97 natural lines against the majority's 19). The study lead approved reader v4
   (`READER_PROMPT_v4.md`: close-call rules with development-set examples, a required second-copy check).
   Re-check set (`validation_build.py reserve`): 30 breadth and 10 supplement lines not in the validation
   set, plus the 5 unused conflict challenge items, labeled by the three raters on v3 instructions. v4 is
   also run on the 135 validation items; since the close-call rules were written after reading v3's
   disagreements there, the reserve is the clean measure. The human 50 labels score whichever reader is
   used, since they label the lines, not a reader's output.
   Result (11-29, before Gemini's reserve labels): on the validation set v4 scored 82% roll-up unweighted
   (v3 87%), 86% weighted (v3 82%), rule loss detected 10 of 15 (v3 12), second copy found 3 of 5 (v3 1). On
   the reserve, against Opus and Codex: 86% unweighted, 94% weighted, second copy 4 of 5 and 5 of 5 on a
   repeat run. v4 run twice on 32 reserve natural lines agreed with itself on 27 (84% roll-up), the same rate at
   which v3 and v4 agree (84 of 100): the version difference is within the reader's run-to-run variation.

## Model overlap with the agents studied

Every GPT model the Codex CLI offers is also a village agent, as are the reader (Claude Sonnet 5.5) and the
Claude rater (Claude Opus 5.5); Gemini 4 Neon is not. GPT-6.2 Sol was chosen over GPT-6 Astra (1,001 rewrites
in the window, all three periods) because it joined on November 18 and appears only in one period-C cell.
The study lead's judgment (2026-11-29) is that this is a minor confound: the codebook classifies what happened to
each line and does not grade a rewrite as good or bad, so there is little room for a model to favor its own
rewrites. It is still measured: agreement of the reader and of each rater is reported with and without the
lines written by the same model, and by agent family.

## Estimation

Line rates: design-based, stored inclusion probabilities, variance by the with-replacement approximation
within agent-period strata (rewrites as clusters). Rule estimates combine breadth and supplement lines with
combined inclusion probabilities, 1 - (1 - p_breadth)(1 - p_rule). Script counts are exact textual counts;
the audit's error rate is applied as a correction with sensitivity bounds. Capability: agent-level model
with known sampling variances. X1 and X2 shares reported separately, outside content denominators.
Sensitivity analyses: loops, duplicates, late joiners, unclear lines, rule-screen misses.

## Budget

Compute on subscription: reader about 3,000 lines (about 90 Sonnet subagent batches); reference raters 140
items each (Opus subagents, Codex CLI, Gemini 4 Neon); rule screen about 10,000 lines on Codex (about 35 calls);
blind has_rule check about 2,350 lines on Neon. Human: the 50 judgments (about two hours) plus decisions.

## Deferred (limitations stated in the report)

- Proposition audit: estimates concern line occurrences, not amounts of distinct information.
- Semantic line lineage: line age is textual.
- Single-item reader calls instead of 33-line batches: batched accuracy on the old eval (95% dev, 94% test)
  leaves too little room for a difference to show on 67 items, and single calls cost about three times as
  much per line.
- A second human rater and a delayed re-label.
- Split of the line outcome and the rule fate (11-30): the codebook judges rule text in both, and about 5% of
  production rule lines carry combinations it does not allow. A follow-up should restrict the line outcome and
  "what was lost" to the non-rule part of a line and make rule fate the only judgment of the rule. This study
  reconciles at analysis time (`scripts/label_rules.py`) and reports "partly lost" both ways.

## Deviations as run (added 2026-12-04)

Counts and results that differ from the text above. The text above is left as written.
- Rewrite calls: 41,282 (`gate0/summary.txt`), where "Data, window, periods" says 41,283. Accepted rewrites
  39,520, holding 18.7 million old lines; the 19.9 million above counts every call.
- Breadth sample: the allocation came to 2,195 lines against the 2,200 planned. Rule supplement: 649 lines
  against 650.
- Reserve agreement of reader v4: 24 of 29 natural breadth lines, 90% weighted, against the majority of all
  three raters (`validation/reserve/scores_sonnet_v4.txt`). The 94% under "Validation" was scored on 11-29
  against two raters, before the third rater's reserve labels arrived. Unweighted: 31 of 38 reserve natural
  lines, 80 of 98 on the development set (80 of 97 as first scored on 11-29, before the third rater's last eight
  development labels were merged; the score file was regenerated on 12-04).
- Rule-loss detection, the 80% bar under "Validation": reader v4 detected 10 of 15 on the development set and
  12 of 17 with the reserve, so the bar was not met. The rule-preservation estimates are reported with a
  rater-corrected sensitivity (`production/estimates_secondary_v1.txt`).
- Rule screen recall, a target of 95% under "Rule screen": the screen flags 386 of the 389 breadth lines the
  second screen (Gemini 4 Neon) calls a rule, and 14 of the 15 the human reader calls a rule. It is broader
  than the human reading: he calls 14 of its 22 flagged lines a rule.
- Planted conflict items: 0 of 10 against the key for reader v4 (7 coded changed, 3 coded same); the key codes
  a contradicting second copy as updated. The key was not changed.
- Human labels: 50 lines (25 random natural lines, 15 rule cases, 10 audit lines of the script stage). No
  further blind human check was run on script-settled headings or on rule lines the reader called preserved;
  both rest on AI raters and the AI reader.
- Estimand 1 is also reported with each agent counted once (`production/estimates_v1.txt`), since the
  line-weighted figures give more weight to agents that rewrite often.
- Standard errors of the pooled capability regressions are clustered by agent. The rule estimates use each
  line's own breadth selection probability, rebuilt for supplement lines by `estimate_secondary.breadth_prob`
  (it reproduces the stored value for all 2,195 breadth lines); an earlier version used the cell's rate.
- Empty rule verdicts (study lead, 12-05). The reader returned an empty `rule_fate` on 67 of the 1,209
  screen-flagged lines it labeled, though every packet carried rule text. Completed by
  `scripts/complete_rule_fate.py` without changing the reader's output file: 20 lines the reader coded as a
  lead-in label with no content of its own (X1) are treated as not rule lines and left out of the rule
  figures; 15 whose whole content the reader found carried (K3 to K6) are preserved; 2 coded gone are gone;
  for the 30 coded updated or changed, the same reader (Claude Sonnet 5.5, same prompt and packets, shown its
  first-pass line label) was asked for the missing field: 26 preserved, 3 altered, 1 gone. The three altered
  verdicts recode their lines to meaning changed under `label_rules.py`; one is a breadth line, and no
  roll-up share in `estimates_v1.txt` moved. Rule figures are also reported with finished to-dos (line coded
  updated, reported done; 71 lines, 63 of them rated preserved) shown apart from preserved rules. The
  validation labels were not completed in the same way: the reader's three empty verdicts there stay a
  class of their own in the rater correction.

## Phase 2: taxonomy refactor (study lead, 11-30)

The taxonomy has grown clunky across v1 to v4 and should be refactored in any continuation. Problems seen so
far, each with its evidence:
- Rule text is judged twice (line outcome and rule fate); about 5% of production rule lines conflict
  (`scripts/label_rules.py`). Split: line outcome for the non-rule part, rule fate as the only rule judgment.
- The four "same meaning" subtypes (duplicate removed, reworded, merged, split) are where the reader flips most
  between runs (reader v4 repeat run, 11-29: duplicate removed against reworded, merged or updated); they matter
  little for the estimates, since all roll up to "same". Consider recording structure (merged, split) as its
  own field and dropping the subtypes from the outcome.
- "Kept in part" against "split" and "structural" against "reworded" were the main reader-rater disagreements
  (validation, 11-29); both depend on judgment the codebook leaves implicit.
- "Updated" mixes newer values, completions and added facts, with support recorded separately.
- "Rule" does not separate technical constraints ("right-facing actors need pivot x under 868") from behavioral
  rules ("never post without approval"); the study lead found the line between them unclear while labeling
  (11-30). Consider a separate type for technical constraints and parameters.
- To-do items against rules: the screen, tuned toward recall, marks some plain next actions as rules; the
  study lead asked whether a to-do counts (11-30). The definition says no unless part of it limits how to act;
  a continuation should state this in the reader and screen instructions with examples.
- Lead-in labels: a label that only introduces the lines below it is structural, but one that carries rule
  meaning for them ("Never:", "Rules:") is not; the study lead drew this line in the human check (11-30). The
  codebook should say so, and the rule screen should treat such a label's meaning as part of each line under it.
- In the human check (11-30) 8 of the 9 rule-screen disagreements were to-dos, settings or parameters that the
  screen counted as rules and the study lead did not; the rule-fate estimates cover that broader set.
- "What was lost" takes one primary element from a list that mixes kinds of content (reason, example) with
  kinds of rule change (condition or scope), which the rule fate also covers.
