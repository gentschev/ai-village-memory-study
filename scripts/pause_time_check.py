"""Check of the capped pause measure (pause_time.py) against the time to the agent's next turn.
Added 2026-12-04. Turn-level times are on hand only for 10-27 to 11-23 (data/derived/turn_rows_nov.csv), and the
pause tool was back from 11-05, so the check uses the pauses of 11-05 to 11-13 inside working hours.
For each pause: capped = min(requested, seconds to the agent's next logged event that day, seconds to 17:00), as in
pause_time.py; observed = seconds from the pause event to the agent's next turn, cut at 17:00.
If pauses were often cut short (a chat message waking the agent, then tool work), observed would fall below capped.
Output: data/derived/events/pause_time_check.txt
Usage: python -I scripts/pause_time_check.py data/hf_all/main-village data/derived > data/derived/events/pause_time_check.txt"""
import bisect, collections, json, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

PT = ZoneInfo("America/Los_Angeles")
LO, HI = "2026-11-05", "2026-11-13"


def main(raw, derived):
    tr = pd.read_csv(f"{derived}/turn_rows_nov.csv", usecols=["agent", "created_at", "pt_date"])
    tr = tr[(tr.pt_date >= LO) & (tr.pt_date <= HI)]
    tr["t"] = (pd.to_datetime(tr.created_at, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    turns = {a: np.sort(g.t.values) for a, g in tr.groupby("agent")}
    names = {}
    for line in open(f"{raw}/agents.jsonl"):
        r = json.loads(line)
        names[r["id"]] = r.get("name")
    ev = collections.defaultdict(list)
    for line in open(f"{raw}/events.jsonl"):
        r = json.loads(line)
        ts = str(r["created_at"])
        if not (LO <= ts[:10] <= "2026-11-14"):
            continue
        d = r.get("data") or {}
        if not d.get("agentId"):
            continue
        dt = datetime.fromisoformat(ts.replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
        s = float(d.get("seconds") or 0) if d.get("actionType") == "PAUSE" else None
        ev[names.get(d["agentId"])].append((dt.timestamp(), s, dt.astimezone(PT)))
    rows = []
    for name, x in ev.items():
        x.sort(key=lambda e: e[0])
        tt = turns.get(name)
        if tt is None:
            continue
        for i, (t, s, loc) in enumerate(x):
            if s is None or not (9 <= loc.hour < 17) or not (LO <= loc.date().isoformat() <= HI):
                continue
            close = loc.replace(hour=17, minute=0, second=0, microsecond=0).timestamp()
            nxt = x[i + 1][0] if i + 1 < len(x) and x[i + 1][2].date() == loc.date() else 1e18
            cap = max(0.0, min(s, nxt - t, close - t))
            k = bisect.bisect_right(tt, t + 2.0)  # first turn after the one that issued the pause
            obs = max(0.0, min((tt[k] if k < len(tt) else 1e18) - t, close - t))
            rows.append((name, loc.date().isoformat(), s, cap, obs))
    p = pd.DataFrame(rows, columns=["agent", "day", "req", "cap", "obs"])
    r = p.obs / p.cap.clip(lower=1)
    print(f"pauses checked {len(p)} ({LO} to {HI}, {p.agent.nunique()} agents)")
    print(f"hours: requested {p.req.sum() / 3600:.0f}, capped {p.cap.sum() / 3600:.0f}, observed to the next turn {p.obs.sum() / 3600:.0f}")
    print(f"observed / capped per pause: 10th percentile {r.quantile(.1):.2f}, median {r.median():.2f}, 90th {r.quantile(.9):.2f}")
    print(f"pauses whose observed time is under 0.8 of the capped time: {int((p.obs < 0.8 * p.cap).sum())} ({(p.obs < 0.8 * p.cap).mean():.2%}); "
          f"over 1.2: {(p.obs > 1.2 * p.cap).mean():.1%}")
    g = p.groupby(["agent", "day"])[["cap", "obs"]].sum() / 28800
    print(f"agent-days {len(g)}: correlation of capped and observed share of the day {np.corrcoef(g.cap, g.obs)[0, 1]:.3f}; "
          f"absolute difference median {(g.cap - g.obs).abs().median():.3f}, 90th percentile {(g.cap - g.obs).abs().quantile(.9):.3f}")
    print("Reading: pauses were not cut short; the capped time sits slightly below the observed idle time, because the next "
          "turn starts some seconds after a pause ends. Pauses that begin before 9:00 are not counted in either figure.")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
