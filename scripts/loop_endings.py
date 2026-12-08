"""Did the pause tool's removal (10-20) and return (11-05), or the end of individual goals (11-09),
start and end the quiet loops? Structure only.

Loop-day proxy (Codex's draft rule, used here descriptively, not yet approved as the study definition):
quiet turns >= 200 and quiet turns >= 80% of turns that day.

Prints:
  1. Per agent that looped (>= 2 proxy days in Oct 21 to Nov 4): median quiet turns and proxy days in
     A (Oct 13 to 19, pause available), B (Oct 21 to Nov 4, removed), A' (Nov 5 to 6, returned),
     A'' (Nov 9 to 13, returned and goals ended), pause calls a day, first and last proxy day.
  2. Dose-response: agents by pause calls a day in Oct 13 to 19, and how many looped after removal.
  3. Hour by hour on 11-05 and 11-09 for the loopers: quiet turns, tool turns, pause calls.
  4. Memory versions saved 11-04 to 11-10 for the loopers: lowest ordered line retention per day.

Inputs: data/derived/turnstats/agent_day.csv, data/derived/events/events_agent_day.csv,
data/derived/turn_rows_nov.csv (turn_rows.py), data/derived/memory_versions.csv, events.jsonl, agents.jsonl.
The loop day here is the draft proxy (200 quiet turns and 80% of the day's turns); the study's loop definition is
the episode rule of loop_episodes.py, and the dose table in section 2 is superseded by control_recheck.py.
Usage: python -I scripts/loop_endings.py data/derived data/hf_all/main-village > data/derived/episodes/loop_endings.txt
"""
import json, pathlib, sys
import pandas as pd

pd.set_option("display.width", 250)


def main(derived, raw):
    d, r = pathlib.Path(derived), pathlib.Path(raw)
    names = {}
    for l in open(r / "agents.jsonl"):
        x = json.loads(l)
        names[x["id"]] = x["name"]
    ad = pd.read_csv(d / "turnstats/agent_day.csv")
    ev = pd.read_csv(d / "events/events_agent_day.csv")
    ev["agent"] = ev.agent_id.map(names)
    p = ad.merge(ev[["agent", "pt_date", "pause_events"]], on=["agent", "pt_date"], how="left").fillna({"pause_events": 0})
    p["loopday"] = (p.quiet >= 200) & (p.quiet >= 0.8 * p.turns)
    W = [("A", "2026-10-13", "2026-10-19"), ("B", "2026-10-21", "2026-11-04"),
         ("A1", "2026-11-05", "2026-11-06"), ("A2", "2026-11-09", "2026-11-13")]

    rows = []
    for ag, g in p.groupby("agent"):
        row = {"agent": ag}
        for lab, lo, hi in W:
            x = g[(g.pt_date >= lo) & (g.pt_date <= hi)]
            row[lab + "_quiet"] = x.quiet.median() if len(x) else None
            row[lab + "_loopdays"] = f"{int(x.loopday.sum())}/{len(x)}"
            row[lab + "_pause_per_day"] = round(x.pause_events.mean(), 1) if len(x) else None
        q = g[g.loopday & (g.pt_date >= "2026-10-01") & (g.pt_date <= "2026-11-23")].pt_date
        row["first_loopday"], row["last_loopday"] = (q.min(), q.max()) if len(q) else (None, None)
        row["B_n"] = int(g[(g.pt_date >= "2026-10-21") & (g.pt_date <= "2026-11-04")].loopday.sum())
        rows.append(row)
    t = pd.DataFrame(rows).set_index("agent")
    loopers = t[t.B_n >= 2].drop(columns="B_n")
    print("1. Loopers across the pause removal and return\n", loopers.to_string(), "\n")

    A = p[(p.pt_date >= "2026-10-13") & (p.pt_date <= "2026-10-19")].groupby("agent").agg(
        pause_A=("pause_events", "mean"), loop_A=("loopday", "sum"), days_A=("pt_date", "size"))
    B = p[(p.pt_date >= "2026-10-21") & (p.pt_date <= "2026-11-04")].groupby("agent").agg(
        loop_B=("loopday", "sum"), days_B=("pt_date", "size"))
    k = A.join(B, how="inner")
    k = k[(k.days_A >= 3) & (k.days_B >= 5)]
    k["band"] = pd.cut(k.pause_A, [-1, 10, 30, 10000], labels=["under 10", "10 to 30", "30 or more"])
    print("2. Pause calls a day before removal vs looping after (>= 3 loop days in Oct 21 to Nov 4). Superseded 2026-12-04 by scripts/control_recheck.py, which uses the approved episode rule, a longer window and capped pause time; kept for the record\n",
          k.groupby("band", observed=True).agg(agents=("pause_A", "size"), looped_after=("loop_B", lambda s: int((s >= 3).sum())),
                                               looping_before=("loop_A", lambda s: int((s >= 1).sum()))).to_string(), "\n")

    tr = pd.read_csv(d / "turn_rows_nov.csv", parse_dates=["created_at"])
    tr["pt"] = tr.created_at.dt.tz_localize("UTC").dt.tz_convert("America/Los_Angeles")
    opener = (tr.session_first == 1) & tr.action.isin(["mouse_move", "screenshot"]) & (tr.text_len == 0) & (tr.reas_len < 0)
    tr = tr[~opener].copy()
    tr["quiet"], tr["hour"] = 1 - tr.tool, tr.pt.dt.hour
    pe = []
    for l in open(r / "events.jsonl"):
        x = json.loads(l)
        dd = x["data"]
        if dd.get("actionType") == "PAUSE" and "2026-11-04" <= x["created_at"][:10] <= "2026-11-11":
            pe.append((names.get(dd.get("agentId")), pd.Timestamp(x["created_at"]).tz_localize("UTC").tz_convert("America/Los_Angeles")))
    pe = pd.DataFrame(pe, columns=["agent", "pt"])
    pe["hour"], pe["date"] = pe.pt.dt.hour, pe.pt.dt.date.astype(str)
    for day in ["2026-11-05", "2026-11-09"]:
        x, pp = tr[tr.pt_date == day], pe[pe.date == day]
        out = []
        for ag in loopers.index:
            row = {"agent": ag}
            for h in range(9, 17):
                y, z = x[(x.agent == ag) & (x.hour == h)], pp[(pp.agent == ag) & (pp.hour == h)]
                row[h] = f"{int(y.quiet.sum())}/{int(y.tool.sum())}|{len(z)}"
            out.append(row)
        print(f"3. {day} by hour, quiet turns / tool turns | pause calls\n", pd.DataFrame(out).set_index("agent").to_string(), "\n")
        print("   first pause call:", pp.groupby("agent").pt.min().dt.strftime("%H:%M").reindex(loopers.index).to_dict(), "\n")

    mv = pd.read_csv(d / "memory_versions.csv", usecols=["agent_name", "pt_date", "chars", "lcs_kept"])
    mv = mv[mv.agent_name.isin(loopers.index) & (mv.pt_date >= "2026-11-04") & (mv.pt_date <= "2026-11-10")]
    print("4. Memory versions 11-04 to 11-10: count, median length, lowest ordered line retention\n",
          mv.groupby(["agent_name", "pt_date"]).agg(versions=("chars", "size"), median_chars=("chars", "median"),
                                                     min_lines_kept=("lcs_kept", "min")).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
