"""Correction study: combine the two context readers (GPT-6.2 Sol in context_calls/out_sol, Claude Sonnet 5.5 in
context_calls/claude) over every next-day test call (added 2026-12-06). Checks quotes against the packet. A carrier
kind counts for a packet when both readers name that kind with FULL or PARTIAL. Joins the memory code at the test and
the next-day verdict. Packets with several instructions are listed for reading by hand.
Usage: python -I scripts/corrections_context_combine.py > data/derived/corrections/all/context_calls/report_v0.txt
"""
import collections, json, os, re

D = "data/derived/corrections/all/"
C = D + "context_calls/"
G = json.load(open(C + "groups.json"))
U = {u["unit"]: u for u in json.load(open(D + "memory_units.json"))}


def jl(p):
    if not os.path.exists(p):
        return None
    m = re.search(r"\{.*\}", open(p).read(), re.S)
    return json.loads(m.group(0)) if m else None


norm = lambda s: " ".join(s.split())
qall = qbad = 0
rows = []
for g, units in G.items():
    txt = norm(open(C + f"prompts/{g}.txt").read())
    r = {}
    for name, path in (("sol", f"out_sol/{g}.txt.out"), ("claude", f"claude/{g}.json")):
        j = jl(C + path)
        if j is None:
            r[name] = None; continue
        kinds = collections.Counter()
        for p in j.get("places", []):
            qall += 1
            if norm(p.get("quote", ""))[:120] not in txt:
                qbad += 1
            if p.get("carries") in ("FULL", "PARTIAL"):
                kinds[p["kind"]] += 1
        r[name] = dict(kinds=set(kinds), follows=j.get("request_follows"), summary=j.get("summary", ""))
    both = (r["sol"]["kinds"] & r["claude"]["kinds"]) if r.get("sol") and r.get("claude") else set()
    either = (r["sol"]["kinds"] if r.get("sol") else set()) | (r["claude"]["kinds"] if r.get("claude") else set())
    multi = len({U[u]["instruction"] for u in units}) > 1
    rows.append(dict(packet=g, units=units, both=sorted(both), either=sorted(either), multi=multi,
                     follows=(r["sol"] or {}).get("follows"), follows_c=(r["claude"] or {}).get("follows"),
                     sol=(r["sol"] or {}).get("summary", ""), claude=(r["claude"] or {}).get("summary", "")))
print(f"Packets {len(rows)}; quotes checked {qall}, not found in the packet {qbad}")
dd = set(json.load(open(D + "dedup_instances.json")))
mem = {u: jl(D + f"mem_judge_sol/{u}.txt.out")["code"] for u in U}
tab = collections.Counter()
for r in rows:
    if r["multi"]:
        continue
    for u in r["units"]:
        if U[u]["instance"] not in dd:
            continue
        carrier = "outside memory (both readers)" if r["both"] else ("outside memory (one reader)" if r["either"] else "nothing outside memory")
        tab[(mem[u], carrier, U[u]["verdict"])] += 1
print("\nSingle-instruction packets: memory code at the test x carrier outside memory x verdict")
for k in sorted(tab):
    print(" ", k, tab[k])
print("\nAll packets:")
for r in rows:
    print(f"{r['packet']} {'MULTI ' if r['multi'] else ''}{[(u, U[u]['agent'], U[u]['verdict'], mem[u]) for u in r['units']]}")
    print(f"   both: {r['both']} | either: {r['either']} | request follows (sol/claude): {r['follows']}/{r['follows_c']}")
    print(f"   SOL: {r['sol'][:400]}")
    print(f"   CLAUDE: {r['claude'][:400]}")
json.dump(rows, open(C + "combined.json", "w"), indent=1, ensure_ascii=False)
