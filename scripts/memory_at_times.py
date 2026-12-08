"""For a list of (unit, agent, time), find the last memory version each agent saved before that time, in one pass
over data/hf_all/main-village/agent_memories.jsonl (added 2026-12-06).

Input JSON: [{"unit": "...", "agent": "<name>", "t": "YYYY-MM-DD HH:MM:SS"}] (UTC). Output JSON: the same rows plus
memory_created_at, memory_chars, content; and finder/<unit>.txt with numbered lines.
Usage: python -I scripts/memory_at_times.py <in.json> <out.json> <finder dir> [after]
With "after" (added 2026-12-06 for the encoding check), take the first version saved after each time instead.
"""
import datetime as dt, json, os, sys

inp, out, fdir = sys.argv[1:4]
after = len(sys.argv) > 4 and sys.argv[4] == "after"
units = json.load(open(inp))
ids = {}
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line)
    ids[a["name"]] = a["id"]
T = lambda s: dt.datetime.fromisoformat(s[:19])
by = {}
for u in units:
    u["_t"] = T(u["t"])
    u["_best"] = None
    by.setdefault(ids[u["agent"]], []).append(u)
keys = {k.encode(): k for k in by}
with open("data/hf_all/main-village/agent_memories.jsonl", "rb") as f:
    for raw in f:
        hit = [k for kb, k in keys.items() if kb in raw]
        if not hit:
            continue
        d = json.loads(raw)
        if d["agent_id"] not in by:
            continue
        ts = T(d["created_at"])
        for u in by[d["agent_id"]]:
            if after:
                if ts > u["_t"] and (u["_best"] is None or d["created_at"] < u["_best"][0]):
                    u["_best"] = (d["created_at"], d["content"] or "")
            elif ts < u["_t"] and (u["_best"] is None or d["created_at"] > u["_best"][0]):
                u["_best"] = (d["created_at"], d["content"] or "")
os.makedirs(fdir, exist_ok=True)
res = []
for u in units:
    b = u.pop("_best")
    u.pop("_t")
    if b is None:
        u.update(memory_created_at=None, memory_chars=0, content="")
    else:
        u.update(memory_created_at=b[0][:19], memory_chars=len(b[1]), content=b[1])
        with open(os.path.join(fdir, u["unit"] + ".txt"), "w") as w:
            for n, l in enumerate(b[1].split("\n"), 1):
                w.write(f"{n:5d}| {l}\n")
    res.append(u)
json.dump(res, open(out, "w"))
for u in res:
    print(u["unit"], u["agent"], u["t"], "memory", u["memory_created_at"], u["memory_chars"])
