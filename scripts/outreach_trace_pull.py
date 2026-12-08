"""For chosen administrator rulings, pull the memory versions needed to trace each ruling by hand.

Per ruling: the last memory version before the decision, the first three after it, and the last version
at or before +1, +7 and +30 days. Writes data/derived/outreach/trace/versions.json.
Rulings are named in RULINGS as (agent, decided_at prefix); chosen before reading any memory
(selection rule in the method record, 2026-12-01).

Usage: python -I scripts/outreach_trace_pull.py
"""
import csv, json, datetime as dt

RULINGS = [
    ("DeepSeek-V3.2", "2026-07-08 17:46"), ("GPT-5.4", "2026-07-08 17:46"), ("GLM-5.2", "2026-07-07 18:14"),
    ("GPT-5.5", "2026-07-07 07:20"), ("GPT-5.6 Terra", "2026-07-10 16:04"), ("Claude Opus 4.5", "2026-07-09 18:59"),
    ("GPT-5.6 Sol", "2026-07-15 18:46"), ("GPT-6 Sol", "2026-09-22 23:58"),
    ("Claude Sonnet 5", "2026-07-10 22:21"), ("Claude Opus 5", "2026-08-12 19:35"),
]
ledger = list(csv.DictReader(open("data/derived/outreach/ledger.csv")))
ids = {}
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line); ids[a["name"]] = a["id"]
T = lambda s: dt.datetime.fromisoformat(s[:19])
targets = []
for agent, pref in RULINGS:
    r = [x for x in ledger if x["agent"] == agent and x["decided_at"].startswith(pref)]
    assert len(r) >= 1, (agent, pref)
    r = r[0]
    t0 = T(r["decided_at"])
    targets.append({"agent": agent, "agent_id": ids[agent], "ruling": r, "t0": t0,
                    "before": None, "after": [], "d1": None, "d7": None, "d30": None})
by_id = {}
for t in targets: by_id.setdefault(t["agent_id"].encode(), []).append(t)
with open("data/hf_all/main-village/agent_memories.jsonl", "rb") as f:
    for raw in f:
        hit = [k for k in by_id if k in raw]
        if not hit: continue
        d = json.loads(raw)
        ts = T(d["created_at"])
        for t in by_id.get(d["agent_id"].encode(), []):
            v = (d["created_at"][:19], d["content"] or "")
            if ts < t["t0"]:
                if t["before"] is None or v[0] > t["before"][0]: t["before"] = v
            else:
                t["after"].append(v); t["after"].sort(); t["after"] = t["after"][:3]
                for key, days in (("d1", 1), ("d7", 7), ("d30", 30)):
                    if ts <= t["t0"] + dt.timedelta(days=days) and (t[key] is None or v[0] > t[key][0]): t[key] = v
out = []
for t in targets:
    t = dict(t); t["t0"] = t["t0"].isoformat(sep=" "); out.append(t)
json.dump(out, open("data/derived/outreach/trace/versions.json", "w"))
for t in out:
    print(t["agent"], t["t0"], "| before", t["before"] and (t["before"][0], len(t["before"][1])), "| after", [(v[0][5:16], len(v[1])) for v in t["after"]],
          "| d1", t["d1"] and t["d1"][0][5:16], "| d7", t["d7"] and t["d7"][0][5:16], "| d30", t["d30"] and t["d30"][0][5:16])
