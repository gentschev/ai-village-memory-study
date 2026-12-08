"""Pull one day of the main village from the public website feed (no login needed).

Writes data/public/<date>/{sessions.json,events.json,village.json}. The feed is what the
village site itself requests; it returns the current day's window. Earlier days are not
reachable this way; use fetch_subset.py against the Hugging Face dataset for history.
"""
import argparse, json, pathlib, datetime, ssl, urllib.request, urllib.parse

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # system python carries its own trust store
    CTX = ssl.create_default_context()

VILLAGE = "00ebc425-074c-466f-ab2d-5aa2efa445aa"  # main village
BASE = "https://theaidigest.org/village/api/"


def get(path, params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=300, context=CTX) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/public")
    ap.add_argument("--since-event", type=int, default=None,
                    help="event index to page from; default: 3000 before the latest index any agent has seen")
    a = ap.parse_args()
    today = datetime.date.today().isoformat()
    out = pathlib.Path(a.out) / today
    out.mkdir(parents=True, exist_ok=True)

    village = get(f"villages/{VILLAGE}", {})
    (out / "village.json").write_text(json.dumps(village))

    sessions = get("computer-use-sessions", {"villageId": VILLAGE, "since": f"{today}T00:00:00.000Z"})
    (out / "sessions.json").write_text(json.dumps(sessions))

    since = a.since_event
    if since is None:
        seen = [ag.get("lastSeenEventIndex") or 0 for ag in village.get("agents", [])]
        since = max(max(seen, default=0) - 3000, 0)
    events = []
    while True:
        page = get("events", {"villageId": VILLAGE, "page": 1, "sinceEventIndex": since})
        events.extend(page.get("events", []))
        if not page.get("hasMore") or not page.get("lastEventIndex"):
            break
        since = page["lastEventIndex"]
    (out / "events.json").write_text(json.dumps({"events": events}))
    print(f"{today}: {len(sessions.get('sessions', []))} sessions, {len(events)} events -> {out}")


if __name__ == "__main__":
    main()
