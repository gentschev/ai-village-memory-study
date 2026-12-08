"""Sustained-quiet-activity episodes (tentative name for the loop state), rule approved by Greg 2026-11-25.

Quiet turns exclude refusal turns (turn_stats.py v3). On a complete observed operating day:
  start     quiet >= 200 and quiet >= 0.80 * turns
  continue  quiet >= 200 and quiet >= 0.50 * turns, on the next operating day the agent was observed
An episode ends at the first operating day that fails `continue` or where the agent has no row.
Single-day episodes count and are flagged. Operating days are the Pacific dates on which any agent
has turns, so weekends do not break an episode.

Grid reported: start share 0.60 / 0.70 / 0.80; continue share 0.50 / 0.65 / 0.80; minimum quiet 100 / 200 / 500.
Primary: 0.80 / 0.50 / 200.

Outputs: episodes.csv (primary rule: agent, start, end, operating_days, single_day) and
episodes_grid.csv (one row per grid cell: episodes, agents, single-day episodes).
Usage: python -I scripts/loop_episodes.py data/derived/turnstats/agent_day.csv data/derived/episodes
"""
import csv, itertools, os, sys
import pandas as pd

LO, HI = "2026-09-01", "2026-11-23"


def episodes(a, days, enter, stay, qmin):
    out = []
    for ag, g in a.groupby("agent"):
        g = g.set_index("pt_date"); cur = None
        for d in days:
            if d not in g.index:
                if cur: out.append((ag, *cur)); cur = None
                continue
            q, t = g.at[d, "quiet"], g.at[d, "turns"]
            if cur is None and q >= qmin and q >= enter * t:
                cur = [d, d, 1]
            elif cur is not None and q >= qmin and q >= stay * t:
                cur[1] = d; cur[2] += 1
            elif cur is not None:
                out.append((ag, *cur)); cur = None
                if q >= qmin and q >= enter * t:
                    cur = [d, d, 1]
        if cur: out.append((ag, *cur))
    return out


def main(path, out):
    os.makedirs(out, exist_ok=True)
    a = pd.read_csv(path)
    a = a[(a.pt_date >= LO) & (a.pt_date <= HI)]
    days = sorted(a.pt_date.unique())
    E = episodes(a, days, 0.8, 0.5, 200)
    with open(os.path.join(out, "episodes.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["agent", "start", "end", "operating_days", "single_day"])
        for ag, s, e, n in sorted(E, key=lambda x: (x[1], x[0])):
            w.writerow([ag, s, e, n, int(n == 1)])
    with open(os.path.join(out, "episodes_grid.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["start_share", "continue_share", "min_quiet", "episodes", "agents", "single_day"])
        for en, st, qm in itertools.product([0.6, 0.7, 0.8], [0.5, 0.65, 0.8], [100, 200, 500]):
            if st > en:
                continue
            X = episodes(a, days, en, st, qm)
            w.writerow([en, st, qm, len(X), len({x[0] for x in X}), sum(x[3] == 1 for x in X)])
    for x in sorted(E, key=lambda x: (x[1], x[0])):
        print(*x)


if __name__ == "__main__":
    main(*sys.argv[1:3])
