"""Time paused per agent per Pacific day, capped so that it cannot exceed the working day.
Added 2026-12-04, after the requested-seconds measure in events_daily.py was found to count overnight pauses
(an agent that worked all day and asked for a 16-hour pause at the close showed as paused for 100% of the day).

For each PAUSE event between 9:00 and 17:00 Pacific (the village's working hours):
  requested   the seconds the call asked for
  capped      min(requested, seconds to the agent's next logged event that day, seconds to 17:00)
The events table logs pauses, consolidations, chat and a few other actions, not ordinary tool turns, so a pause cut
short by a chat message and followed by tool work would still be counted at its requested length up to the next
logged event. scripts/pause_time_check.py tests this on 14,717 pauses of 11-05 to 11-13, where turn times are on
hand: the time to the agent's next turn was under 0.8 of the capped time for none of them, and capped and observed
shares of the day correlate 0.99 across agent-days. So capped time is close to time actually paused, a little below
it. Not counted: a pause that begins before 9:00 and runs into the working day.

Output: <out_dir>/pause_agent_day.csv  agent_id, pt_date, pause_calls, requested_s, capped_s
Usage: python -I scripts/pause_time.py data/hf_all/main-village/events.jsonl data/derived/events"""
import collections, csv, json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
LO, HI = "2026-09-01", "2026-11-23"
OPEN_H, CLOSE_H = 9, 17


def main(events_path, out):
    ev = collections.defaultdict(list)  # (agent, day) -> [(time, seconds or None)]
    for line in open(events_path):
        r = json.loads(line)
        ts = str(r["created_at"])
        if not ("2026-08-31" <= ts[:10] <= "2026-11-25"):
            continue
        d = r.get("data") or {}
        aid = d.get("agentId")
        if not aid:
            continue
        dt = datetime.fromisoformat(ts.replace(" ", "T")[:26]).replace(tzinfo=timezone.utc).astimezone(PT)
        day = dt.date().isoformat()
        if not (LO <= day <= HI):
            continue
        s = None
        if d.get("actionType") == "PAUSE":
            try:
                s = float(d.get("seconds") or 0)
            except ValueError:
                s = 0.0
        ev[(aid, day)].append((dt, s))
    rows = []
    for (aid, day), x in sorted(ev.items()):
        x.sort(key=lambda t: t[0])
        n = req = cap = 0
        for i, (dt, s) in enumerate(x):
            if s is None or not (OPEN_H <= dt.hour < CLOSE_H):
                continue
            close = dt.replace(hour=CLOSE_H, minute=0, second=0, microsecond=0)
            lim = (close - dt).total_seconds()
            if i + 1 < len(x):
                lim = min(lim, (x[i + 1][0] - dt).total_seconds())
            n += 1
            req += s
            cap += max(0.0, min(s, lim))
        if n:
            rows.append((aid, day, n, int(req), int(cap)))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "pause_agent_day.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["agent_id", "pt_date", "pause_calls", "requested_s", "capped_s"])
        w.writerows(rows)
    print(f"agent-days with a pause call {len(rows)}; pause calls {sum(r[2] for r in rows)}; "
          f"requested {sum(r[3] for r in rows) / 3600:,.0f} h, capped {sum(r[4] for r in rows) / 3600:,.0f} h")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
