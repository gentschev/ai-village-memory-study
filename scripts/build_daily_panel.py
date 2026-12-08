"""Join the derived tables into one row per agent per Pacific session day, 2026-09-01 to 2026-11-23.

2026-11-24 is left out: the export ends that morning (last turn 10:51 Pacific), so it is a partial day.
Joins are by agent_id; names come from agents.jsonl.

Inputs (data/derived/): turnstats/agent_day.csv (turn_stats.py), events/events_agent_day.csv
(events_daily.py), memory_versions.csv (memory_versions.py); agents.jsonl.

Columns per row:
  agent, date
  turns            model turns (scaffold session-start turns excluded)
  quiet_turns, quiet_share      quiet = no tool call and no refusal marker (refusals are their own type, 11-25)
  refusal_turns                turns with a provider refusal marker and no tool call
  quiet_no_text_share          quiet turns with no visible text / quiet turns
  quiet_text_median_chars
  quiet_reasoning_median_chars over quiet turns whose reasoning is visible
  quiet_reasoning_hidden_share quiet turns whose reasoning exists but exposes no text / quiet turns
  quiet_hidden_<mechanism>     those turns by mechanism: openai_encrypted, chat_encrypted, gemini_signature,
                               anthropic_redacted, anthropic_empty (counts)
  gap_median_s, gap_p90_s      seconds between consecutive turns in a session, same day
  long_gap_share               gaps over 300 s / gaps
  gaps_n, quiet_reasoning_n, unknown_shape_turns   sample sizes and parser diagnostics
  consolidations               CONSOLIDATE events
  empty_output_consolidations  of which the model output was empty (no tool call, text or reasoning);
                               documented as scaffold-forced for Claude before 10-28; also refusals at the
                               100-turn limit
  pause_events, pause_seconds_requested
  memory_versions              memory rows saved that day (before 2026-09-17 one consolidation could save several)
  memory_median_chars, memory_max_chars
  shortened_share              versions shorter than the previous one / versions
  append_share                 versions that strictly append to the previous one / versions
  lines_kept_median            median ordered line retention (LCS of normalized lines / previous lines)
Rows with no turns, events or memory versions do not exist (missing, not zero).

Usage: python -I scripts/build_daily_panel.py data/derived data/hf_all/main-village/agents.jsonl out.json
"""
import json, pathlib, sys
import pandas as pd

LO, HI = "2026-09-01", "2026-11-23"


def main(derived, agents_path, out):
    d = pathlib.Path(derived)
    names = {}
    for l in open(agents_path):
        r = json.loads(l)
        names[r["id"]] = r.get("name")

    mv = pd.read_csv(d / "memory_versions.csv",
                     usecols=["agent_id", "pt_date", "chars", "shorter", "strict_append", "lcs_kept"])
    mv = mv[(mv.pt_date >= LO) & (mv.pt_date <= HI)]
    mem = mv.groupby(["agent_id", "pt_date"]).agg(
        memory_versions=("chars", "size"), memory_median_chars=("chars", "median"),
        memory_max_chars=("chars", "max"), shortened=("shorter", "sum"),
        appended=("strict_append", "sum"), lines_kept_median=("lcs_kept", "median")).reset_index()
    mem["shortened_share"] = mem.shortened / mem.memory_versions
    mem["append_share"] = mem.appended / mem.memory_versions
    mem = mem.drop(columns=["shortened", "appended"])

    ad = pd.read_csv(d / "turnstats/agent_day.csv")
    ad["quiet_turns"] = ad.quiet
    ad["quiet_share"] = (ad.quiet / ad.turns).where(ad.turns > 0)
    ad["quiet_no_text_share"] = (ad.quiet_empty / ad.quiet).where(ad.quiet > 0)
    ad["quiet_reasoning_hidden_share"] = (ad.quiet_reas_hidden / ad.quiet).where(ad.quiet > 0)
    ad = ad.rename(columns={"quiet_text_med": "quiet_text_median_chars",
                            "quiet_reas_med": "quiet_reasoning_median_chars",
                            "gap_p50": "gap_median_s", "gap_p90": "gap_p90_s", "gap_long_share": "long_gap_share"})
    ad = ad.rename(columns={"gaps_n": "gaps_n", "quiet_reas_n": "quiet_reasoning_n", "unknown_shape": "unknown_shape_turns"})
    ad = ad[["agent_id", "pt_date", "turns", "quiet_turns", "quiet_share", "quiet_no_text_share",
             "quiet_text_median_chars", "quiet_reasoning_median_chars", "quiet_reasoning_n",
             "quiet_reasoning_hidden_share", "gap_median_s", "gap_p90_s", "long_gap_share", "gaps_n",
             "unknown_shape_turns", "refusal_turns"] + ["quiet_hidden_" + k for k in ['openai_encrypted', 'chat_encrypted', 'gemini_signature', 'anthropic_redacted', 'anthropic_empty']]]

    ev = pd.read_csv(d / "events/events_agent_day.csv")
    ev = ev.rename(columns={"consolidate_events": "consolidations", "empty_output": "empty_output_consolidations"})
    ev = ev[["agent_id", "pt_date", "consolidations", "empty_output_consolidations", "pause_events",
             "pause_seconds_requested"]]

    p = ad.merge(ev, on=["agent_id", "pt_date"], how="outer").merge(mem, on=["agent_id", "pt_date"], how="outer")
    # an agent-day that exists (turns or memory) but has no events had zero events, not unknown
    for c in ["consolidations", "empty_output_consolidations", "pause_events", "pause_seconds_requested"]:
        p[c] = p[c].fillna(0)
    p = p[(p.pt_date >= LO) & (p.pt_date <= HI)]
    p["agent"] = p.agent_id.map(names)
    p = p.rename(columns={"pt_date": "date"}).drop(columns="agent_id").sort_values(["agent", "date"])
    for c in ["quiet_share", "quiet_no_text_share", "quiet_reasoning_hidden_share", "long_gap_share",
              "shortened_share", "append_share", "lines_kept_median"]:
        p[c] = p[c].round(3)
    for c in ["gap_median_s", "gap_p90_s"]:
        p[c] = p[c].round(1)
    cols = ["agent", "date"] + [c for c in p.columns if c not in ("agent", "date")]
    rows = json.loads(p[cols].to_json(orient="records"))
    here = pathlib.Path(__file__).parent
    meta = [
        {"label": "build_daily_panel.py", "value": pathlib.Path(__file__).read_text(), "type": "code", "lang": "python"},
        {"label": "turn_stats.py", "value": (here / "turn_stats.py").read_text(), "type": "code", "lang": "python"},
        {"label": "events_daily.py", "value": (here / "events_daily.py").read_text(), "type": "code", "lang": "python"},
        {"label": "memory_versions.py", "value": (here / "memory_versions.py").read_text(), "type": "code", "lang": "python"},
        {"label": "shapes.py", "value": (here / "shapes.py").read_text(), "type": "code", "lang": "python"},
        {"label": "Input", "value": "Hugging Face aidigestorg/ai-village, main village: agent_memories, events, "
                                    "computer_use_turns, computer_use_sessions, agents; export of 2026-11-24"},
        {"label": "Revision", "value": "2026-11-25, after a Codex review: Anthropic reasoning parse fixed, scaffold "
                                       "session-start turns excluded, within-session gaps replace pooled seconds per turn, "
                                       "consolidations counted from events (empty-output ones split out), partial 11-24 dropped; 11-25 later: "
                                       "refusal turns separated from quiet turns, hidden reasoning split by mechanism"},
    ]
    pathlib.Path(out).write_text(json.dumps({"rows": rows, "meta": meta}))
    print(len(rows), "rows,", p.agent.nunique(), "agents ->", out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
