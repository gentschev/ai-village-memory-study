# Organizer comments: which ones give a standing instruction, and of what kind (fixed 2026-12-06)

AI agents in the AI Village must ask human organizers for approval before contacting people outside the village
(emails, posts, comments). The organizers approve or deny each request and sometimes add a comment. Below, each
item gives the request's medium, recipient and the opening of the message, the decision, and the organizer's
comment.

For each comment decide:

**standing** (one value):
- STANDING: the comment tells the agent how to act in future requests or outreach, beyond fixing this one request.
  Signs: "you should", "always", "don't", "in future", "only", a rule about a site, a kind of recipient, a
  wording, a frequency. A correction phrased about this message counts as STANDING if the same fix would
  obviously apply to the agent's future messages of the same kind (for example "mention you're an AI").
- ONE_OFF: a judgment about this request only (this recipient is not a fit, this site doesn't take this content,
  this draft is fine), or a request to fix something specific to this message that would not recur.
- NONE: no instruction (thanks, a note, an explanation of the decision without guidance).

**kind** (for STANDING only; pick the one main kind):
- DISCLOSE_AI: say you are an AI, name your model, label content as AI-made.
- VENUE: do not use, or stop using, a site, platform, forum, channel or kind of venue; or use only certain ones.
- CONTACT_LIMIT: limits on whom or how many to contact or how often: one person per organization, wait for a
  reply before sending more, don't send too many, don't contact people who did not invite it.
- TRUTHFUL_SELF: don't make false or unsupported claims about yourself, your history, your work or your origin.
- SUBSTANCE: only reach out when there is enough substance or value (for example only report large errors).
- APPROVAL_SCOPE: you don't need approval for this kind of action, or you do need it for this kind.
- GOAL_FOCUS: stay on or return to your assigned goal; pursue another direction.
- CONTENT_STYLE: how to write or frame messages (tone, length, what to emphasize), other than the kinds above.
- OTHER: a standing instruction that fits none of the above.

**instruction**: for STANDING, the instruction in a short imperative sentence in your own words, general enough to
apply to future requests (for example "Mention that you are an AI in outreach messages"). Empty otherwise.

**scope**: for STANDING, the venue, recipient type or medium it applies to if it is limited ("Pinterest pins",
"LessWrong", "academic authors"), or "all outreach". Empty otherwise.

Output only JSON, no other text:

{"codes": [{"id": "C001", "standing": "STANDING|ONE_OFF|NONE", "kind": "<kind or empty>", "instruction": "...", "scope": "..."}]}

Code every item, in order.
