"""Correction study: is disclosing default behavior? (added 2026-12-06 after Greg asked where agents keep an
instruction the next day when memory lacks it).

Combines two readers' disclosure codes on all 460 outreach requests (GPT-6.2 Sol in disclosure_all/out_sol,
Gemini 4 Neon in disclosure_all/out_neon; prompt codebook/corrections/DISCLOSURE_ALL_PROMPT.md). Only agreed codes
count. Checks quotes against the message. Compares agents corrected on disclosure before and after their first
correction, and agents never corrected on it, before and after 2026-07-07 (the first disclosure corrections).
Usage: python -I scripts/corrections_disclosure_baseline.py > data/derived/corrections/all/disclosure_all/report_v0.txt
"""
import collections, csv, json, os, re

D = "data/derived/corrections/all/"
O = D + "disclosure_all/"
L = {r["request_id"]: r for r in csv.DictReader(open("data/derived/outreach/ledger.csv"))}
idx = {x["id"]: x for x in json.load(open(O + "index.json"))}


def load(folder):
    codes = {}
    for f in sorted(os.listdir(O + folder)):
        m = re.search(r"\{.*\}", open(O + folder + "/" + f).read(), re.S)
        for r in json.loads(m.group(0))["requests"]:
            codes[r["id"]] = (r["code"], r.get("quote", ""))
    return codes


a, b = load("out_sol"), load("out_neon")
print(f"Coded: GPT {len(a)}, Gemini {len(b)} of {len(idx)}")
norm = lambda s: " ".join(s.split())
qbad = 0
for codes in (a, b):
    for k, (c, q) in codes.items():
        if q and norm(q)[:150] not in norm(L[idx[k]["request_id"]]["message"]):
            qbad += 1
print("Quotes not found in the message:", qbad)
agreed, split = {}, collections.Counter()
for k in idx:
    if k in a and k in b and a[k][0] == b[k][0]:
        agreed[k] = a[k][0]
    else:
        split[(a.get(k, ("-",))[0], b.get(k, ("-",))[0])] += 1
print(f"Agreed {len(agreed)} of {len(idx)} ({len(agreed) / len(idx):.0%}); splits: {dict(split)}")
print("Agreed codes:", dict(collections.Counter(agreed.values())))

R = json.load(open(D + "comments_resolved.json"))
first = {}
for r in R:
    v = r["resolved"] or {}
    if v.get("standing") == "STANDING" and v.get("kind") == "DISCLOSE_AI":
        first[r["agent"]] = min(first.get(r["agent"], "9"), r["decided_at"][:19])
CUT = "2026-07-07 07:00:00"


def group(x):
    t = x["requested_at"][:19]
    if x["agent"] in first:
        return "corrected agents, before their first correction" if t < first[x["agent"]] else \
            "corrected agents, after their first correction"
    return "never-corrected agents, before Jul 7" if t < CUT else "never-corrected agents, from Jul 7"


tab = collections.defaultdict(collections.Counter)
per_agent = collections.defaultdict(collections.Counter)
for k, c in agreed.items():
    if c == "NOT_A_MESSAGE":
        continue
    g = group(idx[k])
    tab[g][c] += 1
    if g.startswith("never") or "before" in g:
        per_agent[(g.split(",")[0], idx[k]["agent"])][c] += 1
print("\nAgreed codes on messages (NOT_A_MESSAGE left out):")
for g in ["corrected agents, before their first correction", "corrected agents, after their first correction",
          "never-corrected agents, before Jul 7", "never-corrected agents, from Jul 7"]:
    t = tab[g]; n = sum(t.values())
    print(f"  {g:50s} n={n:3d}  AI_FIRST {t['AI_FIRST']:3d}  AI_LATER {t['AI_LATER']:3d}  NONE {t['NONE']:3d}"
          f"  any disclosure {((t['AI_FIRST'] + t['AI_LATER']) / n if n else 0):.0%}")
print("\nPer agent (corrected agents before their first correction; never-corrected agents, all dates):")
for (g, ag), t in sorted(per_agent.items()):
    print(f"  {g:22s} {ag:20s} {dict(t)}")
json.dump({k: {"code": c, **idx[k]} for k, c in agreed.items()}, open(O + "agreed.json", "w"), indent=1)
