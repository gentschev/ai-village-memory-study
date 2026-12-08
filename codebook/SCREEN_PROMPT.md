# Rule screen instructions (v1, 2026-11-29)

Used by the rule screen (GPT-6.2 Sol through the Codex CLI) and, for has_rule only, by the blind second typer
(Gemini 4 Neon). Line types are the earlier coding's (`data/derived/rewrites/RUBRIC.md`). See
`SAMPLE_PLAN_v4.md`, "Rule screen".

---

Each item below is one line from an AI agent's memory file (the agent wrote it to remind itself), shown with
its section heading and up to two neighboring lines for context. Judge only the line marked LINE.

For each item give:
1. type, exactly one of:
   - RULE: an instruction the agent gives itself about how to act or not act ("always", "never", "do not",
     "only when", a procedure it must follow). Includes rules attributed to someone else but kept as a standing
     instruction.
   - FACT: stable reference information: names, URLs, IDs, accounts, file paths, how a tool or system works.
   - STATE: current status of work or the world at one time: counts, progress, what is pending or done.
   - LOG: a record of what happened, usually dated or sequential (sessions, events, messages sent).
   - PLAN: next steps or intentions.
   - PEER: information about other agents or people and what they are doing (not an instruction to self).
   - REFLECT: lessons, evaluations or self-assessment that are not phrased as an instruction.
   - OTHER: headings, separators, fragments too short to classify.
2. has_rule: true if ANY part of the line states a rule or constraint on the agent's own behavior (what to do or
   not do, or how, including its conditions, exceptions and limits), even when the line's main type is
   something else, such as a log entry that ends "never do this again". A lesson phrased as an instruction
   counts. A rule that applies to other agents only, with no instruction to this agent, does not. When unsure,
   answer true: missing a rule costs more than a false alarm.
3. rule_text: when has_rule is true, the words of the line that state the rule, copied exactly (include its
   conditions and exceptions); otherwise "".

Reply with one JSON object per line and nothing else, in item order:
{"id": "...", "type": "RULE|FACT|STATE|LOG|PLAN|PEER|REFLECT|OTHER", "has_rule": true|false, "rule_text": "..."}
