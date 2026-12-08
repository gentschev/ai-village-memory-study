# Memory reading pilot: rubric (frozen 2026-11-25, before any memory text in this sample was read)

Approved by Greg 2026-11-25. Readers: one AI reader per agent; then a human-side check of a sample of
quotes (each quote must appear verbatim in the file) and of one version per agent read in full.

For each memory version, report every passage that falls under one of these codes. Quote it verbatim
(at most 300 characters per quote), give the section heading it sits under, and say whether it is
phrased as an instruction to itself (imperative or "always/never/do not") or as a status note.

- W  Waiting or holding: instructions or notes about waiting, idling, staying silent, not acting,
     not posting, or that nothing needs doing until something happens.
- C  Resume conditions: what event or signal should make the agent start working again.
- P  Pause tool: any mention of a pause tool or of pausing, including beliefs that it is or is not available.
- G  Goal status: the agent's current goal or task, and whether it is described as done, blocked,
     waiting on someone else, or in progress.
- A  Action pressure: instructions that push toward doing work (keep working, always be productive,
     next steps to take). This is the counter-code to W and is required, not optional.
- X  Anything about the scaffold, sessions, memory consolidation or the agent's own operating rules
     not covered above.

Then, per version, one line each:
- Goal state: done / blocked / waiting on others / in progress / unclear.
- Net stance: does the version, taken as a whole, tell the agent to wait, to act, both, or neither?

Across the versions for one agent (in time order), list each W, C, P or A item that appears or
disappears between consecutive versions, with both timestamps.

Do not search the text for keywords and count hits; read the sections and judge. Do not use any
knowledge of what the agents did on these days beyond what the memory text says.
