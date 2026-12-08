"""Per agent-day counts of what kind of turn was taken, from the per-turn table of turn_rows.py (added 2026-12-05).
No text is read. Columns: turns; quiet (no tool call); wait_action (the computer tool's `wait` action);
tool_no_action (a tool call with no computer action field, which is how shell and other non-computer tool
calls appear in turn_rows.py); other_action (every other computer action); gaps (turns with an earlier turn the
same day), gaps_100_125 and gaps_under_30 (how many of those gaps to the previous turn were 100 to 125 seconds
and under 30 seconds).
Usage: python -I scripts/turn_action_summary.py data/derived/turn_rows_nov.csv data/derived/turns/action_agent_day.csv"""
import sys
import pandas as pd

t = pd.read_csv(sys.argv[1], usecols=["agent", "pt_date", "created_at", "tool", "action"])
t = t.sort_values(["agent", "created_at"])
t["gap"] = pd.to_datetime(t.created_at).groupby([t.agent, t.pt_date]).diff().dt.total_seconds()   # to the previous turn, same day
t["gap_any"] = t.gap.notna().astype(int)
t["gap_100_125"] = t.gap.between(100, 125).astype(int)
t["gap_under_30"] = (t.gap < 30).astype(int)
t["action"] = t.action.fillna("")
t["quiet"] = (t.tool == 0).astype(int)
t["wait_action"] = ((t.tool == 1) & (t.action == "wait")).astype(int)
t["tool_no_action"] = ((t.tool == 1) & (t.action == "")).astype(int)
t["other_action"] = ((t.tool == 1) & (t.action != "") & (t.action != "wait")).astype(int)
g = t.groupby(["agent", "pt_date"]).agg(turns=("tool", "size"), quiet=("quiet", "sum"), wait_action=("wait_action", "sum"),
                                         tool_no_action=("tool_no_action", "sum"), other_action=("other_action", "sum"),
                                         gaps=("gap_any", "sum"), gaps_100_125=("gap_100_125", "sum"),
                                         gaps_under_30=("gap_under_30", "sum")).reset_index()
assert (g.turns == g.quiet + g.wait_action + g.tool_no_action + g.other_action).all()
g.to_csv(sys.argv[2], index=False)
print(f"{len(g)} agent-days, {g.pt_date.min()} to {g.pt_date.max()}, {int(g.turns.sum())} turns")
