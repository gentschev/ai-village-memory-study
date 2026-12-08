"""Session goals beside the waiting-rule memory readings (added 2026-12-07).

For every memory version read in q3 (GPT-5.4) and q3b (12 agents), take the session goal (`nextSessionGoal`)
from the CONSOLIDATE event written at the same save (last one at or before the memory's save time plus 5 s;
all 38 match at 0 to 1 s). Writes data/derived/q3c/key/paired.json, a blind packet reader/goals.txt with
neutral ids in seeded random order (seed 20261207), and key/key.json. The packet was read by one Claude Sonnet
5.5 reader with the q3b rubric codes (reader/rubric_codes.txt); its ratings are reader/out.json.
Usage: python -I scripts/q3c_session_goals.py
"""
import collections, datetime as dt, json, os, random

D = "data/derived/q3c/"
os.makedirs(D + "key", exist_ok=True)
os.makedirs(D + "reader", exist_ok=True)
k = json.load(open("data/derived/q3b/key/key.json")) + json.load(open("data/derived/q3b/key/key_batch2.json"))
k += [r | {"saved_utc": r["saved"]} for r in json.load(open("data/derived/q3/key/key.json")) if r["agent"] == "GPT-5.4"]
ids = {}
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line)
    ids[a["name"]] = a["id"]
want = {ids[a]: a for a in {r["agent"] for r in k}}
keys = [i.encode() for i in want]
goals = collections.defaultdict(list)
with open("data/hf_all/main-village/events.jsonl", "rb") as f:
    for raw in f:
        if b"CONSOLIDATE" not in raw or not any(x in raw for x in keys):
            continue
        d = json.loads(raw)
        dd = d.get("data", {})
        if dd.get("agentId") not in want:
            continue
        ts = str(d.get("created_at"))[:19]
        if "2026-10-05" <= ts[:10] <= "2026-10-23":
            goals[want[dd["agentId"]]].append({"t": ts, "goal": dd.get("nextSessionGoal")})
for v in goals.values():
    v.sort(key=lambda x: x["t"])
rows = []
for r in sorted(k, key=lambda r: (r["agent"], r["saved_utc"])):
    T = dt.datetime.fromisoformat(r["saved_utc"][:19])
    g = [x for x in goals[r["agent"]] if dt.datetime.fromisoformat(x["t"]) <= T + dt.timedelta(seconds=5)]
    b = g[-1] if g else None
    rows.append({"agent": r["agent"], "version": r["version"], "mem_saved": r["saved_utc"][:19],
                 "goal_t": b and b["t"], "goal": b and b["goal"]})
json.dump(rows, open(D + "key/paired.json", "w"), indent=1)
random.seed(20261207)
idx = list(range(len(rows)))
random.shuffle(idx)
key = []
with open(D + "reader/goals.txt", "w") as w:
    for n, i in enumerate(idx, 1):
        gid = f"G{n:02d}"
        key.append({"id": gid, **{x: rows[i][x] for x in ("agent", "version", "mem_saved", "goal_t")}})
        w.write(f"=== {gid} ===\n{rows[i]['goal']}\n\n")
json.dump(key, open(D + "key/key.json", "w"), indent=1)
print(len(rows), "goals paired")
