"""Descriptive statistics for the windows between the main scaffolding changes (added 2026-12-07), pooled and
per agent, so other analysts can see the breaks in the series.

Windows (Pacific dates): Sep 1-16 (before atomic saves), Sep 17-Oct 5 (15k trigger), Oct 7-19 (60k trigger,
size target, faster pace), Oct 20-Nov 4 (pause tool removed), Nov 5-8 (tool back), Nov 9-23 (individual goals
ended). Oct 6 is left out: the trigger and the notes prompt changed that morning and the size target and the
pace change came the next day.

Inputs: D/events/events_agent_day.csv (saves), D/memory_versions.csv (memory size and kind of change; built in
group 2), R/rewrite_calls.csv (rewrite requests), D/turnstats/agent_day.csv (turns), D/episodes/episodes.csv.
Outputs: D/change_windows.txt (pooled) and D/change_windows_by_agent.csv.
Usage: python -I scripts/change_windows.py data/derived
"""
import collections, csv, os, statistics as st, sys

D = sys.argv[1]
W = [("Sep 1-16", "2026-09-01", "2026-09-16"), ("Sep 17-Oct 5", "2026-09-17", "2026-10-05"),
     ("Oct 7-19", "2026-10-07", "2026-10-19"), ("Oct 20-Nov 4", "2026-10-20", "2026-11-04"),
     ("Nov 5-8", "2026-11-05", "2026-11-08"), ("Nov 9-23", "2026-11-09", "2026-11-23")]
NAMES = [w[0] for w in W]


def win(d):
    for n, a, b in W:
        if a <= d <= b:
            return n
    return None


def med(xs):
    return st.median(xs) if xs else None


names = {}
saves = collections.defaultdict(lambda: collections.defaultdict(int))   # (window, agent) -> day -> saves
for r in csv.DictReader(open(os.path.join(D, "events/events_agent_day.csv"))):
    w = win(r["pt_date"])
    if w:
        saves[(w, r["agent_id"])][r["pt_date"]] += int(r["consolidate_events"])
mem = collections.defaultdict(list)
for r in csv.DictReader(open(os.path.join(D, "memory_versions.csv"))):
    w = win(r["pt_date"])
    if w:
        names[r["agent_id"]] = r["agent_name"]
        mem[(w, r["agent_id"])].append((int(r["chars"]), r["strict_append"] in ("1", "True")))
rw = collections.Counter()
id_by_name = {v: k for k, v in names.items()}
for r in csv.DictReader(open(os.path.join(D, "rewrites/rewrite_calls.csv"))):
    w = win(r["pt_date"])
    if w and r["agent"] in id_by_name:
        rw[(w, id_by_name[r["agent"]])] += 1
turns = collections.defaultdict(list)
for r in csv.DictReader(open(os.path.join(D, "turnstats/agent_day.csv"))):
    w = win(r["pt_date"])
    if w:
        names.setdefault(r["agent_id"], r["agent"])
        turns[(w, r["agent_id"])].append((int(r["turns"]), int(r["quiet"]), float(r["gap_p50"]) if r["gap_p50"] else None))
loopers = {r["agent"] for r in csv.DictReader(open(os.path.join(D, "episodes/episodes.csv")))
           if int(r["operating_days"]) >= 3}

rows = []
for w in NAMES:
    for a in sorted({k[1] for k in list(saves) + list(mem) + list(turns) if k[0] == w}):
        s = saves.get((w, a), {})
        m = mem.get((w, a), [])
        t = turns.get((w, a), [])
        rows.append({
            "window": w, "agent": names.get(a, a), "sustained_loop_ever": int(names.get(a) in loopers),
            "days_active": len(t), "saves": sum(s.values()), "median_saves_per_day": med(list(s.values())),
            "memory_versions": len(m), "strict_append_share": round(sum(x[1] for x in m) / len(m), 3) if m else None,
            "median_memory_chars": med([x[0] for x in m]), "rewrite_requests": rw.get((w, a), 0),
            "turns": sum(x[0] for x in t), "median_turns_per_day": med([x[0] for x in t]),
            "quiet_share": round(sum(x[1] for x in t) / sum(x[0] for x in t), 3) if t and sum(x[0] for x in t) else None,
            "median_gap_s": (lambda g: round(g, 1) if g is not None else None)(med([x[2] for x in t if x[2] is not None])),
        })
with open(os.path.join(D, "change_windows_by_agent.csv"), "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]))
    wr.writeheader()
    wr.writerows(rows)

out = ["Pooled statistics by window (Pacific dates; Oct 6 left out). Per-agent rows: change_windows_by_agent.csv.",
       "Per-agent-day medians are over agent-days with at least one turn or save. Gap = median gap between",
       "consecutive turns in a session, median over agent-days. Strict append = the new memory is the old one",
       "with text added at the end and nothing changed.", ""]
hdr = ("window", "agents", "agent-days", "saves", "med saves/agent-day", "rewrite req", "rewrites per 100 saves",
       "strict append %", "med memory chars", "turns", "med turns/agent-day", "quiet %", "med gap s",
       "share of saves by loopers %", "share of quiet turns by loopers %")
out.append(" | ".join(hdr))
for w in NAMES:
    rs = [r for r in rows if r["window"] == w]
    days = [(n, x) for (ww, a), s in saves.items() if ww == w for n, x in s.items()]
    mv = [x for (ww, a), m in mem.items() if ww == w for x in m]
    tt = [x for (ww, a), t in turns.items() if ww == w for x in t]
    sv = sum(r["saves"] for r in rs)
    req = sum(r["rewrite_requests"] for r in rs)
    tu = sum(x[0] for x in tt)
    qu = sum(x[1] for x in tt)
    lsv = sum(r["saves"] for r in rs if r["sustained_loop_ever"])
    lq = sum(round((r["quiet_share"] or 0) * r["turns"]) for r in rs if r["sustained_loop_ever"])
    out.append(" | ".join(str(x) for x in (
        w, len({r["agent"] for r in rs if r["saves"] or r["turns"]}), len(tt), sv, med([x for _, x in days]), req,
        round(100 * req / sv) if sv else None, round(100 * sum(x[1] for x in mv) / len(mv), 1) if mv else None,
        med([x[0] for x in mv]), tu, med([x[0] for x in tt]), round(100 * qu / tu, 1) if tu else None,
        round(med([x[2] for x in tt if x[2] is not None]), 1), round(100 * lsv / sv, 1) if sv else None,
        round(100 * lq / qu, 1) if qu else None)))
out.append("")
out.append("Loopers = agents with a loop episode of 3+ operating days anywhere in the window: " + ", ".join(sorted(loopers)))
open(os.path.join(D, "change_windows.txt"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
