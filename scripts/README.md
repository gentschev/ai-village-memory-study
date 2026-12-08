# AI Village study scripts

The memory study's scripts are in the second table. The first table is history: spot-check scripts from 2026-11-02, run against one day of the public website feed (not the
Hugging Face dataset). Findings and data notes are in the author's working notes, not published. `fetch_public_day.py` pulls the inputs below;
`fetch_subset.py` pulls filtered history from Hugging Face once access is approved.

Inputs (not committed; fetch fresh, they are large):

```
V=00ebc425-074c-466f-ab2d-5aa2efa445aa   # main village id
curl -s "https://theaidigest.org/village/api/computer-use-sessions?villageId=$V&since=2026-11-02T00%3A00%3A00.000Z" -o cus.json
curl -s "https://theaidigest.org/village/api/events?villageId=$V&page=1&sinceEventIndex=633000" -o events.json
```

Run each with `python3 -I <script> cus.json [events.json]`. The downloaded files are untrusted
data; keep them in a separate directory from the scripts.

| Script | What it does |
|---|---|
| `inventory.py` | Turns per model; share of turns with a message, with thinking, with a bash command, with tool output |
| `fields.py` | What empty-action turns carry; `system` and `error` field samples; GUI action kinds |
| `spotcheck.py` | Bash regime: message after a command with output; a regex success-vs-error proxy by model (does not work, see findings) and a 2-per-model sample to judge by hand |
| `guisample.py` | GUI regime: turns whose next-turn narration describes the screen; writes the turn ids whose screenshots to fetch |
| `chatclaims.py` | Chat messages carrying commit hashes or URLs, checked against the speaker's own commands and outputs that day |
| `numclaims.py` | Numbers stated in chat, checked the same way |
| `virtue.py` | Keyword lexicon for virtue talk by model (noisy; see findings) |

Screenshots: `https://village-screenshots-sfo2.sfo2.cdn.digitaloceanspaces.com/computer-use-turns/<turn id>.png`,
1024x768 PNG. The screenshot keyed by turn N shows the screen after turn N's action; the narration
that describes it is in turn N+1.

## Full-window scripts (Data Scout grant, revised 2026-12-04)

Run order and what can be rerun without the gated dataset: `../README.md`. Claim-to-output index: `../CLAIMS.md`.

Run from the repo root with `python -I` (scripts add their own directory to the path for `shapes.py`).

| Script | What it does |
|---|---|
| `shapes.py` | Shared: reads Anthropic, OpenAI Responses, chat-completions and Gemini output into tool call present, visible text, visible reasoning, hidden reasoning, unknown shape; `tool_names` reads call names from the structural `name` field |
| `turn_stats.py --out data/derived/turnstats [--local DIR]` | Streams turns: per agent-day turns, quiet turns, quiet with no text, text and visible-reasoning lengths, hidden reasoning, within-session gaps (p50, p90, share over 300 s); per session first and last turn and how it opened. Scaffold openers excluded by structure. `--local` reads a local copy for testing |
| `events_daily.py <events.jsonl> <memory_versions.csv> <out_dir>` | Each consolidation with its trigger (called, forced after empty reply, other) and linked memory row; consolidations, forced ones and pause calls per agent-day |
| `memory_versions.py <agent_memories.jsonl> <agents.jsonl> <out.csv>` | One row per memory version: length, exact prefix, unchanged, strict append, shortened, line retention in order (LCS) and ignoring order, after whitespace normalization. No text stored |
| `build_daily_panel.py data/derived <agents.jsonl> <out.json>` | Joins the above by agent id into the charts page's daily panel, 09-01 to 11-23 |
| `turn_rows.py --start --end --out` | One row per turn (timing, tool call, action, text and reasoning length) for a window; for within-day analyses |
| `loop_endings.py data/derived <raw dir>` | Pause removal and return against the quiet loops: per-agent before/during/after table, hour-by-hour on 11-05 and 11-09, memory retention 11-04 to 11-10; output `data/derived/episodes/loop_endings.txt`. Its dose table (pause calls a day) is superseded by `control_recheck.py` |
| `pilot_memory_extract.py <memory_versions.csv> <agent_memories.jsonl> <out_dir>` | Memory reading pilot sample (GPT-5.5, Claude Opus 4.7, 11-04 to 11-10), chosen by date and line retention only; writes the version texts and `sample.json` |
| `pilot_check_quotes.py <pilot dir> <reading report>` | Checks every quote in a reading report appears verbatim in the version it cites |
| `quiet_sample.py <out_dir>` | One pass over turns: refusal turns per agent-day by structural markers (`refusals_agent_day.csv`) and a fixed-seed random sample of 25 readable quiet turns per chosen loop day (`quiet_sample.jsonl`) |
| `quiet_check_quotes.py <sample_X.md> <reading_X.md>` | Checks every quote in a quiet-turn reading against the turn it cites |
| `loop_episodes.py <agent_day.csv> <out_dir>` | Sustained-quiet-activity episodes under the rule approved 11-25 (start at 200 quiet turns and 80% quiet, continue at 200 and 50%, single days count; refusals not quiet), plus the threshold grid |
| `llm_prompt_peek.py`, `llm_calls_list.py` | Reading aids for `llm_calls/<day>.jsonl.zst` (full requests as sent): one consolidation call's request, and one agent's calls in a time window |
| `llm_tools_by_agent.py <day.jsonl.zst> <agents.jsonl>` | Tools offered to each agent in its first and last call of a day (pause availability on 10-20 and 11-05) |
| `memory_prompts.py <out_dir> <day.jsonl.zst>...` | Memory prompt templates per day: the append prompt (the call after a `consolidate` call, by position) and the rewrite prompt (one-message calls without tools) |
| `rewrite_calls.py <out_dir> [first last]` | Every memory rewrite request (one message, no tools; Gemini sends one prompt string), streamed from `llm_calls`: old and new memory size, size targets read from the template, ordered line retention, and samples of dropped and kept lines |
| `rewrite_sample.py data/derived/rewrites` | Blind coding sample: 2 rewrites per agent and period for 8 agents, dropped and kept lines shuffled, key kept apart |
| `rewrite_coding_analysis.py data/derived/rewrites` | Joins the line codes with the key; drop share by category, period, agent and waiting flag |
| `eci_rewrites.py <eci_scores.csv> data/derived/rewrites` | Rewrite size, overshoot and line retention per agent against Epoch's Capabilities Index (snapshot 2026-11-17), with rank correlations and permutation tests |
| `q3_extract.py <memory_versions.csv> <agent_memories.jsonl> <episodes.csv> <out_dir>` | Framing question 3 sample: memory versions 1 and 8 days before each loop's first day and for four controls, under neutral codes with the key kept apart |
| `control_recheck.py data/derived` | Pausing before the pause tool's removal against loops after it: capped share of the day paused per agent for three windows, sustained loops and first onsets by every cut point, Fisher exact p and rank correlation, the 10-20 pace check; output `data/derived/q3/control_recheck.txt` |
| `change_windows.py data/derived` | Saves, rewrite requests, strict appends, memory size, turns, quiet share and gap between turns for the windows between the main scaffolding changes (Sep 1-16, Sep 17-Oct 5, Oct 7-19, Oct 20-Nov 4, Nov 5-8, Nov 9-23), pooled and per agent; outputs `data/derived/change_windows.txt`, `change_windows_by_agent.csv` |
| `q3b_extract.py <memory_versions.csv> <agent_memories.jsonl> <episodes.csv> <out_dir> [batch2]` | Second waiting-rule sample (2026-12-05): the three heavy pausers that did not loop and three loopers drawn by seed, three memory versions each (10-12, 10-19, 10-21), under neutral codes with the key kept apart. With `batch2`: the three other heavy pausers that did not loop and the three remaining 10-20 loopers, codes agent07 to agent12 |
| `q3_check_quotes.py <versions_dir> <reading reports>` | Checks every quote in the q3 and q3b reading reports appears verbatim in the version it cites |
| `turn_action_summary.py <turn_rows.csv> <out.csv>` | Per agent-day counts of turn kinds (quiet, computer wait action, tool call with no computer action, other computer action) from the per-turn table; read by `control_recheck.py` |
| `tool_call_sample.py <out_dir>` | One pass over the dataset's turn table: for the four agents with two-minute gaps and four comparison agents, tool-name counts by day, a seeded sample of 12 non-computer tool calls each with input and seconds to the next turn, and the first 30 turns on 10-20; for reading |
| `pause_time.py <events.jsonl> data/derived/events` | Capped pause time per agent-day: each pause call in 9:00 to 17:00 Pacific cut at the agent's next logged event and at 17:00 (`pause_agent_day.csv`) |
| `pause_time_check.py <raw dir> data/derived` | Checks capped pause time against the gap to the agent's next turn on 14,717 pauses of 11-05 to 11-13 (`events/pause_time_check.txt`) |
| `size_cap_summary.py data/derived/rewrites <episodes.csv>` | Rewrite output against the stated target and maximum, per reply and per agent, and which replies match a saved version (`production/size_cap_v0.txt`) |
| `eci_summary.py data/derived/rewrites` | Saved copy of the capability correlations quoted in the findings: overshoot (45 agents) and word-for-word retention by period at three minimum rewrite counts (`production/eci_summary_v0.txt`) |
| `validation_score.py data/derived/rewrites [set] [reader]` | Reader against the three-rater majority on the validation set or the reserve: roll-up and exact agreement, rule fate, planted items (`scores_<reader>.txt`, `scored_rows_<reader>.json`) |
| `reword_check_build.py data/derived/rewrites` | Reworded or deleted: for dropped rule and waiting lines (plus 100 others), the five most similar lines of the new memory, for a reader to judge |
| `reword_v2_build.py data/derived/rewrites` | Rubric v2 (updated values survive in full): re-judge items for the v1 PARTIAL items |
| `reword_v2_join.py data/derived/rewrites` | Joins v1 and v2 judgments, marks removed duplicate copies by exact comparison, shares by line group |
| `rule_examples.py data/derived/rewrites` | Ten random rule lines not kept word for word, before and after, for the doc |
| `dup_check.py data/derived/rewrites` | Counts old and new copies of given lines in two rewrites (duplicate-removal check) |
| `rewrite_distinct.py data/derived/rewrites` | Duplicate-aware retention for every rewrite; saves new memories of the coding-sample rewrites |
| `distinct_summary.py data/derived/rewrites` | Duplicate-aware retention by period and agent, with ECI rank correlation |
| `rewrite_sample_all.py data/derived/rewrites` | Blind coding sample for the 39 other ECI-scored agents, 4 rewrites each, key kept apart |
| `reword_all_build.py data/derived/rewrites` | Reworded or deleted for every changed fact, plan and rule line of both samples; exact duplicates marked by script |
| `eci_lines.py data/derived/rewrites` | Weighted survival of facts, plans and rules per agent against ECI |
| `format_norm.py data/derived/rewrites` | Draft format-only normalization; share of sampled changed lines that match a new line after it (to be validated on the eval set) |
| `eval_fetch.py data/derived/rewrites` | Full, uncut old and new memory with section headings for every rewrite in the two coding samples (`eval/rewrites_full.jsonl`) |
| `eval_build.py select\|assemble data/derived/rewrites` | Memory-comparison eval set: `select` picks 100 natural items and a pool for planted edits; `assemble` applies the planted edits (`eval/planted_edits_script.json`, `planted_edits_agent.json`) and writes `eval/items.jsonl`, `split.csv`, `planted_answers.csv` and the labeling-page data |
| `identifiers.py` (module) | Identifier candidates for the memory comparison: pulls new lines sharing an exact identifier (EX-541, A.355, #262, hashes, file names) with an old line; used by `eval_build.py` and the labeling page |
| `agent_roles.py` (module) | `role_at(agent, timestamp)`: the short name of the agent's assigned goal at that moment ("Game dev", "Historian"), from `agents.jsonl` and `agent_goals.jsonl.gz`; empty when no individual goal was active. Used to cite agents as model plus role, and on the labeling page |
| `loop_stretches.py data/derived/rewrites` | One loop stretch per agent per Pacific day (largest flagged block of the day's first flagged rewrite, plus 20 lines each side) for blind reading under `data/derived/rewrites/LOOP_STRETCH_RUBRIC.md`; writes `loops/stretches.jsonl` (key with agent and date) and `loops/reader/S###.txt` (what readers see) |
| `reader_packets.py data/derived/rewrites/eval dev` | Memory-comparison reader inputs: script stage (K1/K3 by multiset count, K2 by format-normalized equality, X1 for separators and fences only) and, for the rest, a packet per line (old line with section and 3 neighbors; top-24 character-overlap candidates plus identifier matches, each with section and 1 neighbor, in memory order) plus the full new memory for the check before G1. Reader instructions: `codebook/READER_PROMPT.md` |
| `reader_score.py data/derived/rewrites/eval dev out1.jsonl ...` | Scores readers against the eval gold (Greg's labels, then Claude's, then the planted answer key): exact and roll-up agreement with kappa, line agreement, lost element, direction, structure, confusion list and every disagreement; natural and planted separately |
| `rewrite_texts.py data/derived/rewrites` | Full prompt and reply of every memory rewrite call (overview, old memory, instructions, reply), one pass over the Hugging Face llm_calls files into `texts/<day>.jsonl.zst`; every later step of the v4 sample reads this local copy |
| `gate0_census.py data/derived/rewrites` | Gate 0 census (`codebook/SAMPLE_PLAN_v4.md`): for every rewrite call, the best-matching saved memory version 0 to 60 minutes later (exact, reply plus added lines, reply changed, none, empty reply), old memory re-saved within 24 hours, episodes (request plus retries) and the accepted reply; streams `agent_memories.jsonl` holding only 8-byte line hashes; writes `gate0/calls.csv`, `summary.txt` |
| `sample_build.py data/derived/rewrites` | Script stage on every line of every accepted rewrite (exact census in `sample/call_counts.csv`) and the v4 probability draws with stored inclusion probabilities: breadth (PPS rewrites, one line each), rule-screen sample, script-audit pools; `sample/lines.jsonl`, `cells.csv` |
| `rule_screen.py data/derived/rewrites <codex\|agy> <components> <name>` | Line type and has_rule by a non-Claude model (`codebook/SCREEN_PROMPT.md`), prompt inline in batches of 200; Codex is the screen, Gemini 4 Neon the blind second typer |
| `validation_build.py data/derived/rewrites <supplement\|sources\|build\|audit>` | Rule supplement (650 screen-positive lines), challenge sources for the GPT writer (`codebook/CHALLENGE_PROMPT.md`), the blinded 140-item validation set (`validation/rater/`, key in `validation/key.json`), and the 150-line script audit |
| `rater_run.py data/derived/rewrites <codex\|agy>` | Reference raters on the validation set, working only inside `validation/rater/`; the Claude Opus rater runs as subagents with `validation/opus_brief.txt` |
| `human50_build.py data/derived/rewrites <page_dir>` | The 50 human judgments: 25 random natural, 15 rule cases (rater disagreements first), 5 flagged and 5 approved word-for-word audit lines; page data plus `validation/human_key.json` |
| `match_rank.py data/derived/rewrites eval` | Ranked likely new-line matches for the human page (words, character trigrams, identifiers, where neighbors went); `eval` tunes weights outside the human 50 and tests on it against rater-chosen lines |
| `human50_likely.py data/derived/rewrites <page_dir>` | Writes the ranked likely matches into the human page items |
| `production_build.py data/derived/rewrites [batch]` | Production reader set: all breadth and rule-supplement lines as packets, plus batch lists for Sonnet subagents on `READER_PROMPT_v4.md` |
| `human50_compare.py data/derived/rewrites <labels_dir>` | Compares the study lead's 50 labels with the raters and readers (outcome, rule screen, rule fate, audit); writes `validation/human_compare.json` |
| `human50_adjudicate.py data/derived/rewrites` | Applies the 11-30 discussion (10 items settled for the raters, 6 open); scores each labeler on the resolved items and recomputes the rater-corrected shares with the study lead's labels on the open items; writes `validation/human_adjudicated.json` |
| `outreach_pull.py` | Streams main-village `events.jsonl.gz` from Hugging Face and keeps every `OUTREACH_APPROVAL_REQUEST` / `_RESPONSE` row (raw model output dropped) in `data/derived/outreach/outreach_events.jsonl` |
| `outreach_ledger.py` | One row per outreach request id (agent, times, decision, medium, recipient, rationale, message, administrator comment) in `data/derived/outreach/ledger.csv`; prints counts by month and agent |
| `outreach_trace_pull.py` | For the rulings named in `RULINGS`: the memory version before the decision, the first three after, and the last at or before +1, +7, +30 days, in `data/derived/outreach/trace/versions.json` |
| `outreach_trace_view.py [index ...]` | Reading packets for those rulings: candidate memory lines ranked by shared words with the ruling. Candidates only; every judgment is made by reading |
| `label_rules.py` (module) | Reconciles the line outcome with the rule fate at analysis time (altered rule makes the line C2; doubtful "partly lost" flagged for a two-way range); used by the estimate scripts and to be used for every labeler |
| `complete_rule_fate.py data/derived/rewrites` | Completes empty rule verdicts in the reader's labels (lead-in labels left out, line outcome where it settles the verdict, the reader's second-request answers otherwise) and marks finished to-dos; writes `production/reader_v4_complete.jsonl`, which the estimate scripts read |
| `estimate.py data/derived/rewrites` | Primary estimates by period: script counts plus 1/p-weighted reader pool, CIs, rater-corrected shares, rule fate on breadth lines |
| `estimate_secondary.py data/derived/rewrites` | Rule fate with the supplement and script-resolved rule lines, script-audit bounds, capability (ECI) associations |
| `capability_exclusions.py data/derived/rewrites data/derived/episodes/episodes.csv` | Capability (ECI) against per-agent fidelity with looping agents left out (quiet-loop agents, loop-log agents, either, flagged cells); average-rank Spearman, permutation p, bootstrap intervals; writes `production/agent_fidelity.csv` |
| `alignment_corr.py data/derived/rewrites data/derived/alignment_scores_2026-12-03` | Exploratory: published per-model alignment and safety scores against per-agent fidelity, with ECI held constant |
| `textrule_compare.py data/derived/rewrites` | The Village Ethogram's text-matching rule (word for word, word-set Jaccard at least 0.6, else lost) run on every accepted rewrite and cross-tabulated with the script-stage codes and the reader's labels; a replication of their method, not a measure of ours |
| `family_compare.py data/derived/rewrites data/derived/episodes/episodes.csv` | Memory style (length, duplicates, line types, overshoot) and rewrite fidelity by model family, per agent and per agent-period cell, with permutation tests and an ECI-adjusted model; writes `production/family_compare_v0.txt` |
| `dup_mechanism.py . data/derived/rewrites/production/dup_mechanism.csv` | For every accepted rewrite, where each duplicate (K3) line's earlier copy sits (an earlier session segment or the same one), runs of 10+ duplicate lines, and identical adjacent session segments. Reads the rewrite texts; about 20 minutes |
| `dup_family.py data/derived/rewrites` | Duplicate share per agent before and after the 10-06 notes-prompt change, family tests, the mechanism by family, and compression with duplicates removed; output to stdout, saved as `production/dup_family_v0.txt` |
| `loop_memories.py data/derived/rewrites` | Candidate loop stretches in every old memory before a rewrite (structural: near-identical lines repeating close together); `loop_memories.csv`, `loop_blocks_sample.jsonl`. Candidates only; confirmation by reading under `LOOP_STRETCH_RUBRIC.md` |
| `speedup_chart_data.py`, `speedup_hourly.py`, `speedup_calls_by_day.py`, `speedup_per_agent.py`, `speedup_decomp.py`, `speedup_chart.py` | The 10-07 change of pace: gaps between consecutive model requests in the same session (requests with tools only), per hour, per day and per agent for 10-06 against 10-07, and the chart sent to the organizers (`data/derived/speedup_*.csv`, `speedup_oct6_oct7.png`). Read the raw `llm_calls` files |
| `announcement_reach.py <day.jsonl.zst> <events.jsonl> <agents.jsonl> <date> "<exact text>"` | Which agents' requests contained a given organizer message on a day, and which chat room each agent spoke in. An exact-string lookup of a known message, not a measure |
| `consolidate_desc_versions.py` | Versions of the consolidate tool's description by day (the 10-15 compact-handoff change and its 10-16 revert) |
| `idle_all_agents.py` | Superseded. Its `idle` column is phrase matching and is not used |

Joins: events to sessions by `data.computerUseSessionId`; memory rows have no session id, so they link
to consolidation events by agent and time (row saved at most 1 s before the event; report the lag and
a 60 s sensitivity). Never match in one direction only.
