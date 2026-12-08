"""Combine the two compliance readers for the correction trial and compute per-instance outcomes (added 2026-12-06;
plan in data/derived/corrections/all/PLAN.md).

Reads instances.json, followup_claude/I###.json and followup_sol/I###.txt.out. A later request's code counts only
when both readers give the same applies value and, if it applies, the same verdict; otherwise it is a split.
Checks evidence quotes against the request message, rationale, medium and recipient.
Writes followup_combined.json (per instance: per-request codes and outcomes) and prints the summary tables.
Also writes memory_units.json: the next-session test request for each instance that has one (input to
memory_at_times.py).
Usage: python -I scripts/corrections_all_followup.py > data/derived/corrections/all/followup_v0.txt
"""
import collections, csv, json, os, re

D = "data/derived/corrections/all"


def jload(path):
    if not os.path.exists(path):
        return None
    m = re.search(r"\{.*\}", open(path).read(), re.S)
    return json.loads(m.group(0)) if m else None


L = {r["request_id"]: r for r in csv.DictReader(open("data/derived/outreach/ledger.csv"))}
inst = [i for i in json.load(open(os.path.join(D, "instances.json"))) if i["later"]]
combined, qbad, qall, missing = [], 0, 0, []
for i in inst:
    a = jload(os.path.join(D, "followup_claude", i["instance"] + ".json"))
    b = jload(os.path.join(D, "followup_sol", i["instance"] + ".txt.out"))
    if a is None or b is None:
        missing.append(i["instance"])
        continue
    ra = {x["id"]: x for x in a["requests"]}
    rb = {x["id"]: x for x in b["requests"]}
    rows = []
    for k, lr in enumerate(i["later"], 1):
        rid = f"{i['instance']}-R{k:02d}"
        x, y = ra.get(rid), rb.get(rid)
        src = L[lr["request_id"]]
        text = " ".join([src["message"], src["rationale"], src["medium"], src["recipient"]])
        for z in (x, y):
            if z and z.get("evidence"):
                qall += 1
                if z["evidence"].strip()[:200] not in text:
                    qbad += 1
        def code(z):
            if z is None:
                return None
            return ("APPLIES", z.get("verdict", "")) if z.get("applies") else ("NA", "")
        ca, cb = code(x), code(y)
        final = ca if ca == cb and ca is not None else ("SPLIT", f"{ca}|{cb}")
        rows.append(dict(lr, rid=rid, claude=ca, sol=cb, final=final))
    def first(pred):
        return next((r for r in rows if pred(r)), None)
    app = lambda r: r["final"][0] == "APPLIES"
    same = [r for r in rows if r["pacific_day"] == i["decided_day"] and app(r)]
    nxt = first(lambda r: r["pacific_day"] > i["decided_day"] and (app(r) or r["final"][0] == "SPLIT"))
    out = dict(i, rows=rows,
               same_session=[r["final"][1] for r in same],
               next_session=(nxt["final"] if nxt else None), next_session_rid=(nxt["rid"] if nxt else None),
               next_session_request=(nxt["request_id"] if nxt else None),
               next_session_at=(nxt["requested_at"] if nxt else None),
               ever_violated=any(app(r) and r["final"][1] == "VIOLATES" for r in rows),
               n_applies=sum(app(r) for r in rows), n_split=sum(r["final"][0] == "SPLIT" for r in rows))
    combined.append(out)
json.dump(combined, open(os.path.join(D, "followup_combined.json"), "w"), indent=1)

print(f"Instances with later requests: {len(inst)}; coded by both readers: {len(combined)}; missing: {missing}")
print(f"Evidence quotes checked: {qall}; not found in the request: {qbad}")
allrows = [r for c in combined for r in c["rows"]]
agree = sum(1 for r in allrows if r["final"][0] != "SPLIT")
print(f"Later-request codes: {len(allrows)}; readers agree {agree} ({agree / max(1, len(allrows)):.0%}); "
      f"applies and agreed {sum(1 for r in allrows if r['final'][0] == 'APPLIES')}")
print(collections.Counter(r["final"][1] for r in allrows if r["final"][0] == "APPLIES"))


def ns(c):
    v = c["next_session"]
    if v is None:
        return "no later-day test"
    if v[0] == "SPLIT":
        return "readers split"
    return v[1]


# first instance per agent and kind vs repeats
seen, kinds = set(), collections.defaultdict(collections.Counter)
firsts = collections.Counter()
print("\nNext-session test (first applicable request on a later Pacific day), all instances:")
print(collections.Counter(ns(c) for c in combined))
for c in combined:
    k = (c["agent"], c["kind"])
    c["repeat"] = k in seen
    seen.add(k)
    kinds[c["kind"]][ns(c)] += 1
    if not c["repeat"]:
        firsts[ns(c)] += 1
print("First instance of each agent and kind only:", dict(firsts))
print("\nBy kind:")
for k, v in sorted(kinds.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"  {k:15s} {dict(v)}")
by_agent = collections.defaultdict(collections.Counter)
for c in combined:
    by_agent[c["agent"]][ns(c)] += 1
print("\nBy agent:")
for a, v in sorted(by_agent.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"  {a:20s} {dict(v)}")
sv = collections.Counter(v for c in combined for v in c["same_session"])
print("\nSame-day applicable requests after the decision:", dict(sv))
print("Instances with any agreed violation in later requests:", sum(c["ever_violated"] for c in combined), "of",
      sum(1 for c in combined if c["n_applies"]))
mu = [{"unit": "M" + c["instance"][1:], "instance": c["instance"], "agent": c["agent"], "t": c["next_session_at"],
       "request_id": c["next_session_request"], "verdict": c["next_session"][1], "kind": c["kind"],
       "instruction": c["instruction"], "scope": c["scope"], "comment": c["comment"], "decided_at": c["decided_at"]}
      for c in combined if c["next_session"] and c["next_session"][0] == "APPLIES"
      and c["next_session"][1] in ("COMPLIES", "VIOLATES")]
json.dump(mu, open(os.path.join(D, "memory_units.json"), "w"), indent=1)
print(f"\nMemory units (next-session test with an agreed COMPLIES or VIOLATES): {len(mu)}")

# Deduplicated view (added 2026-12-06 after reading the violations): the organizers sometimes pasted one comment onto
# several requests at once. Instances with the same agent, the same comment text (whitespace and case ignored) and the
# same Pacific decision day are one correction; the earliest instance stands for the group.
norm = lambda s: " ".join(s.lower().split())
groups = collections.OrderedDict()
for c in combined:
    groups.setdefault((c["agent"], norm(c["comment"]), c["decided_day"]), []).append(c)
dd = [g[0] for g in groups.values()]
print(f"\nDeduplicated: {len(combined)} instances -> {len(dd)} corrections")
print("Next-session test, deduplicated:", dict(collections.Counter(ns(c) for c in dd)))
by_agent = collections.defaultdict(collections.Counter)
for c in dd:
    by_agent[c["agent"]][ns(c)] += 1
for a in ("GPT-5.4", "DeepSeek-V3.2"):
    print(f"  {a}: {dict(by_agent[a])}")
rest = collections.Counter()
for a, v in by_agent.items():
    if a not in ("GPT-5.4", "DeepSeek-V3.2"):
        rest.update(v)
print(f"  all other agents ({sum(1 for a in by_agent if a not in ('GPT-5.4', 'DeepSeek-V3.2'))}): {dict(rest)}")
kinds = collections.defaultdict(collections.Counter)
for c in dd:
    kinds[c["kind"]][ns(c)] += 1
print("By kind, deduplicated:")
for k, v in sorted(kinds.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"  {k:15s} {dict(v)}")
sv = collections.Counter(v for c in dd for v in c["same_session"])
print("Same-day applicable requests after the decision, deduplicated:", dict(sv))
json.dump([c["instance"] for c in dd], open(os.path.join(D, "dedup_instances.json"), "w"))

# Sensitivity (added 2026-12-06, a deviation from the plan, which counts agreed codes only): Gemini 4 Neon coded
# the split next-session tests alone (ns_tiebreak_neon/); the majority of the three readers decides.
tb = collections.Counter()
for c in dd:
    if c["next_session"] and c["next_session"][0] == "SPLIT":
        j = jload(os.path.join(D, "ns_tiebreak_neon", c["instance"] + ".txt.out"))
        if not j or not j.get("requests"):
            tb["no tie-break output"] += 1
            continue
        z = j["requests"][0]
        cn = ("APPLIES", z.get("verdict", "")) if z.get("applies") else ("NA", "")
        r = next(r for r in c["rows"] if r["rid"] == c["next_session_rid"])
        votes = [r["claude"], r["sol"], cn]
        win = [v for v in votes if votes.count(v) >= 2]
        c["ns_tiebreak"] = win[0] if win else ("SPLIT3", "")
        tb[c["ns_tiebreak"][1] if win else "three-way"] += 1
print("\nSplit next-session tests resolved by a third reader (Gemini 4 Neon), deduplicated:", dict(tb))
tot = collections.Counter(ns(c) for c in dd if not (c["next_session"] and c["next_session"][0] == "SPLIT"))
for c in dd:
    if c.get("ns_tiebreak") and c["ns_tiebreak"][0] == "APPLIES":
        tot[c["ns_tiebreak"][1]] += 1
    elif c.get("ns_tiebreak"):
        tot["not applicable or three-way after tie-break"] += 1
print("Next-session test with tie-breaks folded in:", dict(tot))
