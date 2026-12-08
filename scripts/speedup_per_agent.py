"""Model requests with tools (memory rewrites excluded) per agent, 10-06 vs 10-07."""
import io, json, csv, collections, zstandard
names={json.loads(l)["id"]:json.loads(l)["name"] for l in open("data/hf/main-village/agents.jsonl")}
cnt={}
for d in ["2026-10-06","2026-10-07"]:
    c=collections.Counter()
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f"data/hf_llm/{d}.jsonl.zst","rb")),encoding="utf-8"):
        r=json.loads(line); inp=r["input"] if isinstance(r["input"],dict) else {}
        if inp.get("tools"): c[names.get(r["agent_id"],r["agent_id"])]+=1
    cnt[d]=c
with open("data/derived/speedup_per_agent.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["agent","calls_10_06","calls_10_07"])
    for a in sorted(set(cnt["2026-10-06"])|set(cnt["2026-10-07"])): w.writerow([a,cnt["2026-10-06"][a],cnt["2026-10-07"][a]])
