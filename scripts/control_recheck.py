"""Pausing before the pause tool's removal on 10-20, per agent, and what each agent did after it.
Added 2026-12-04 as a recheck of the framing-question-3 comparison agents (which had been chosen from pause calls
in Oct 13 to 19 only); revised the same day to use capped pause time.

Paused share = pause seconds on the agent's median day over the 8-hour working day (9:00 to 17:00 Pacific).
  capped     each pause cut at the agent's next logged event and at 17:00 (scripts/pause_time.py). The measure used.
  requested  seconds asked for, capped only at 100% of the day. Kept for comparison: it counts overnight pauses,
             so an agent that works all day and asks for a 16-hour pause at the close shows as 100%.
Days inside a loop episode are left out of the "before" figures. 10-03, 10-04 and 10-10 (weekend runs) are left out.
Paused time is capped requested pause time (scripts/pause_time.py; checked against the time to the next turn in
scripts/pause_time_check.py). Cut points for the share of the day paused were chosen after seeing the tables; the
script prints every cut point for that reason, and both windows, because the two windows give different pictures.
Loops are the episodes of scripts/loop_episodes.py; a sustained loop at the removal is an episode of 3 or more
operating days that overlaps 10-20 to 11-04 (eight agents). Claude Haiku 4.5 and GPT-5.1 each had one single loop
day earlier in October (10-09, 10-14) and are counted among the eight.

Output: data/derived/q3/control_recheck.txt
Usage: python -I scripts/control_recheck.py data/derived > data/derived/q3/control_recheck.txt"""
import sys
from math import comb
import pandas as pd

d = sys.argv[1]
ev = pd.read_csv(f"{d}/events/events_agent_day.csv")
pt = pd.read_csv(f"{d}/events/pause_agent_day.csv")
ts = pd.read_csv(f"{d}/turnstats/agent_day.csv")
ep = pd.read_csv(f"{d}/episodes/episodes.csv")
SKIP = {"2026-10-03", "2026-10-04", "2026-10-10"}
DAY = 28800
m = ts[["agent_id", "agent", "pt_date", "turns", "quiet"]].merge(
    ev[["agent_id", "pt_date", "pause_events", "pause_seconds_requested"]], on=["agent_id", "pt_date"], how="left").merge(
    pt[["agent_id", "pt_date", "capped_s"]], on=["agent_id", "pt_date"], how="left").fillna(
    {"pause_events": 0, "pause_seconds_requested": 0, "capped_s": 0})
m = m[~m.pt_date.isin(SKIP)]
_k = set(zip(ts.agent_id, ts.pt_date))
print(f"join check: pause agent-days with no turn row {sum((a, x) not in _k for a, x in zip(pt.agent_id, pt.pt_date))} of {len(pt)}; "
      f"agent-days with turns and no pause record are counted as zero pause time")
LOOP = sorted(ep.agent.unique())
CTRL = ["GPT-5.4", "GPT-5.2", "Claude Sonnet 5", "Gemini 3.5 Flash"]
days_all = sorted(m.pt_date.unique())
in_ep = {(r.agent, x) for r in ep.itertuples() for x in days_all if r.start <= x <= r.end}
m["in_loop"] = [(a, x) in in_ep for a, x in zip(m.agent, m.pt_date)]
# a sustained loop at the removal: an episode of 3 or more operating days that overlaps 10-20 to 11-04
at_removal = set(ep[(ep.operating_days >= 3) & (ep.start <= "2026-11-04") & (ep.end >= "2026-10-20")].agent)


def before(a, b):
    x = m[(m.pt_date >= a) & (m.pt_date <= b) & ~m.in_loop]
    g = x.groupby("agent").agg(days=("pt_date", "nunique"), calls=("pause_events", "median"),
                               cap=("capped_s", "median"), req=("pause_seconds_requested", "median"),
                               turns_day=("turns", "median"), turns=("turns", "sum"), quiet=("quiet", "sum"))
    g["capped"] = (g.cap / DAY).clip(upper=1)
    g["requested"] = (g.req / DAY).clip(upper=1)
    g["quiet_share"] = g.quiet / g.turns
    return g[g.days >= 3]


def line(ag, r):
    return (f"    {ag:<18} days {int(r.days):>2}  paused {100 * r.capped:3.0f}% of the day (requested {100 * r.requested:3.0f}%)"
            f"  pause calls/day {r.calls:4.0f}  turns/day {r.turns_day:5.0f}  quiet turns {100 * r.quiet_share:4.1f}%")


WIN = {"Sep 1 to Oct 12 (before the selection week)": ("2026-09-01", "2026-10-12"),
       "Oct 13 to 19 (the last week with the tool; the selection week)": ("2026-10-13", "2026-10-19"),
       "Sep 1 to Oct 19": ("2026-09-01", "2026-10-19")}
for lab, (a, b) in WIN.items():
    g = before(a, b)
    print(f"\n== {lab}: {len(g)} agents with 3+ days (days inside a loop episode left out)")
    for name, lst in (("agents with a loop episode at any time", LOOP), ("original comparison agents", CTRL)):
        print(f"  {name}")
        for ag in lst:
            print(line(ag, g.loc[ag]) if ag in g.index else f"    {ag:<18} fewer than 3 days")
    print("  other agents, top 8 by capped pause share")
    for ag, r in g[~g.index.isin(LOOP + CTRL)].sort_values("capped", ascending=False).head(8).iterrows():
        print(line(ag, r))

# Dose and response: pausing before the removal against a sustained loop after it
post = m[(m.pt_date >= "2026-10-21") & (m.pt_date <= "2026-11-04")]
p = post.groupby("agent").agg(pdays=("pt_date", "nunique"), pturns_day=("turns", "median"), pq=("quiet", "sum"), pt=("turns", "sum"))
p["quiet_after"] = p.pq / p.pt
p["top_day_quiet"] = post.assign(s=post.quiet / post.turns).groupby("agent").s.max()
rk = lambda s: s.rank()
print("\n== Pausing before the removal against a sustained loop after it (an episode of 3+ days overlapping 10-20 to 11-04)")
print("   Sustained loops at the removal: " + ", ".join(
    f"{r.agent} from {r.start[5:]}" for r in ep[(ep.operating_days >= 3) & (ep.start <= '2026-11-04') & (ep.end >= '2026-10-20')]
    .sort_values("start").drop_duplicates("agent").itertuples()))
print("   Single loop days before the removal: " + ", ".join(
    f"{r.agent} {r.start[5:]}" for r in ep[ep.end < "2026-10-20"].itertuples()))
for lab in ("Oct 13 to 19 (the last week with the tool; the selection week)", "Sep 1 to Oct 19"):
    j = before(*WIN[lab]).join(p, how="inner")
    j = j[j.pdays >= 3]
    j["looped"] = j.index.isin(at_removal)
    print(f"\n  {lab}: {len(j)} agents active 3+ days before and after; {int(j.looped.sum())} looped")
    for lo, hi in ((0, .10), (.10, .50), (.50, .80), (.80, 1.01)):
        s = j[(j.capped >= lo) & (j.capped < hi)]
        print(f"    paused {100 * lo:3.0f}% to {min(100, 100 * hi):3.0f}% of the day: {len(s):>2} agents, {int(s.looped.sum())} looped"
              + (": " + ", ".join(f"{a} {100 * r.capped:.0f}% (quiet turns before {100 * r.quiet_share:.0f}%)"
                                  for a, r in s[s.looped].sort_values("capped", ascending=False).iterrows()) if s.looped.any() else ""))
    print("    every cut point (looped among agents above / at or below): " + "; ".join(
        f"{100 * th:.0f}%: {int(j[j.capped > th].looped.sum())} of {len(j[j.capped > th])} / "
        f"{int(j[j.capped <= th].looped.sum())} of {len(j[j.capped <= th])}" for th in (.25, .5, .6, .7, .8, .9)))
    hi_, K, N = j[j.capped > .5], int(j.looped.sum()), len(j)
    k, n1 = int(hi_.looped.sum()), len(hi_)
    pv = sum(comb(K, i) * comb(N - K, n1 - i) for i in range(k, min(K, n1) + 1)) / comb(N, n1)
    print(f"    above 50% against the rest, one-sided Fisher exact p = {pv:.5f} (cut points chosen after seeing the tables)")
    print(f"    Spearman, share of the day paused before against quiet-turn share after: "
          f"{pd.concat([rk(j.capped), rk(j.quiet_after)], axis=1).corr().iloc[0, 1]:+.2f}")
    print("    agents paused for more than half the day:")
    for ag, r in j[j.capped > .5].sort_values("capped", ascending=False).iterrows():
        print(f"      {ag:<18} paused {100 * r.capped:3.0f}%  turns/day before {r.turns_day:4.0f}, after {r.pturns_day:5.0f}  quiet after "
              f"{100 * r.quiet_after:5.1f}% (top day {100 * r.top_day_quiet:3.0f}%)  {'LOOP' if r.looped else ''}")

# First onsets: agents whose first loop episode of any length began on 10-20, among agents with no earlier episode
first = ep.groupby("agent").start.min()
onset = set(first[first == "2026-10-20"].index)
earlier = set(first[first < "2026-10-20"].index)
j = before(*WIN["Sep 1 to Oct 19"]).join(p, how="inner")
j = j[(j.pdays >= 3) & ~j.index.isin(earlier)]
j["onset"] = j.index.isin(onset)
print(f"\n== First loop episode on 10-20, among the {len(j)} agents with no earlier episode "
      f"({', '.join(sorted(earlier))} had one): {int(j.onset.sum())} agents")
print("   by share of the day paused, Sep 1 to Oct 19: " + "; ".join(
    f"above {100 * th:.0f}%: {int(j[j.capped > th].onset.sum())} of {len(j[j.capped > th])}, at or below "
    f"{int(j[j.capped <= th].onset.sum())} of {len(j[j.capped <= th])}" for th in (.5, .8)))

# What the heaviest pausers did while the tool was gone (added 2026-12-05, after the second memory reading,
# data/derived/q3b, found the three non-looping heavy pausers waiting with shell sleeps of just under two minutes).
# Classes were set after seeing the data: "two-minute gaps" = the median over days of the day's median gap between
# turns is 100 to 125 seconds. Turn kinds come from scripts/turn_action_summary.py, 10-27 to 11-04 only.
import os
j = before(*WIN["Oct 13 to 19 (the last week with the tool; the selection week)"]).join(p, how="inner")
j = j[j.pdays >= 3]
gapm = m[(m.pt_date >= "2026-10-21") & (m.pt_date <= "2026-11-04")].merge(
    ts[["agent", "pt_date", "gap_p50"]], on=["agent", "pt_date"]).groupby("agent").gap_p50.median()
gapb = m[(m.pt_date >= "2026-10-13") & (m.pt_date <= "2026-10-19") & ~m.in_loop].merge(
    ts[["agent", "pt_date", "gap_p50"]], on=["agent", "pt_date"]).groupby("agent").gap_p50.median()
j["gap_after"], j["gap_before"] = gapm, gapb
j["looped"] = j.index.isin(at_removal)
j["spaced"] = j.gap_after.between(100, 125) & ~j.looped
act = None
if os.path.exists(f"{d}/turns/action_agent_day.csv"):
    act = pd.read_csv(f"{d}/turns/action_agent_day.csv")
    act = act[(act.pt_date >= "2026-10-27") & (act.pt_date <= "2026-11-04")]
    tpd = act.groupby("agent").turns.median()
    act = act.groupby("agent")[["turns", "quiet", "wait_action", "tool_no_action", "other_action", "gaps", "gaps_100_125"]].sum()
    act["tpd"] = tpd
print("\n== What the agents paused 80%+ of the day in Oct 13 to 19 did while the tool was gone (10-21 to 11-04)")
print("   median gap = median over days of the day's median seconds between the agent's turns; turn kinds are shares of")
print("   turns on 10-27 to 11-04 (quiet = no tool call; wait = the computer tool's wait action; other tool = a tool call")
print("   with no computer action, which is how shell calls appear; computer = every other computer action), followed by")
print("   the median turns a day and the share of single gaps to the previous turn that were 100 to 125 s, same days")
hv = j[j.capped >= .8].sort_values(["looped", "spaced", "capped"], ascending=[False, False, False])
for ag, r in hv.iterrows():
    kind = "sustained quiet loop" if r.looped else "two-minute gaps" if r.spaced else "other"
    k = ""
    if act is not None and ag in act.index:
        c = act.loc[ag]
        k = (f"  kinds: quiet {100 * c.quiet / c.turns:3.0f}%, wait {100 * c.wait_action / c.turns:3.0f}%, "
             f"other tool {100 * c.tool_no_action / c.turns:3.0f}%, computer {100 * c.other_action / c.turns:3.0f}%; "
             f"{c.tpd:.0f} turns/day, {100 * c.gaps_100_125 / c.gaps:.0f}% of gaps 100 to 125 s")
    print(f"    {ag:<18} paused {100 * r.capped:3.0f}%  turns/day {r.turns_day:4.0f} -> {r.pturns_day:5.0f}  median gap "
          f"{r.gap_before:5.0f} s -> {r.gap_after:5.0f} s  quiet after {100 * r.quiet_after:3.0f}%  {kind}{k}")
print(f"   of {len(hv)}: sustained quiet loop {int(hv.looped.sum())}, two-minute gaps (median gap 100 to 125 s) "
      f"{int(hv.spaced.sum())}, other {int((~hv.looped & ~hv.spaced).sum())}")
ot = j[(j.capped < .8) & j.spaced]
print("   agents paused under 80% with a median gap of 100 to 125 s after: " + (", ".join(
    f"{a} (paused {100 * r.capped:.0f}%, gap {r.gap_before:.0f} s -> {r.gap_after:.0f} s)" for a, r in ot.iterrows()) or "none"))
print("   days at 100 to 125 s per agent, 10-21 to 11-04: " + ", ".join(
    f"{a} {int(((x.gap_p50 >= 100) & (x.gap_p50 <= 125)).sum())} of {len(x)}"
    for a, x in m[(m.pt_date >= "2026-10-21") & (m.pt_date <= "2026-11-04")].merge(
        ts[["agent", "pt_date", "gap_p50"]], on=["agent", "pt_date"]).groupby("agent") if a in set(j[j.spaced].index)))

if act is not None:
    band = act[act.gaps_100_125 / act.gaps >= .4]
    print(f"   agents with 40%+ of single gaps at 100 to 125 s on 10-27 to 11-04, of {len(act)}: " + ", ".join(
        f"{a} {100 * r.gaps_100_125 / r.gaps:.0f}%" for a, r in band.sort_values("gaps_100_125", ascending=False).iterrows())
        + f"; highest of the rest {100 * (act.gaps_100_125 / act.gaps)[~act.index.isin(band.index)].max():.0f}%")

# Did agents that never looped speed up on 10-20? (median gap between turns, turnstats gap_p50)
gp = pd.read_csv(f"{d}/turnstats/agent_day.csv", usecols=["agent", "pt_date", "turns", "gap_p50"])
gp = gp[(gp.turns >= 50) & gp.pt_date.between("2026-10-13", "2026-10-22") & ~gp.pt_date.isin(SKIP)]
gp["group"] = gp.agent.isin(LOOP).map({True: "agents with a loop episode", False: "agents that never looped"})
print("\n== Median gap between an agent's turns, seconds (median across agents with 50+ turns that day)")
print(gp.pivot_table(index="pt_date", columns="group", values="gap_p50", aggfunc="median").round(1).to_string())

# weekly view for the loopers and the original comparison agents
print("\n== weekly share of the day paused (capped), median day, %; -1 = not active")
m["week"] = pd.to_datetime(m.pt_date).dt.to_period("W-SUN").apply(lambda q: q.start_time.strftime("%m-%d"))
x = m[(m.pt_date <= "2026-10-19") & m.agent.isin(LOOP + CTRL)]
t = x.pivot_table(index="agent", columns="week", values="capped_s", aggfunc="median").reindex(LOOP + CTRL)
print((100 * t / DAY).clip(upper=100).round(0).fillna(-1).astype(int).to_string())
