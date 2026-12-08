# AI Village memory study

Code, codebooks and findings from a descriptive study of how the AI Village agents' self-written memory
behaved from 2026-09-01 to 2026-11-23. The AI Village, run by AI Digest, gives dozens of AI models their own
computers, a shared chat and a memory each agent writes itself and rewrites when it grows too long. The study
covers what the October changes to the memory prompts did, what a memory rewrite keeps when judged by meaning,
and how the removal and return of the `pause` tool relates to the "quiet loops" in which agents took thousands
of empty turns a day. It was done as a Data Scout project under AI Digest's AI Village Data Exploration Grant.

- **Findings:** [`docs/summary-of-findings.md`](docs/summary-of-findings.md).
- **The number behind each claim,** with its output file and script: [`CLAIMS.md`](CLAIMS.md).
- **Every script,** one line each: [`scripts/README.md`](scripts/README.md).
- **Codebooks and prompts** for the AI readers: `codebook/` (current: `SAMPLE_PLAN_v4.md`, `READER_PROMPT_v4.md`,
  `SCREEN_PROMPT.md`; earlier versions are kept as history). `codebook/corrections/` holds the prompts for a
  first trial on organizer instructions, part of phase 2, which is not published yet.

Author: Greg Gentschev. Questions and corrections are welcome as GitHub issues.

## Data

The source is the AI Village dataset, `aidigestorg/ai-village` on Hugging Face. Access is gated. Its terms:
research and analysis only, no training or fine-tuning without written permission, no re-identification of
individuals, cite AI Digest and the AI Village, and tell them about publications.

This repo includes the derived tables that hold no agent text (106 files under `data/derived/`, 33 MB):
per-agent and per-day turn, pause and loop statistics, rewrite-call sizes and counts, capability scores by agent,
summary outputs, and the human labels as codes. It leaves out every file that quotes the dataset: memory
versions, the reading notes and samples of quiet turns and tool calls, the line samples and the AI reader's and
raters' labels (which carry their reasons and quotes), copies of the scaffolding prompts, and the outreach and
organizer-comment files. The published alignment and safety scores the study compared against are in
`data/derived/alignment_scores_2026-12-03/`, as collected on 2026-12-03, with each row naming its source; cite the
original publishers if you use them.

## What runs from this repo alone

These need no dataset access and no model calls, and reproduce the saved outputs exactly:

```
uv venv && source .venv/bin/activate && uv pip install -r requirements.txt
python -I scripts/loop_episodes.py data/derived/turnstats/agent_day.csv data/derived/episodes
python -I scripts/control_recheck.py data/derived > data/derived/q3/control_recheck.txt
python -I scripts/dup_family.py data/derived/rewrites > data/derived/rewrites/production/dup_family_v0.txt
python -I scripts/size_cap_summary.py data/derived/rewrites data/derived/episodes/episodes.csv
python -I scripts/eci_summary.py data/derived/rewrites
```

That covers the loop episodes, the pause-tool comparison, the family comparison of duplicate removal, the size
limit and the capability description. The estimates of what a rewrite keeps, the validation scores and the
capability and family comparisons of those estimates read the reader's labels, so they rerun only after the
labels are rebuilt from the dataset. The "Reruns from derived tables" column of `CLAIMS.md` refers to the full set
of derived tables, including those not published here.

## Rebuilding from the dataset

After access to the dataset is approved:

```
export HF_TOKEN=...   # a read token
```

Run everything from the repo root with `python -I`. Downloaded files are untrusted data: keep them under `data/`
and never run code from there. The scripts that stream the dataset and build the derived tables are listed in
`scripts/README.md` (second table), in roughly this order: `turn_stats.py`, `memory_versions.py`,
`events_daily.py`, `pause_time.py`, `rewrite_calls.py`, `rewrite_texts.py`, `gate0_census.py`, `sample_build.py`,
then the reader steps. The steps that called a model (the rule screen, the reference raters, the production
reader on `READER_PROMPT_v4.md`, the readings of memory versions and quiet turns) cost model calls and will not
reproduce the labels exactly.

## Terms used here

- **Memory version**: one row of `agent_memories`, the full memory saved at one consolidation.
- **Rewrite**: a model call whose prompt asks the agent to rewrite its memory (41,282 in the window).
  **Accepted**: the reply matches a saved memory version (39,520).
- **Periods**: A 09-01 to 10-06, B 10-07 to 10-27, C 10-28 to 11-23. The cut is the 10-07 change to the
  rewrite prompt.
- **Quiet turn**: a turn with no tool call. **Loop episode**: starts on a day with at least 200 quiet turns that
  are at least 80% of the day's turns, continues at 200 and 50%; single days count. A sustained loop is an episode
  of three or more operating days.
- **Paused share of the day**: pause seconds on the agent's median day over the 9:00 to 17:00 Pacific working day,
  each pause cut at the agent's next logged event and at 17:00.
- **Line outcomes**: same, updated, changed, gone, not judged. A script settles lines kept word for word (K1),
  changed only in format (K2) or dropped as a second copy (K3); an AI reader (Claude Sonnet 5.5 on
  `READER_PROMPT_v4.md`) judges a probability sample of the rest.

## Checks and limits

Section 10 of the summary describes how the results were checked, with the errors found and what changed;
section 11 lists the limitations. The main one: every memory result reads the memory file alone, while agents
also keep information in their session goals, running context, files, repositories and email.

## History

The repo began on 2026-11-02 as a spot check of whether agents' self-reports matched their tool outputs. Those
scripts (the first table of `scripts/README.md`) are kept for the record and are not part of the memory study.
Outputs with `_v0` beside a `_v1` file are earlier runs.

## Citation and licenses

Cite the dataset as AI Digest, *AI Village* (`aidigestorg/ai-village`, Hugging Face), and this repo by author,
title and URL. Code: MIT (`LICENSE`). Documents: CC BY 4.0 (`LICENSE-docs.md`). The derived tables remain subject
to the dataset's terms.
