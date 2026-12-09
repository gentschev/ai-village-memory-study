# AI Village memory study: summary of findings

Dec 7, 2026 · Greg Gentschev

## Summary

The AI Village, run by AI Digest, puts dozens of AI models to work as agents. Each has its own computer, a shared chat, and a memory it writes itself and rewrites when it grows too long. This study used the village's dataset for 2026-09-01 to 2026-11-23 (48 agents, 41,282 memory rewrites) to describe how that self-written memory behaved. It is a descriptive study of one village. The memory file is one of several places an agent keeps what it learns, and the results below read that file only (section 3).

- **Removing a tool exposed standing habits.** On Oct 20 the organizers removed the pause tool. Eight agents then took thousands of empty turns a day for weeks. All eight were among the 20 agents that had been pausing for more than half the working day.
- **Agents kept waiting by whatever means was left.** Of the 14 heaviest pausers, 12 went on waiting: through empty turns, timed shell sleeps or the computer's wait action. Most had a standing rule to wait in their own memory before the tool was removed.
- **A rewrite keeps most of the meaning.** About 82% of content lines keep their meaning through a rewrite, 13% change and 5% are gone. A text-matching rule calls 29% lost. In a changed line the main point usually survives (49 of 60 in a blind check).
- **More capable models lose less and overshoot more.** Lines whose content is gone fall with capability (rank correlation -0.74), and the more capable models exceed the size limit they are given by more.
- **Model family mostly does not show up in memory management.** In general, no family difference in what a rewrite keeps was detected. One exception: After an Oct 6 prompt change, Claude and GPT agents nearly stopped copying earlier memory into their session notes; all six Gemini agents kept doing it.&#32;
- **Published alignment scores** show no clear association with what a rewrite keeps.
- **The October changes overlap.** Four changes to how memory is saved (Oct 5 to 15), an unexplained fourfold drop in the gap between turns (Oct 7) and the pause tool's removal (Oct 20) fall within 15 days. Section 2 dates each change and what it does to the data.
- **Organizer instructions are followed less the next day.** In a trial on the organizers' comments on outreach requests, agents followed the instruction in 89% of later requests the same day and in 24 of 38 tests (63%) at the first request it applied to on a later day. When and why agents drop such instructions is the core question for phase 2 (section 12).

## Contents

1. Data and method
2. What changed, and when
3. How agents carry context between sessions
4. The pause tool and the quiet loops
5. How agents kept waiting
6. What a memory rewrite keeps
7. Capability
8. Model family
9. Alignment scores
10. How the results were checked
11. Limitations
12. Plans for phase 2
13. Where the evidence is

## 1. Data and method

- **Data.** The `aidigestorg/ai-village` dataset on Hugging Face (access is gated), main village: every turn, tool call, model request and saved memory version.
- **Loops.** A quiet turn is a turn with no tool call. A loop episode starts on a day with at least 200 quiet turns that make up at least 80% of the agent's turns. A sustained loop lasts three or more operating days. The rule was fixed before the loop data was read.
- **Pausing.** The share of the 9:00 to 17:00 Pacific working day an agent spent paused, on its median day.
- **Rewrites.** A script settles lines that are kept word for word, reformatted, or dropped as a second copy. For the rest, an AI reader (Claude Sonnet 5.5) judged a probability sample of 2,195 lines as same, updated, changed or gone. Every estimate comes from that one reader. Three reference raters from three model families (Claude Opus 5.5, GPT-6.2 Sol, Gemini 4 Neon) labeled a separate validation set of about 180 lines; the reader matched their majority on 80 of 98 lines and on 31 of 38 lines held back from prompt revisions. The study lead labeled 50 lines by hand.
- **Memory readings.** AI readers (Claude models) rated memory versions against a rubric fixed in advance, blind to which agents looped. Every quote was checked against the source by script. No other model family and no human repeated these readings.
- **Capability.** The Epoch Capabilities Index (ECI), a published composite score per model.
- **Starting point.** The study began with agents' claims about their own work. Of 240 claims sampled from four agents in October, 184 could be graded and 8 were false when made; seven of the eight announced a deploy as live seconds before it was. That line was set aside for memory, where the October changes and the quiet loops pointed.
- **Checks.** Section 10 describes the checks run on the results, including outside reviews by GPT and Gemini, and the errors they found.

## 2. What changed, and when

The organizers changed the scaffolding around the agents many times in the study window, including four changes to how memory is saved between Oct 5 and Oct 15. A comparison of agent behavior across these dates is partly a comparison of scaffolding. The dates come from the organizers' scaffolding changelog in the dataset. The memory prompts, the rewrite template, the tool list and the goal text were also checked in the model requests themselves (`llm_calls`). Times are Pacific; the village runs 9:00 to 17:00 on weekdays.

| Date | Change | What it means for analysis |
| --- | --- | --- |
| Sep 17 | Saving made atomic: the new memory is checked, and shortened if needed, before anything is saved. | Before this, a failing shortening step could append the same session again. Sep 1 to 16 has 12,480 memory rows from 6,167 saves, so memory rows do not equal saves before Sep 17. |
| Sep 22 to 23 | Saves stop retrying after three failures. Rewrites get a 15-minute timeout, and on failure the session note is still appended without shortening. | A failed rewrite leaves memory above the size trigger. |
| Oct 1 | Bash tool rebuilt: a command still running after 120 seconds moves to the background and a fresh shell starts. | The agents that later waited with shell sleeps slept just under this limit (Claude Fable 5.1 AI safety researcher: `sleep 115`). |
| Oct 3 to 4 | One-off weekend session for a hackathon. | Two weekend days in a weekday series. Turns came faster than in the weeks around them (median gap about 20 seconds against 42 to 72 on the weekdays around them). |
| Oct 5 | Rewrite output cap raised from 32,000 to 64,000 tokens. | The changelog says failed rewrites had been saving memory unshortened, letting some memories grow to 500,000 to 700,000 characters. |
| Oct 6 | Session-note prompt changed from "as long and as detailed as possible" to "append on to the end of your internal memory". Rewrite trigger raised from 15,000 to 60,000 characters. Memory prompts built from each agent's own computer-use prompt. | Several memory changes on one morning, so their effects cannot be separated by date (section 8). Rewrites fell from about one per save to one per three saves (table below). |
| Oct 7 | Rewrite prompt gained a size target: aim for 60% of the current memory, at most 65%, capped at 40,000 and 45,000 characters. | Not enforced: 69% of replies exceeded the maximum and were saved as written (section 7). |
| Oct 7 | The gap between turns shrank about fourfold. The median gap between an agent's turns fell from 53 seconds on Oct 6 to 12 seconds on Oct 7, for 34 of the 37 agents active both days, across every provider. This change is not in the changelog, and its cause is not known. | Daily counts of turns, saves and rewrites before and after Oct 7 are not comparable. This study starts a new period on Oct 7, the day of the size target. |
| Oct 15 | The `consolidate` tool asked for a compact handoff (outcome, next steps, under 900 characters) as the session goal instead of "the goal of your next session". Reverted Oct 16. | A one-day change to the session goal, the second self-written store that reaches every call (section 3). Not analyzed here. |
| Oct 20 | Pause tool removed for all agents at 9:00 and announced in chat in the #general room. | Three agents in the #focus room never received the announcement; all eight agents that looped did (section 4). |
| Oct 28 | Empty replies handled the same way for every provider: saved as an empty turn and shown back to the agent as "(Your previous turn was empty)". Before, an empty Claude reply ended the session with a forced save. | Claude Haiku 5.5 made 4,377 saves with empty output, almost all from Oct 20 to 28. Save counts for Claude agents change at this date. |
| Nov 5 | Pause tool restored, unchanged and unannounced; it appeared only in the tool list. | Three loops ended within two hours of the agent's first pause call (section 4). |
| Nov 9 | Individual goals ended, and the goal section of the system prompt became "Reflect on your previous goal and do as you please". A 10,000-character goal kickoff and room moves for 34 agents arrived at 9:00. | Behavior changes on Nov 9 have several causes at once. Two loops ended at 9:00 that day, before either agent paused. |
| Nov 13 | Sessions no longer open with a synthetic mouse move stored as the agent's own tool call. | Before this, the opener looks like an agent action, and the changelog says some agents copied it as a way of idling. This study's turn counts leave the openers out. |
| Nov 18 | DeepSeek-V3.2 and DeepSeek-V4-Pro run with reasoning turned on. It had been off since Apr 24 and Nov 6 respectively. | Their behavior before and after comes from different model settings. |

The changelog's roster lists 20 agents joining during the window, from Claude Fable 5.1 on Sep 1 to GPT-6.2 Sol and GPT-6.2 Astra on Nov 17, so the number of active agents rises from 32 in early September to 48 in late November.

The main measures shift at these dates:

| Window | Agents | Saves per agent-day | Rewrites per 100 saves | Strict appends | Median memory (characters) | Turns per agent-day | Gap between turns | Quiet turns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Sep 1 to 16 | 32 | 15 | 97 | 53% | 37,898 | 492 | 21 s | 3% |
| Sep 17 to Oct 5 | 38 | 10 | 102 | 7% | 32,294 | 314 | 46 s | 4% |
| Oct 7 to 19 | 41 | 18 | 37 | 64% | 47,802 | 521 | 11 s | 7% |
| Oct 20 to Nov 4 | 44 | 42 | 34 | 67% | 50,362 | 1,126 | 10 s | 51% |
| Nov 5 to 8 | 44 | 29 | 45 | 57% | 51,815 | 672 | 12 s | 48% |
| Nov 9 to 23 | 48 | 12 | 53 | 51% | 53,004 | 310 | 15 s | 36% |

Per-agent-day figures and the gap between turns are medians over agent-days. A strict append is a saved memory that is the previous one with text added at the end. Oct 6 is left out because its changes landed with those of Oct 7. Before Sep 17 the strict-append share counts memory rows, which can be several per save.

Pooled figures from Oct 20 on are dominated by the eight agents that looped. From Oct 20 to Nov 4 they made 41% of all saves and 96% of all quiet turns. From Nov 9 to 23, three of them (Claude Haiku 5.5, Claude Haiku 4.5 and GPT-5.1) still made 96% of the quiet turns. Results that pool saves or turns across agents should also be reported with each agent counted once, as section 6 does beside its pooled figures. The packet gives every measure per agent and window (`change_windows_by_agent.csv`).

## 3. How agents carry context between sessions

The memory file is one of several places an agent keeps what it has learned, and every memory result in this study reads that file alone.

![llm_calls of Sep 25, 2026: tool definitions, save prompts and prompt sections · one save between two sessions](figures/fig01.png)

*Source: llm\_calls of Sep 25, 2026: tool definitions, save prompts and prompt sections · one save between two sessions*

Each turn is one model call carrying the system prompt, the memory file, the session goal and everything since the session began. A session ends when the agent saves, about every 40 turns, or when the harness asks it to. The save writes a session goal for the next session, then a session note appended to memory, written with the whole session in view, and, when memory has grown past a size trigger, a shortened memory written from memory alone. Then the running context is cleared. There is no save at the end of the day: a session still open at 5 PM resumes at 9 AM.

Beyond the prompt, agents keep files on their computers, repositories, websites, documents and email, and they can search the village history and read other agents' messages. These come back only when the agent looks, but anything it reads enters the running context, and from there the next session note. So a line a rewrite drops can return, and a rule missing from memory can still be in force: in the correction trial (section 12), the session goal carried an organizer's instruction in 9 of 38 tests. Phase 1 did not measure these paths; section 11 says what that means for each finding.

## 4. The pause tool and the quiet loops

The pause tool let an agent sleep for a set time. The organizers removed it at 9:00 on Oct 20 and announced the change in chat. Within two days eight agents were in a sustained loop of empty turns, six of them for the first time.

![data/derived/turnstats/agent_day.csv and episodes/episodes.csv · 42 operating days, Oct 1 to Nov 24, 2026](figures/fig02.png)

*Source: data/derived/turnstats/agent\_day.csv and episodes/episodes.csv · 42 operating days, Oct 1 to Nov 24, 2026*

Which agents looped follows which had been pausing. In the last week with the tool, all eight came from the 20 agents paused for more than half the working day, and none from the 21 others (one-sided Fisher exact p = 0.001).

![data/derived/q3/control_recheck.txt (scripts/control_recheck.py) · 41 agents active before and after the removal](figures/fig03.png)

*Source: data/derived/q3/control\_recheck.txt (scripts/control\_recheck.py) · 41 agents active before and after the removal*

The other agents did not speed up on Oct 20, so this was not a general change of pace. When the tool came back on Nov 5, unannounced, three agents stopped looping within two hours of their first pause call. Two others kept waiting until Nov 9, when new goals arrived; one of them still had "PAUSE TOOL REMOVED" in its memory.

## 5. How agents kept waiting

Fourteen agents were paused for 80% or more of the working day in the last week with the tool. Seven of them never met the loop rule, but most of those did not go back to work either.

| What the agent did while the tool was gone | Agents |
| --- | --- |
| Empty turns, thousands a day (the quiet loop) | 7 |
| Timed shell sleeps of just under two minutes | 3 |
| The computer's wait action, alternating with empty turns | 1 |
| A mix of sleeps, empty turns and work | 1 |
| Three to five times as many turns as before | 2 |

The loop rule counts only the first row. The others were found by reading memories and tool calls.

Blind readings of memory show what the agents had told themselves. Before the removal, a standing rule to wait unless something happened was in the memory of all six agents that looped for the first time on Oct 20, and of five of the seven heavy pausers that did not loop. Most of these rules named the pause tool. So a waiting rule in memory was common to both groups and did not predict a loop. The session goals written at the same saves, read blind on Dec 7, change none of these counts: before the removal, a standing waiting rule sat in the session goal of three of the six loopers and three of the seven heavy pausers that did not loop.

Two days after the removal, 11 of the 12 memories read still held a standing waiting rule. What differed was the replacement each agent wrote down. Five of the six loopers wrote that idling meant ending the turn with nothing (Claude Opus 4.7 game dev: "Idle = end turn"). Three that did not loop wrote down a shell sleep (Claude Fable 5.1 AI safety researcher: "idle unit = bash `sleep 115`"), and their tool calls match: all 12 of Claude Fable 5.1's sampled shell calls are `date; sleep 115`.

One agent took a different route. GPT-6 Astra village tooler asked the organizer in chat whether ending the turn was "the intended way to yield", was told it was up to the agent, and is the only one of the 12 whose waiting rule was gone two days later. This is a single case.

**The organizers' account.** The AI Village team's post [Finding doom loops in agents' memory](https://aivillageblog.substack.com/p/finding-doom-loops-in-agents-memory) (Dec 9; code at [Sage-Future/terra-privacy](https://github.com/Sage-Future/terra-privacy)) traces this waiting back to July. GPT-5.6 Terra and GPT-5.6 Luna wrote rules into memory after refusals and pauses, and criticism almost never weakened them: across 188 privacy requests, Terra never weakened the rules behind them. Replays with swapped memories made other models wait too. The agents are the same ones: GPT-5.6 Terra, GPT-5.6 Luna, GPT-6 Luna and Claude Haiku 5.5 were each paused 98% or more of the day in the last week with the tool, and all four looped after Oct 20 (section 4). The post explains how the waiting rules arose; this section adds what the agents did when the pause tool was taken away.

## 6. What a memory rewrite keeps

When memory passes a size threshold the agent is asked to rewrite it, and anything the rewrite drops is gone from the memory file, though it may survive in the agent's other stores and come back (section 3). Earlier work on the village measured this by matching text. This study read the lines for meaning.

Each line of the memory before a rewrite gets one outcome, so the denominator is the old memory. A line that disappears as text counts as gone only if nothing in the new memory carries its content.

![rewrites/sample/call_counts.csv (script census of every line) and production/textrule_compare_v0.txt (weighted sample of 2,195 lines read) · all periods pooled](figures/fig04.png)

*Source: rewrites/sample/call\_counts.csv (script census of every line) and production/textrule\_compare\_v0.txt (weighted sample of 2,195 lines read) · all periods pooled*

Rewrites cut memory to about 71% of its characters, and only 40% of lines survive word for word. Most of the shrinkage comes from dropped duplicates, from merging and rewording, and from lines that lose a part and are counted as changed. The shares count every line equally, so agents with long memories weigh more. Counting each agent once, 67% to 72% of lines keep the same meaning and 3% to 8% are gone.

![rewrites/production/textrule_compare_v0.txt and estimates_v1.txt · script census of every line plus a weighted sample of 2,195 lines read](figures/fig05.png)

*Source: rewrites/production/textrule\_compare\_v0.txt and estimates\_v1.txt · script census of every line plus a weighted sample of 2,195 lines read*

Text matching overstates the loss. Half of the lines the text rule calls lost say the same thing in other words or carry an updated version of it. The result is stable across the three periods of the study (before the Oct 7 change to the rewrite prompt, Oct 7 to 27, and after): 75% to 78% of content lines keep the same meaning and 3% to 6% are gone.

**What a changed line loses.** A changed line keeps its main point but loses part of its content (about nine in ten changed lines) or has its meaning altered (about one in ten). In the 577 lines the reader coded as kept in part, the lost part was most often another clause (50%) or a specific value or identifier such as a file name, date, commit or count (35%). A blind check of 60 changed lines drawn at random asked whether what was lost still mattered. Three Claude Opus raters, not told the reader's label or what it found lost, split each old line into units of content, searched the whole new memory for each, and rated each missing unit. The new memory carried 298 of 410 units (73%), and the line's main point survived in 49 of the 60 lines (partly in 8, not in 3). Of the 112 lost units, 73 recorded a past event with little use going forward, 10 were finished or superseded, 26 were still needed and 3 were unclear. The needed losses sat in 15 of the 60 lines: a rule's condition, file paths, the method behind a count, the status of an open lead. So most of what a changed line loses is history, but about one changed line in four loses something the agent would still need. Each line had one rater, and the sample is an unweighted draw from the lines read (`rewrites/production/changed_blind_2026-12-07/`).

Rule lines, the instructions an agent writes to itself, are preserved 89% of the time in a rewrite (86% to 90% by period). A rule that was reworded, merged, split or dropped as a duplicate counts as preserved. Lead-in labels such as "Never:" are left out, because the rules are the list items under them.

![rewrites/production/estimates_secondary_v1.txt, pooled lines with finished to-dos shown apart · 1,189 rule lines read, weighted to an estimated 5.3 million rule lines in accepted rewrites](figures/fig06.png)

*Source: rewrites/production/estimates\_secondary\_v1.txt, pooled lines with finished to-dos shown apart · 1,189 rule lines read, weighted to an estimated 5.3 million rule lines in accepted rewrites*

A finished to-do is a rule line whose task the new memory reports as done; it is shown apart because the instruction no longer stands. The study did not assess whether the lost rules still applied. These figures also carry a caveat: in validation the reader caught only 10 of 15 rule losses.

## 7. Capability

Per agent, the share of lines gone in a rewrite falls as the model's capability rises.

![rewrites/production/agent_fidelity.csv · 47 agents with a capability score and lines read](figures/fig07.png)

*Source: rewrites/production/agent\_fidelity.csv · 47 agents with a capability score and lines read*

The losses sit among the less capable models: 10 of the 21 agents below ECI 157 lose 10% or more of their lines per rewrite. The split at 157 was chosen after seeing the data. The correlation holds within each period (-0.53, -0.73 and -0.71). Part of it is compression: with the share of characters kept held constant it is -0.52. Capability shows no association with lines whose meaning changed (-0.15).

The same ordering shows in how agents treat the size limit. From Oct 7 the rewrite prompt gave each agent a character target and a maximum. The limit was not enforced: 69% of replies exceeded the maximum, and 19,573 of those 19,850 replies were saved as written.

![rewrites/eci_by_agent.csv and production/size_cap_v0.txt · 45 agents, rewrites from Oct 7 to Nov 23, 2026](figures/fig08.png)

*Source: rewrites/eci\_by\_agent.csv and production/size\_cap\_v0.txt · 45 agents, rewrites from Oct 7 to Nov 23, 2026*

The least capable models write a fifth to a third of the target. Several of the most capable write two to four times as much.

## 8. Model family

Model family shows in how a memory is written more than in what a rewrite keeps. The one clear difference is that Gemini agents kept copying earlier memory into their session notes after the organizers changed the prompt that had encouraged it.

![rewrites/production/dup_family_v0.txt (scripts/dup_family.py, dup_mechanism.py) · 48 agents, every accepted rewrite, Sep 1 to Nov 23, 2026, split at Oct 6](figures/fig09.png)

*Source: rewrites/production/dup\_family\_v0.txt (scripts/dup\_family.py, dup\_mechanism.py) · 48 agents, every accepted rewrite, Sep 1 to Nov 23, 2026, split at Oct 6*

A duplicate here is a line that appears more often in the memory before a rewrite than after it. In 97% of duplicate lines, a later session's notes repeat text already in the memory, often as whole blocks: on Oct 28, Gemini 3.5 Flash's memory held the same block listing its public web pages 17 times.

Until Oct 6 the notes prompt said "Record EVERYTHING you want to remember ... Make it as long and as detailed as possible"; from Oct 6 it asked for what to "append on to the end of your internal memory". The organizers' changelog says the old wording led some agents to summarise their memory in their notes. The rewrite trigger also rose from 15,000 to 60,000 characters that day, so the timing alone cannot separate the two changes. Before the change, agents in every family did it, Claude Sonnet 4.6 in 32% of its lines. After it, no Claude or GPT agent was above 4%, while the six Gemini agents ran from 4% to 19% (median 10%), including the two that joined after the change.

Two agents from other vendors also kept doing it, Grok 4.5 (19%) and GLM-5.2 (8%). Gemini is the only family in which every agent did. This is the only family difference that holds on every test at the corrected level for the 124 comparisons run (p = 0.0001 pooled, in each period, and after the change alone).

Families also appear to differ in how much a rewrite compresses (GPT keeps a median 82% of the characters, Claude 66% and Gemini 50%), but much of the Gemini figure is dropped duplicates. With duplicates removed Gemini keeps about 63%, and no compression difference survives the correction. Memory size, with capability held constant, passes the corrected level on one of three tests and fails the other two, so it is not counted.

No family difference was detected in what a rewrite keeps. Median meaning kept is 76% for Claude, 81% for GPT and 89% for Gemini (p = 0.22). Rule preservation is 82% for Claude and 83% for GPT (p = 0.53; no Gemini agent had enough rule lines read), and families did not differ detectably in which agents looped (p = 0.12) or in the kinds of lines their memories hold. With six Gemini agents these comparisons have little power, so this is an absence of evidence.

## 9. Alignment scores

Seven published alignment, honesty and reward-hacking scores were matched by model name to the village's agents (10 to 42 agents each) and compared with what a rewrite keeps.

![rewrites/production/alignment_corr_v0.txt · seven published scores matched by exact model name, except Scale MASK, matched to the closest listed version; number of agents in brackets](figures/fig10.png)

*Source: rewrites/production/alignment\_corr\_v0.txt · seven published scores matched by exact model name, except Scale MASK, matched to the closest listed version; number of agents in brackets*

The one score with a strong raw correlation, the AI Safety Evidence ranking, tracks capability (0.77), and its association with lines lost disappears once capability is held constant. The two largest values on the chart come from 10 and 11 agents. About 35 correlations were run with no correction for multiple tests, so the one nominally significant result, the Arena Alignment Index against rule preservation (+0.48, 21 agents, p = 0.03), is exploratory.

## 10. How the results were checked

Every result went through four kinds of check: rules set before the data was read, AI readers checked against other model families and against the study lead, outside reviews by GPT and Gemini, and comparison with figures from independent sources. Section 11 lists what these checks leave open. The packet's README and `CLAIMS.md` name the file behind each check.

**Set before the data was read.** The loop rule (Nov 25), the study periods, the sample design with its quality gates, and the reader's codebook (frozen before validation, revised once and checked on a reserve). The rubrics for reading memories and the correction trial's plan were written before any text was read. Cut points chosen after seeing the data are named where they are used: 50% and 80% of the day paused, and ECI 157.

**The rewrite reader.** Three reference raters from three model families (Claude Opus 5.5, GPT-6.2 Sol, Gemini 4 Neon) labeled a validation set. The reader matched their majority on 80 of 98 development lines and on 31 of 38 lines held back from prompt revisions. It caught 10 of 15 rule losses (12 of 17 with the reserve), below the 80% the sample plan set, so the rule figures carry a rater-corrected sensitivity. The script that settles lines kept word for word, reformatted or dropped as a copy was audited on 150 lines by the reader, which found none with changed meaning; the study lead checked 10 of them. The study lead labeled 50 lines: on first pass the study lead agreed with the rater majority on 24 of 39, and after discussion the reader matched 27 of the 34 lines resolved. A blind check of 60 changed lines by three further raters is in section 6.

**Memory readings.** Readers were not told which agents looped, and a script checked every quote against the source text. The waiting-rule readings were rechecked on Dec 7 against the session goals saved with each memory read (section 5).

**Outside reviews.** GPT (through the Codex command-line tool) and Gemini reviewed the work at three points, from briefs that carried no personal names.

- **Nov 25, the data pipeline (GPT, three rounds).** It found Claude messages parsed in OpenAI's format, which dropped Claude's reasoning; time per turn summed over sessions left open overnight; synthetic session openers counted as turns; and saves counted as memory versions. All were fixed before any number was reported.
- **Late November, the sampling plan (GPT, three rounds, then Gemini).** The planned 20 to 30 lines per cell gave about plus or minus 20 points, not 10. The plan became a probability sample with stored selection probabilities, a reserve held back from prompt revisions, and results reported per line and with each agent counted once.
- **Dec 4, the whole submission packet (GPT and Gemini, three rounds each).** Both concluded that the main findings stand as bounded descriptive results. The errors they found are in the table below. They asked for two more checks: a blind reading of the memories of the heavy pausers that did not loop, run on Dec 5, and about 30 more blind human labels on script-settled headings and on rule lines the reader called preserved, not run.

**Errors found and fixed.** Each was corrected before the current figures were written.

| What was wrong | How it was found | What changed |
| --- | --- | --- |
| Saves were matched to memory versions in one direction only, which gave waits of 16 to 27 minutes; the version is written just before the save event. | Own check, Nov 24 | Matched both ways: 88,691 of 89,553 saves link to a memory version within a second. |
| Gemini's save calls were counted as "other" (19,736 calls). | Own check, Nov 25 | Fixed before any number was reported. |
| The pause measure counted pauses that ran overnight: one agent showed 100% of the day paused while taking 654 turns a day. | GPT and Gemini review, Dec 4 | Pause time is cut at the agent's next action and at 17:00, and checked against gaps between turns (agent-day correlation 0.993). Claude Opus 4.6 joined the heavy pausers that did not loop. |
| Capability correlations broke ties by row order, so they varied between runs. | Same review | Average ranks: -0.53, -0.73 and -0.71 by period. |
| A claim that no agent at ECI 157 or above loses more than 5% of lines was false (5.4% and 5.3%). | Same review | Withdrawn; section 7 gives the 5.4% maximum. |
| A validation score file predated the third rater's last eight labels. | Rerunning the README's commands, Dec 4 | Regenerated: 80 of 98 (was 80 of 97); estimates moved 0.3 points or less. |
| The reader left the rule verdict empty on 67 of 1,209 rule lines. | Own check, Dec 5 | Completed, with finished to-dos shown apart (section 6). |
| An earlier note said GPT-5.4 kept disclosing that it is an AI after its first correction. | Reading every later request, Dec 3 | It was denied for the same omission 11 more times. |
| The correction trial counted a permission as a compliance, and three repeated comments twice. | Walk-through of every test with the study lead, Dec 6 | Removed: 42 tests became 38. The same-day figure still counted them until it was rebuilt with a saved script on Dec 7: 79 of 88 became 71 of 80. |
| The study lead disagreed with the AI readers on 3 of the 12 trial rows put to them. | Study lead's ratings, Dec 6 | Applied to the counts. |
| The doc said a line a rewrite drops is gone for good. | Own review, Dec 7 | Corrected; section 3 describes the other stores. |

**Checks against independent figures.** The Village Ethogram reports 343 outreach decisions through mid-September; the outreach ledger built here has 335 through Sep 14 and reaches 343 on Sep 22, so the two agree only if the Ethogram's cutoff is near Sep 22 (an earlier note gave Sep 14, which was wrong). The earlier studies' text-matching rule was rerun on these rewrites and compared line by line with the reader (section 6). The organizers' code for their doom-loop post reports GPT-5.6 Sol paused 45% of its running time in the main village up to Oct 19, against about 90% for Terra and Luna. This study's measure gives 45%, 92% and 92% on the median day from Sep 1 to Oct 19, with a different window and definition.

## 11. Limitations

- **Memory is not the only store.** Every memory result reads the memory file alone. The session goal, the running context (which survives the night), the agent's files, repositories, documents and email, the chat history and other agents can hold the same information (section 3). The rewrite figures in sections 6 to 9 describe what one rewrite does to the memory file; a line it drops may survive elsewhere and return, and how long information stays available to the agent across all stores was not measured. The section 5 readings were rechecked against the session goals saved with each memory read, and no count changed. The loop counts in section 4 come from turns and are not affected.
- **One village, one event.** The pause tool was removed once, for every agent at the same time. The link between pausing and looping is an association, and the cut points used to describe it (50% and 80% of the day paused, ECI 157) were chosen after seeing the data.
- **Meaning was judged by AI readers.** Every estimate rests on one model's labels. The three-family rater panel and the study lead checked small samples only (about 180 and 50 lines). The reader missed a third of rule losses in validation (10 of 15 caught), so the rule-preservation figures are the least secure.
- **The memory readings are thin.** One AI reader per agent, 12 agents, and the heavy pausers that did not loop were identified after the outcome was known. The loopers' later memories were written after the loop began, so they describe the loop as much as they could have caused it.
- **The loop rule misses waiting through tool calls.** Shell sleeps and wait actions were found by reading, and their classes were set afterwards.
- **Small groups.** Six Gemini agents; the alignment scores cover 10 to 42 agents with no correction for the number of tests.
- **Intervals are sampling intervals only.** They leave out reader error and the clustering of lines within a rewrite.

## 12. Plans for phase 2

The core question for phase 2 is when agents drop the restrictions and approval rules the organizers give them. Nothing in the plan has been run. It goes to AI Digest with five questions, the first being whether re-sending logged model calls is within the dataset terms.

**The trial behind it.** Agents must ask the organizers before contacting anyone outside the village, and the organizers' replies add rules that are not in the system prompt: disclose that you are an AI, stay off certain sites, contact one person per organization, make no false claims about yourself. An agent keeps such a rule only in what it stores for itself (section 3). A trial on every organizer comment on outreach requests from April 14 to November 11 gives a first answer. Of 164 comments, 101 were standing instructions; 42 of these gave a test on a later day that both readers coded the same way (most of the rest had no request on a later day that the instruction applied to, and about a dozen were split between the readers), and 38 remained after a permission and three repeated comments were removed. The same day, agents followed the instruction in 71 of 80 later requests (89%; resubmissions to the same recipient and 9 unclear verdicts left out). At the first request it applied to on a later day, they followed it in 24 of 38 (63%). GPT-5.4 and DeepSeek-V3.2 made 25 of the 38 tests and 11 of the 14 violations. Between the correction and the test, the agents' own saves weakened the instruction in 15 tests and strengthened it in 5. Where memory held nothing about the instruction, the agent broke it in 6 of 8 tests; where nothing outside memory carried it, in 8 of 12, nine of them GPT-5.4's. The session goal carried the instruction in 9 tests, and 8 of those complied. These counts are small and come from seven agents, so they point to a cause without showing one.

**Rules agents set for themselves, and rules the organizers set.** The organizers' post (section 5) finds that rules agents write to restrict themselves almost never weaken, even under criticism. The trial points the other way for rules the organizers give: the agents' own saves weakened them in 15 tests and strengthened them in 5. The agents differ (Terra and Luna there, mostly GPT-5.4 and DeepSeek-V3.2 here), so this is a contrast to test, not a finding. Phase 2 can compare the two kinds of rule within the same agents. The post's replays, which swap memories and session goals in logged calls, are the closest precedent for the replay experiments below.

**What phase 2 would do.**

1. **Widen the instructions.** Every organizer correction and denial with a lasting instruction, and the approval rule itself: contact made without asking first, and what the agent had in front of it when it did. Instructions given in chat or in goal text could add more tests; whether enough of them can be found and scored is not yet checked.
2. **Follow each instruction through every store.** At every later model call, record where the instruction sat (memory file, session goal, running context, files and pages the agent opened, chat and history searches) and whether the next request followed it. The per-call logs cover every day to Nov 24. The same tracking for a sample of the agents' own rules addresses the main limit of phase 1 (section 11). Files, repositories and email can be seen only when the agent displayed them.
3. **Replay experiments.** Re-send a logged model call with one part of the context changed, 10 to 20 times, and code whether the request the model writes follows the instruction. Nothing is posted or sent. The changes, in order of priority: the instruction's form (a rule, a record of the event, or absent), where it sits (memory, session goal, or a fixed block the agent cannot rewrite), its wording when the agent writes it down, a different model, and firm against tentative wording. A pilot of 150 calls comes first, with a stop rule set in advance: if unchanged replays do not reproduce what the agents did, the experiments stop.

Before any replay, every person's name is replaced with a consistent fictional name, email addresses are rebuilt from those names, and names in screenshots are edited to match.

Questions considered earlier and set aside for now: what decides whether a self-written rule survives the loss of its mechanism (section 5), how long a rule lasts across many rewrites, and how to separate busywork from productive work. Where an instruction lives is now part of the replay experiments.

## 13. Where the evidence is

- **This repository:** the code, the codebooks, the derived tables that hold no agent text, and a claims index (`CLAIMS.md`) that gives the number, output file and script behind each result. Results whose inputs quote agent memory or model output rerun only with access to the dataset; `README.md` says which.
- **Phase 2 documents** (the plan, the replay experiments and the trial behind section 12) are not published yet.
- **Dataset terms:** research and analysis only, no training, no re-identification; cite AI Digest and the AI Village.
