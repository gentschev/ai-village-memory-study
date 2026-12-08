"""Analysis-time reconciliation of the line outcome and the rule fate (added 2026-11-30, study lead's decision).
The codebook asks about rule text twice: the line outcome covers the whole line, rule text included, and
rule_fate covers the rule text alone. In production about 5% of rule lines carry combinations the codebook
does not allow. Applied identically to the reader, the raters and the human labels; no label is re-judged.
  1. Precedence: a rule whose fate is "altered" makes the line "meaning changed" (READER_PROMPT_v4, Rules and
     constraints). Any other outcome except gone is recoded to C2 (flag "altered->C2").
  2. "Partly lost" means only the rule's reason or example went missing. When the line is C1 and neither its
     primary nor its other lost elements is a reason or example, the rule fate is doubtful (flag
     "partly_lost_doubtful"): estimates report it both as labeled and as altered.
The clean fix (line outcome for the non-rule part only, rule fate the single home for the rule) is deferred."""

FATE_ALT = "altered"


def reconcile(o):
    """o: a label dict (outcome, rule_fate, lost, lost_other). Returns (outcome, rule_fate, flags)."""
    out, fate, flags = o.get("outcome"), o.get("rule_fate") or "", []
    if fate == FATE_ALT and out not in ("C2", "G1"):
        out = "C2"; flags.append("altered->C2")
    if fate == "partly lost" and out == "C1":
        kinds = {o.get("lost") or ""} | set(o.get("lost_other") or [])
        if not kinds & {"reason", "example"}:
            flags.append("partly_lost_doubtful")
    return out, fate, flags
