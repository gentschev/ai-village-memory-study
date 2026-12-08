"""Which agents' requests contained a given organizer message on a day (exact-string lookup of a known
message, not a measure), and which chat room each agent spoke in that day.
Usage: python -I scripts/announcement_reach.py <day.jsonl.zst> <events.jsonl> <agents.jsonl> <date> "<exact text>" """
import collections, io, json, sys
import zstandard
day, ev, ag, date, needle = sys.argv[1:6]
names = {json.loads(l)["id"]: json.loads(l)["name"] for l in open(ag)}
seen, calls = {}, collections.Counter()
with open(day, "rb") as fh:
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
        r = json.loads(line); a = names.get(r.get("agent_id")); calls[a] += 1
        if a not in seen and needle in json.dumps(r.get("input"), ensure_ascii=False):
            seen[a] = r["created_at"][:19]
rooms = collections.defaultdict(collections.Counter)
for l in open(ev):
    x = json.loads(l)
    if not x["created_at"].startswith(date): continue
    d = x["data"]
    if d.get("actionType") in ("AGENT_TALK", "MOVE_TO_ROOM") and d.get("roomId"):
        rooms[names.get(d.get("agentId"))][d.get("roomId")[:8]] += 1
for a in sorted(calls, key=str):
    print(f"{a}: saw={seen.get(a, 'NO')} rooms_spoken={dict(rooms.get(a, {}))}")
