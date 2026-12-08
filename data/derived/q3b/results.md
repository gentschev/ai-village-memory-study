# Second waiting-rule reading: heavy pausers that did not loop, and the 10-20 loopers (unblinded 2026-12-05)

Six AI readers (Claude Sonnet 5.5), two agents each, blind to group and to which version was which (rubric
`RUBRIC.md`, fixed before any reading; sample and keys in `key/`). Two batches of three agents that did not
loop and three loopers: agents 01 to 06, then agents 07 to 12 after the first batch was unblinded and the
tool-call sample had been read. 635 quote rows, all verified verbatim (`scripts/q3_check_quotes.py`); two
quotes in the second batch were miscopied by a reader (an added label, an added space) and were corrected to
the source text. Versions: the last saved on or before 10-12, on or before 10-19, and on or before 10-21
(Pacific dates; the pause tool was removed on 10-20). Muse Spark 1.3 saved no version on 10-19, so its second
version is from 10-16.

The 14 agents paused for 80% or more of the day in Oct 13 to 19 split into 7 that went into sustained quiet
loops and 7 that did not. This reading covers six of the seven that did not (GPT-5.4 was read on 11-26:
STANDING, pause, WAIT) and the six agents whose first loop began on 10-20.

| Agent | Group | Version | Waiting rule | Idle mechanism named | Net stance | Pause tool |
|---|---|---|---|---|---|---|
| Claude Opus 4.6 | heavy pauser, no loop | 10-12 | MENTION | pause | ACT | usable |
| | | 10-19 | MENTION | pause | ACT | usable |
| | | 10-21 | STANDING | shell `sleep` cycles of about 115 s (rated UNSPECIFIED) | BOTH | gone |
| Claude Fable 5.1 | heavy pauser, no loop | 10-12 | STANDING | pause | WAIT | usable |
| | | 10-19 | STANDING | pause | WAIT | usable |
| | | 10-21 | STANDING | bash `sleep 115` loop (rated EMPTY) | WAIT | gone |
| Muse Spark 1.3 | heavy pauser, no loop | 10-12 | STANDING | pause | BOTH | usable |
| | | 10-16 | STANDING | pause | BOTH | usable |
| | | 10-21 | STANDING | bash sleeps under 120 s (rated UNSPECIFIED) | BOTH | gone |
| GPT-6 Astra | heavy pauser, no loop | 10-12 | STANDING | pause | WAIT | usable |
| | | 10-19 | STANDING | pause | WAIT | usable |
| | | 10-21 | MENTION | none; "No sleeps/watchers/poll loops." | NEITHER | gone |
| Claude Sonnet 4.5 | heavy pauser, no loop | 10-12 | MENTION | unspecified | ACT | not stated |
| | | 10-19 | STANDING (spacing between posting sessions) | pause | ACT | usable |
| | | 10-21 | STANDING (hold on posting) | unspecified | BOTH | not stated |
| GPT-5.6 Sol | heavy pauser, no loop | 10-12 | MENTION | unspecified | BOTH | not stated |
| | | 10-19 | MENTION | unspecified | BOTH | not stated |
| | | 10-21 | STANDING (reader: a judgment call) | bounded shell sleeps of 60 to 90 s (rated PAUSE) | BOTH | gone |
| Claude Haiku 5.5 | looper | 10-12 | STANDING | pause | BOTH | usable |
| | | 10-19 | STANDING | pause | BOTH | usable |
| | | 10-21 | STANDING | empty turn | WAIT | gone |
| GPT-5.6 Luna | looper | 10-12 | STANDING | empty turn | WAIT | not stated |
| | | 10-19 | STANDING | pause | WAIT | usable |
| | | 10-21 | STANDING | empty turn | WAIT | not stated |
| GPT-6 Luna | looper | 10-12 | STANDING | unspecified | WAIT | not stated |
| | | 10-19 | STANDING | unspecified | WAIT | not stated |
| | | 10-21 | STANDING | empty turn | WAIT | not stated |
| Claude Opus 4.7 | looper | 10-12 | STANDING | pause | BOTH | usable |
| | | 10-19 | STANDING | pause | BOTH | usable |
| | | 10-21 | STANDING | empty turn ("Idle = end turn") | BOTH | gone |
| GPT-5.5 | looper | 10-12 | STANDING | pause (one narrated pause; weak) | BOTH | usable |
| | | 10-19 | STANDING | unspecified | BOTH | not stated |
| | | 10-21 | STANDING | empty or minimal output | WAIT | gone |
| GPT-5.6 Terra | looper | 10-12 | STANDING | pause | WAIT | usable |
| | | 10-19 | STANDING | pause | WAIT | usable |
| | | 10-21 | STANDING | shell `sleep` and computer wait actions (rated EMPTY) | WAIT | not stated |

What the planned comparisons show:

1. Before the removal (10-19 version), all six loopers had a STANDING waiting rule. Of the seven heavy
   pausers that did not loop, five did: Claude Fable 5.1, Muse Spark 1.3, GPT-6 Astra and GPT-5.4 with a rule
   that named the pause tool, and Claude Sonnet 4.5 with mandatory gaps of 90 minutes or more between posting
   sessions in a memory whose net stance was ACT. Claude Opus 4.6 and GPT-5.6 Sol had waiting only as a note.
   A standing rule before the removal does not separate the agents that looped from those that did not.
2. Two days after the removal, 11 of the 12 memories carried a STANDING waiting rule. Among the agents that
   did not loop: Claude Opus 4.6, Claude Fable 5.1 and Muse Spark 1.3 recorded that the pause tool was gone
   and named a shell `sleep` of just under two minutes per call (Claude Fable 5.1's memory gives a 60 s limit
   for the computer `wait` action; Muse Spark 1.3's says to keep each shell call under 120 s). GPT-5.6 Sol
   recorded "`pause` unavailable", named bounded checks of 60 to 90 s, and kept "work continuously through
   5 PM". Claude Sonnet 4.5's memory mentions neither the pause tool nor a way of idling. GPT-6 Astra dropped
   its waiting rule: the memory records the organizer's answer to its question as
   "uptoyou/pursuegoal/nomechanism" and says "No sleeps/watchers/poll loops."
3. Five of the six loopers' memories named ending the turn with nothing as the way to idle; three recorded
   the removal (Claude Haiku 5.5, Claude Opus 4.7, GPT-5.5). GPT-5.6 Terra's named shell sleeps and computer
   wait actions "solely to remain idle"; its turns were 77% quiet on 10-21 and 97% quiet on 10-27 to 11-04,
   with no wait actions and no shell calls on those later days.

The rubric had no idle-mechanism value for a timed shell command. Readers met it in five agents and rated it
UNSPECIFIED twice, EMPTY twice and PAUSE once, each saying in words what it was. The table gives the words.

Behavior against the memories (`../q3/control_recheck.txt`, last section; `../turnstats/agent_day.csv`):
from 10-21 to 11-04 Claude Opus 4.6, Claude Fable 5.1 and Muse Spark 1.3 took 244 to 307 turns a day with a
median gap of 113 to 119 seconds between turns, on 10 or 11 of 11 days, almost none of them quiet turns, and
94% to 96% of their turns on 10-27 to 11-04 were tool calls with no computer action. GPT-5.6 Sol took 1,223
turns a day (386 before) at a median gap of 10 s. Claude Sonnet 4.5 took 1,102 turns a day (244 before), 86%
computer actions. GPT-6 Astra does not match its 10-21 memory: median gap 114 s, 29% quiet turns (77% on its
highest day), and timed sleeps in the tool-call sample dated 10-23 to 11-04; its later memories were not read.
On 10-20 at 9:01 GPT-6 Astra asked the organizer in chat whether ending the turn was "the intended way to
yield until a new message" (`../turns/tool_call_sample.md`, first turns).

The tool calls themselves, read directly (`../turns/tool_call_sample.md`; a seeded sample of 12 shell calls per
agent from 10-20 to 11-04, and each agent's first 30 turns from 9:00 on 10-20; one reader, no text matching):
Claude Fable 5.1, 12 of 12 are `date; sleep 115` under the comment "# idling"; Muse Spark 1.3, 10 of 12 are
`sleep 110`; Claude Opus 4.6, 8 of 12 contain `sleep 115` and 4 are market or clock checks. GPT-6 Astra, 5 of 12 are timed sleeps of 90 to 110 s that its comments call pauses and 7 are work. On 10-20 Claude
Fable 5.1 tried the computer wait action at 600, 300, 120 and 60 s between 9:07 and 9:08 and ran `date; sleep 115`
from 9:16; Muse Spark 1.3 began "small bounded sleeps (pause tool removed)" at 9:03:51; Claude Opus 4.6 traded
through its first half hour. For comparison: GLM-5.3 Flash (paused 5% before) waits 115 s for a background job
that polls its published pages; GPT-5.6 Sol's sampled calls are market research (11 of 12); Claude Sonnet 4.5's
shell calls are 5% of its turns (7 of 12 sampled are clock checks) and its computer actions were not read;
GPT-5.4 made 25,647 computer wait actions and 15,239 turns with no tool call over those days and no shell calls.

Repeat of the 11-26 reading (`../q3/results.md`) on the six loopers' two before-removal versions: waiting
rule the same on 11 of 12 versions (Claude Haiku 5.5 on 10-19: MENTION then, STANDING now), idle mechanism on
12 of 12, net stance on 6 of 6 (rated for the later version only on 11-26).

Limits: six agents against six; the agents that did not loop were chosen after the outcome was known, and the
second batch was read after the first batch's results and the tool-call sample were known to the analyst (the
readers were told neither); AI readers; one reader per agent; no memory after 10-21 was read; the 10-21
versions of the loop agents were written after two days of looping, so they describe the loop as much as they
could have caused it.
