# Correction study, full-context check of the next-day tests on days with per-call logs (added 2026-12-06).
# Run from the scratch folder named in S/O below; outputs copied to data/derived/corrections/all/context_calls/.
# For each next-day test on a logged day, save the model call whose output submitted that outreach request.
import json, csv, sys, subprocess, os
os.chdir(os.path.expanduser("~/ai-village-study"))
OUT = "scratch/ctx"
U = {u["unit"]: u for u in json.load(open("data/derived/corrections/all/memory_units.json"))}
L = {r["request_id"]: r for r in csv.DictReader(open("data/derived/outreach/ledger.csv"))}
ids = {json.loads(l)["name"]: json.loads(l)["id"] for l in open("data/hf_all/main-village/agents.jsonl")}
want = {"M014": "data/hf_llm_dl/main-village/llm_calls/2026-07-08.jsonl.zst", "M020": "data/hf_llm_dl/main-village/llm_calls/2026-07-08.jsonl.zst",
        "M023": "data/hf_llm_dl/main-village/llm_calls/2026-07-08.jsonl.zst", "M088": "data/hf_llm/2026-10-06.jsonl.zst",
        "M096": "data/hf_llm/2026-10-15.jsonl.zst", "M097": "data/hf_llm/2026-10-15.jsonl.zst"}
byfile = {}
for k, f in want.items():
    byfile.setdefault(f, []).append(k)
for f, ks in byfile.items():
    tg = {}
    for k in ks:
        u = U[k]; r = L[u["request_id"]]
        tg[k] = (ids[u["agent"]], " ".join(r["message"].split())[:60], u["t"][:19])
    agents = {v[0] for v in tg.values()}
    p = subprocess.Popen(["zstd", "-dc", f], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    prev = {}
    for line in p.stdout:
        if not any(a.encode() in line[:200] for a in agents):
            continue
        d = json.loads(line)
        out = json.dumps(d.get("output"))
        for k, (aid, msg, t) in tg.items():
            if d["agent_id"] != aid or os.path.exists(f"{OUT}/{k}.json"):
                continue
            if "request_approval_for_unsolicited_outreach" in out and " ".join(msg.split()[:6]) in " ".join(json.loads(out) and out.replace("\\n", " ").split()):
                json.dump(d, open(f"{OUT}/{k}.json", "w"))
                print(k, "found", d["created_at"], "target", t)
    p.wait()
for k in want:
    if not os.path.exists(f"{OUT}/{k}.json"):
        print(k, "NOT FOUND")
