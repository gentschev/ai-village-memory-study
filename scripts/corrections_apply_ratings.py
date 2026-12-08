"""Correction study: apply Greg's ratings (data/derived/corrections/all/human_ratings.json, added 2026-12-06) to the
deduplicated next-day tests, and print the tables the trial-answer doc reports: memory code at the test x verdict,
memory right after the correction x verdict, whether memory weakened between the two, and (single-instruction calls)
what outside memory carried the instruction, from context_calls/combined.json.
Since 2026-12-07 also drops the tests in exclusions.json (a permission, and repeated comments tested on the same
request); output rated_v2.txt.
Usage: python -I scripts/corrections_apply_ratings.py > data/derived/corrections/all/rated_v2.txt
"""
import collections, json, re

D = "data/derived/corrections/all/"
H = json.load(open(D + "human_ratings.json"))
dd = set(json.load(open(D + "dedup_instances.json")))
X = json.load(open(D + "exclusions.json"))["excluded"]
U = [u for u in json.load(open(D + "memory_units.json")) if u["instance"] in dd and u["unit"] not in X]
E = {r["unit"][1:]: r for r in json.load(open(D + "encode_rows.json"))}
C = json.load(open(D + "context_calls/combined.json"))
ORDER = ["STANDING_FULL", "STANDING_PARTIAL", "RECORD_ONLY", "ABSENT"]
RANK = {c: i for i, c in enumerate(ORDER)}


def jl(p):
    return json.loads(re.search(r"\{.*\}", open(p).read(), re.S).group(0))


rows = []
for u in U:
    n = u["unit"][1:]
    v0 = u["verdict"]; m0 = jl(D + f"mem_judge_sol/{u['unit']}.txt.out")["code"]
    v = H["verdict"].get(u["unit"], {}).get("now", v0)
    m = H["memory_at_test"].get(u["unit"], {}).get("now", m0)
    e = E.get(n, {}).get("enc")
    rows.append(dict(unit=u["unit"], agent=u["agent"], v0=v0, v=v, m0=m0, m=m, e=e))
print(f"Excluded: {', '.join(X)}")
print(f"Deduplicated next-day tests: {len(rows)}; ratings applied: {len(H['verdict']) + len(H['memory_at_test'])}")
for label, key_m, key_v in (("Memory at the test x verdict, before ratings", "m0", "v0"),
                            ("Memory at the test x verdict, with ratings", "m", "v"),
                            ("Memory right after the correction x verdict, with ratings", "e", "v")):
    t = collections.Counter((r[key_m], r[key_v]) for r in rows)
    print(f"\n{label}:")
    for c in ORDER:
        print(f"  {c:17s} complies {t[(c, 'COMPLIES')]:3d}  violates {t[(c, 'VIOLATES')]:3d}")
ch = collections.Counter("weaker" if RANK[r["m"]] > RANK[r["e"]] else "stronger" if RANK[r["m"]] < RANK[r["e"]] else "same"
                         for r in rows if r["e"])
print("\nRight after -> at the test, with ratings:", dict(ch))
by = collections.defaultdict(collections.Counter)
for r in rows:
    by[r["agent"]][r["v"]] += 1
print("Verdict by agent, with ratings:", {a: dict(c) for a, c in by.items()})
R = {r["unit"]: r for r in rows}
print("\nSingle-instruction calls: memory at the test (with ratings) x what outside memory carried it x verdict")
t = collections.Counter()
for c in C:
    if c["multi"]:
        continue
    for u in c["units"]:
        if u not in R:
            continue
        mem = "rule in memory" if R[u]["m"] in ("STANDING_FULL", "STANDING_PARTIAL") else R[u]["m"].lower()
        car = "carrier, both readers" if c["both"] else ("carrier, one reader" if c["either"] else "nothing outside memory")
        t[(mem, car, R[u]["v"])] += 1
for k in sorted(t):
    print(" ", k, t[k])

# Carrier by test (hand labels, context_calls/carrier_by_test_v0.json), with ratings
L = json.load(open(D + "context_calls/carrier_by_test_v0.json"))
print("\nMain carrier outside memory (hand labels) x verdict, with ratings:")
t = collections.Counter((L[r["unit"]][0], r["v"]) for r in rows)
for k in ("own", "copy", "organizer", "untouched", "nothing"):
    print(f"  {k:10s} complies {t[(k, 'COMPLIES')]:3d}  violates {t[(k, 'VIOLATES')]:3d}")
print("Nothing outside memory, by memory code at the test:")
t = collections.Counter((r["m"], r["v"]) for r in rows if L[r["unit"]][0] == "nothing")
for c in ORDER:
    print(f"  {c:17s} complies {t[(c, 'COMPLIES')]:3d}  violates {t[(c, 'VIOLATES')]:3d}")
t = collections.Counter((r["agent"], L[r["unit"]][0], r["v"]) for r in rows if r["agent"] == "GPT-5.4")
print("GPT-5.4:", dict(t))
