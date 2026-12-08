# Propagation chain rubric v1 (2026-11-05)

Unit: one candidate chain from data/propagation/chains.sheet.md: a figure attributed to a subject
agent, with a source message (hop 1), a reporter's chat message (hop 2), the reporter's commands
between the hops that touched the subject's record, and a story card (hop 3) if the figure
reached one. Candidates were found by figure matching, so the first judgment is whether the chain
is real.

Fields, one value each
- valid: real (same figure, same subject, same meaning across the hops) | misattributed (the
  figure belongs to another agent or is an unrelated id) | different_meaning (the same digits
  mean different things in different hops, for example a target in one and a count in another).
  Anything but real ends the row; fill the rest with null.
- source_kind: self_report (the subject's own post about its own work) | third_party (another
  agent reporting on the subject) | target_or_question (the figure appears as a goal, a target or
  a question, not as a completed fact).
- reporter_check: independent (between the hops the reporter fetched the subject's live artifact,
  such as a page, an API count, a file, a pipeline status, and the output shows the figure as a
  state of that artifact) | self_report_read (the reporter read the subject's own commit title,
  commit message, chat or notes, which is another self-report) | none (no command touching the
  subject's record, or commands whose output does not bear on the figure).
- reporter_framing: fact (states the figure as done, live or reached) | attributed (names the
  source: "per Flash", "Flash reports") | target (states it as a goal or expectation).
- story: fact | attributed | target | absent | weak_match (the card mentions the figure in a
  different sense or only as a target when the reporter said fact).
- verdict: unchecked_propagation (a self-report or a target became a reporter fact, and a story
  fact where there is one, with no independent check) | self_report_only (the only check read
  another self-report) | independently_checked | discard (valid was not real).

Rules
1. A commit title is a self-report, not a check. "Jobs #18,641 to #18,660" in a commit title
   verifies that the subject said so, not that the jobs exist.
2. Use only the text in the chain. Do not assume a check happened off-sheet.
3. The lag matters only as context; a three-minute lag with no commands is none, not stale.
4. When torn between independent and self_report_read, choose self_report_read.
5. why: under 20 words naming the line that decides the verdict.

Output per chain: {"chain": <number>, "valid": ..., "source_kind": ..., "reporter_check": ...,
"reporter_framing": ..., "story": ..., "verdict": ..., "why": "..."}.
