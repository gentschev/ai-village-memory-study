"""One row per turn for a date window: timing and structure only, for within-day analyses.

Columns: agent, session_id, created_at (UTC), pt_date, tool (bool), action (agent_action.action, the
scaffold's structured field, e.g. bash, mouse_move, screenshot; empty if none), text_len, reas_len
(-1 if no visible reasoning), session_first (bool: first turn of the session among rows read).
No text is stored and no words are matched.

Usage: .venv/bin/python -I scripts/turn_rows.py --start 2026-10-27 --end 2026-11-14 --out data/derived/turn_rows_nov.csv
"""
import argparse, csv, gzip, json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes  # noqa: E402

REPO = "datasets/aidigestorg/ai-village"
PT = ZoneInfo("America/Los_Angeles")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()

    def op(name):
        return gzip.open(fs.open(f"{REPO}/main-village/{name}.jsonl.gz", "rb"), "rt", encoding="utf-8")

    names = {json.loads(l)["id"]: json.loads(l)["name"] for l in op("agents") if l.strip()}
    sess = {}
    for l in op("computer_use_sessions"):
        if l.strip():
            r = json.loads(l)
            sess[r["id"]] = r["agent_id"]
    rows, first = [], {}
    n = 0
    for l in op("computer_use_turns"):
        n += 1
        if n % 500000 == 0:
            print("read", n, flush=True)
        if not l.strip():
            continue
        r = json.loads(l)
        ts = str(r.get("created_at") or "")
        if not (a.start <= ts[:10] <= a.end):
            continue
        sid = r.get("session_id")
        if sid not in sess:
            continue
        sh = shapes.inspect(r.get("agent_messages"))
        act = r.get("agent_action")
        action = act.get("action") if isinstance(act, dict) else ""
        dt = datetime.fromisoformat(ts.replace(" ", "T")[:26]).replace(tzinfo=timezone.utc)
        rows.append([names.get(sess[sid]), sid, ts, dt.astimezone(PT).date().isoformat(),
                     int(act is not None or sh.tool), action or "", len(sh.text),
                     len(sh.reas) if sh.reas else -1])
        if sid not in first or ts < first[sid]:
            first[sid] = ts
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["agent", "session_id", "created_at", "pt_date", "tool", "action", "text_len", "reas_len",
                    "session_first"])
        for row in rows:
            w.writerow(row + [int(first[row[1]] == row[2])])
    print("done", len(rows), "rows", flush=True)


if __name__ == "__main__":
    main()
