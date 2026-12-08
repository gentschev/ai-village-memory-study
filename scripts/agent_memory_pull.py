"""Pull every saved memory version of one agent in a date window (added 2026-12-06 for the correction study).

Streams data/hf_all/main-village/agent_memories.jsonl once, keeps the agent's rows with created_at in
[start, end), and writes them sorted by time as JSONL (created_at, chars, content) to the output file.
Usage: python -I scripts/agent_memory_pull.py "<agent name>" <start YYYY-MM-DD> <end YYYY-MM-DD> <out.jsonl>
"""
import json, sys

agent, start, end, out = sys.argv[1:5]
aid = None
for line in open("data/hf_all/main-village/agents.jsonl"):
    a = json.loads(line)
    if a["name"] == agent:
        aid = a["id"]
assert aid, agent
key = aid.encode()
rows = []
with open("data/hf_all/main-village/agent_memories.jsonl", "rb") as f:
    for raw in f:
        if key not in raw:
            continue
        d = json.loads(raw)
        if d["agent_id"] != aid or not (start <= d["created_at"][:10] < end):
            continue
        c = d["content"] or ""
        rows.append({"created_at": d["created_at"], "chars": len(c), "content": c})
rows.sort(key=lambda r: r["created_at"])
with open(out, "w") as w:
    for r in rows:
        w.write(json.dumps(r) + "\n")
print(f"{agent}: {len(rows)} versions {start} to {end} -> {out}")
