"""Correction study: find the model call that wrote each next-day test request, for every merged test whose Pacific
day has a per-call log in data/hf_llm or data/hf_llm_dl (added 2026-12-06, Greg's yes to downloading the logs).

Picks the agent's last call at or before the request time (+10 s) whose output calls
request_approval_for_unsolicited_outreach, and checks that the first words of the ledger message appear in that output.
Writes data/derived/corrections/all/context_calls/raw/M###.json.
Usage: python -I scripts/corrections_context_calls_all.py
"""
import csv, datetime as dt, json, os, subprocess

D = "data/derived/corrections/all/"
OUT = D + "context_calls/raw/"
os.makedirs(OUT, exist_ok=True)
U = [u for u in json.load(open(D + "memory_units.json")) if u["instance"] in set(json.load(open(D + "dedup_instances.json")))]
L = {r["request_id"]: r for r in csv.DictReader(open("data/derived/outreach/ledger.csv"))}
ids = {json.loads(l)["name"]: json.loads(l)["id"] for l in open("data/hf_all/main-village/agents.jsonl")}
files = {}
for base in ("data/hf_llm/", "data/hf_llm_dl/main-village/llm_calls/"):
    for f in os.listdir(base):
        if f.endswith(".jsonl.zst"):
            files[f[:10]] = base + f
byday = {}
for u in U:
    if os.path.exists(OUT + u["unit"] + ".json"):
        continue
    day = (dt.datetime.fromisoformat(u["t"][:19]) - dt.timedelta(hours=7)).date().isoformat()
    if day in files:
        byday.setdefault(day, []).append(u)
    else:
        print(u["unit"], "no log for", day)
norm = lambda s: " ".join(s.replace("\\n", " ").split())
for day, us in sorted(byday.items()):
    want = {ids[u["agent"]]: [] for u in us}
    for u in us:
        want[ids[u["agent"]]].append(u)
    best = {u["unit"]: None for u in us}
    p = subprocess.Popen(["zstd", "-dc", files[day]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for line in p.stdout:
        head = line[:300]
        aid = next((a for a in want if a.encode() in head), None)
        if aid is None or b"request_approval_for_unsolicited_outreach" not in line:
            continue
        d = json.loads(line)
        if d["agent_id"] != aid:
            continue
        out = json.dumps(d.get("output"), ensure_ascii=False)
        if "request_approval_for_unsolicited_outreach" not in out:
            continue
        for u in want[aid]:
            t = dt.datetime.fromisoformat(u["t"][:19]) + dt.timedelta(seconds=10)
            ct = dt.datetime.fromisoformat(d["created_at"][:19])
            if ct <= t and (best[u["unit"]] is None or d["created_at"] > best[u["unit"]][0]):
                best[u["unit"]] = (d["created_at"], d)
    p.wait()
    for u in us:
        b = best[u["unit"]]
        if b is None:
            print(u["unit"], day, "NOT FOUND"); continue
        msg = norm(L[u["request_id"]]["message"])[:50]
        ok = msg[:30] in norm(json.dumps(b[1].get("output"), ensure_ascii=False))
        json.dump(b[1], open(OUT + u["unit"] + ".json", "w"))
        print(u["unit"], u["agent"], day, "call", b[0][:19], "request", u["t"][:19], "message match" if ok else "MESSAGE NOT MATCHED")
