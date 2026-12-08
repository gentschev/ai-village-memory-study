"""Consolidation and pause events per agent per Pacific day, and event-to-memory links.

Structure only. Each CONSOLIDATE event's raw model output is read with shapes.inspect / tool_names:
  trigger = called        the output contains a tool call named consolidate (the structural 'name' field)
            empty_output  no tool call, no visible text, no reasoning of any kind, no unknown shape. This
                          describes the output, not the cause: the changelog documents a forced
                          consolidation after an empty Claude reply before 10-28, and refusals that run
                          to the 100-turn session limit also end this way (Codex review, 11-25)
            other         anything else
  stop_reason: the Anthropic stop_reason field when present (end_turn, refusal, ...), else empty
Agent from data.agentId; session from data.computerUseSessionId.

Memory link: the same agent's latest memory row at or before the event. Primary link if the lag is at
most 1 second; sensitivity link at most 60 seconds. A memory row used by two events is flagged.
This associates an event with its likely final snapshot; it does not assign every memory version
(before 2026-09-17 one consolidation could save several versions).

Outputs (in --out):
  consolidations.csv   event_id, agent_id, created_at, pt_date, session_id, trigger, stop_reason,
                       memory_id, lag_s, link (1s, 60s, none), memory_reused
  events_agent_day.csv agent_id, pt_date, consolidate_events, called, empty_output, other, pause_events,
                       pause_seconds_requested (sum of the PAUSE event's requested seconds), linked_1s, linked_60s

Usage: python -I scripts/events_daily.py <events.jsonl> <memory_versions.csv> <out_dir>
"""
import bisect, collections, csv, json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
LO, HI = "2026-09-01", "2026-11-24"


def parse(ts):
    return datetime.fromisoformat(str(ts).replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)


def main(events_path, mv_path, out):
    os.makedirs(out, exist_ok=True)
    mem = collections.defaultdict(list)  # agent -> sorted [(ts, id)]
    for r in csv.DictReader(open(mv_path)):
        mem[r["agent_id"]].append((parse(r["created_at"]).timestamp(), r["id"]))
    for v in mem.values():
        v.sort()

    cons, day = [], collections.defaultdict(collections.Counter)
    for line in open(events_path):
        r = json.loads(line)
        d = r.get("data") or {}
        a = d.get("actionType")
        if a not in ("CONSOLIDATE", "PAUSE"):
            continue
        dt = parse(r["created_at"])
        pd = dt.astimezone(PT).date().isoformat()
        if not (LO <= pd <= HI):
            continue
        aid = d.get("agentId")
        if a == "PAUSE":
            day[(aid, pd)]["pause_events"] += 1
            try:
                day[(aid, pd)]["pause_seconds_requested"] += int(float(d.get("seconds") or 0))
            except ValueError:
                pass
            continue
        o = d.get("output")
        names = shapes.tool_names(o)
        sh = shapes.inspect(o)
        if "consolidate" in names:
            trig = "called"
        elif not sh.tool and not sh.text and not sh.reas and not sh.hidden and not sh.unknown:
            trig = "empty_output"
        else:
            trig = "other"
        t = dt.timestamp()
        mid, lag, link = "", "", "none"
        ms = mem.get(aid, [])
        i = bisect.bisect_right(ms, (t, "￿")) - 1
        if i >= 0:
            lag_v = t - ms[i][0]
            if lag_v <= 60:
                mid, lag, link = ms[i][1], round(lag_v, 3), ("1s" if lag_v <= 1 else "60s")
        stop = o.get("stop_reason") if isinstance(o, dict) else ""
        cons.append([r["id"], aid, r["created_at"], pd, d.get("computerUseSessionId"), trig, stop or "",
                     mid, lag, link])
        c = day[(aid, pd)]
        c["consolidate_events"] += 1
        c[trig] += 1
        if link == "1s":
            c["linked_1s"] += 1
        if link in ("1s", "60s"):
            c["linked_60s"] += 1

    use = collections.Counter(x[7] for x in cons if x[7])
    with open(os.path.join(out, "consolidations.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["event_id", "agent_id", "created_at", "pt_date", "session_id", "trigger", "stop_reason",
                    "memory_id", "lag_s", "link", "memory_reused"])
        for x in cons:
            w.writerow(x + [int(bool(x[7]) and use[x[7]] > 1)])
    cols = ["consolidate_events", "called", "empty_output", "other", "pause_events", "pause_seconds_requested",
            "linked_1s", "linked_60s"]
    with open(os.path.join(out, "events_agent_day.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["agent_id", "pt_date"] + cols)
        for (aid, pd), c in sorted(day.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
            w.writerow([aid, pd] + [c[k] for k in cols])
    tr = collections.Counter(x[5] for x in cons)
    ln = collections.Counter(x[9] for x in cons)
    print(len(cons), "consolidations;", dict(tr), dict(ln), "reused memory rows:",
          sum(1 for v in use.values() if v > 1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
