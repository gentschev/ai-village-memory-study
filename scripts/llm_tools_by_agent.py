"""Per agent: tool names offered in its first and last llm_call of a day (structure only).
Usage: python -I scripts/llm_tools_by_agent.py <day.jsonl.zst> <agents.jsonl>"""
import io, json, sys
import zstandard
names = {json.loads(l)["id"]: json.loads(l)["name"] for l in open(sys.argv[2])}
first, last = {}, {}
with open(sys.argv[1], "rb") as fh:
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
        r = json.loads(line)
        inp = r["input"] if isinstance(r["input"], dict) else {}
        tools = inp.get("tools") or []
        if not tools:
            continue
        tn = []
        for t in tools:
            if isinstance(t, dict):
                tn.append(t.get("name") or (t.get("function") or {}).get("name") or
                          ",".join(f.get("name", "") for f in t.get("functionDeclarations") or t.get("function_declarations") or []) or t.get("type"))
        a = names.get(r.get("agent_id"), r.get("agent_id"))
        if a not in first or r["created_at"] < first[a][0]:
            first[a] = (r["created_at"], tn)
        if a not in last or r["created_at"] > last[a][0]:
            last[a] = (r["created_at"], tn)
for a in sorted(first, key=str):
    f, l = first[a], last[a]
    print(a, "| first", f[0][11:19], "pause" if any("pause" in str(x) for x in f[1]) else "NO PAUSE",
          "| last", l[0][11:19], "pause" if any("pause" in str(x) for x in l[1]) else "NO PAUSE")
