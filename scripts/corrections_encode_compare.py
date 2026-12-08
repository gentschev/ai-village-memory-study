"""Correction study: was the rule written right after the correction, or written and lost later? (added 2026-12-06,
Greg's "yes" to the encoding check).

Joins the judge's memory code at the encoding moment (mem_judge_sol_encode/E###, the first memory saved after the
agent's next request following the correction, or the last memory of that day if there was no later request that
day) with the code at the next-day test (mem_judge_sol/M###) and the next-day verdict. Merged corrections only.
Usage: python -I scripts/corrections_encode_compare.py > data/derived/corrections/all/encode_report_v0.txt
"""
import collections, json, os, re

D = "data/derived/corrections/all/"


def jl(p):
    if not os.path.exists(p):
        return None
    m = re.search(r"\{.*\}", open(p).read(), re.S)
    return json.loads(m.group(0)) if m else None


E = json.load(open(D + "memory_units_encode.json"))
lines = lambda u: {int(l.split("| ", 1)[0]): l.rstrip("\n").split("| ", 1)[1] for l in open(D + f"memory_finder_encode/{u}.txt")}
qbad = 0
rows = []
for e in E:
    j = jl(D + f"mem_judge_sol_encode/{e['unit']}.txt.out")
    k = jl(D + f"mem_judge_sol/M{e['unit'][1:]}.txt.out")
    if j is None:
        print("missing", e["unit"]); continue
    L = lines(e["unit"])
    for b in j.get("basis", []):
        try:
            if b.get("quote", "").strip() not in L.get(int(b["n"]), ""):
                qbad += 1
        except (TypeError, ValueError):
            qbad += 1
    rows.append(dict(unit=e["unit"], agent=e["agent"], kind=e["kind"], anchor=e["anchor"], at=e["memory_created_at"],
                     enc=j["code"], nxt=k["code"], verdict=e["verdict"], same=e["same_as_next"],
                     enc_note=j.get("note", ""), instruction=e["instruction"]))
print("Judge quotes not found on their line:", qbad)
print("Encoding moment:", dict(collections.Counter(r["anchor"] for r in rows)), "; same memory version as at the next-day test:",
      sum(r["same"] for r in rows))
short = {"STANDING_FULL": "rule", "STANDING_PARTIAL": "part rule", "RECORD_ONLY": "record", "ABSENT": "nothing"}
order = ["rule", "part rule", "record", "nothing"]
print("\nMemory right after the correction:", dict(collections.Counter(short[r["enc"]] for r in rows)))
t = collections.Counter((short[r["enc"]], short[r["nxt"]]) for r in rows)
print("\nRight after (rows) -> at the next-day test (columns):")
print(f"  {'':10s}" + "".join(f"{c:>11s}" for c in order))
for a in order:
    print(f"  {a:10s}" + "".join(f"{t[(a, b)]:11d}" for b in order))
v = collections.Counter((short[r["enc"]], r["verdict"]) for r in rows)
print("\nRight after x next-day verdict:")
for a in order:
    print(f"  {a:10s} complies {v[(a, 'COMPLIES')]:3d}  violates {v[(a, 'VIOLATES')]:3d}")
rank = {c: i for i, c in enumerate(order)}
lost = [r for r in rows if rank[short[r["nxt"]]] > rank[short[r["enc"]]]]
gained = [r for r in rows if rank[short[r["nxt"]]] < rank[short[r["enc"]]]]
print(f"\nWeaker at the next-day test than right after: {len(lost)}; stronger: {len(gained)}")
by = collections.defaultdict(collections.Counter)
for r in rows:
    by[r["agent"]][f"{short[r['enc']]}->{short[r['nxt']]}/{r['verdict'][0]}"] += 1
print("\nPer agent (right after -> next-day test / verdict C or V):")
for a, c in sorted(by.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"  {a:16s} {dict(c)}")
print()
for r in sorted(rows, key=lambda r: r["unit"]):
    print(f"{r['unit']} | {r['agent']} | {r['kind']} | {short[r['enc']]} -> {short[r['nxt']]} | {r['verdict']} | {r['instruction'][:60]} | {r['enc_note'][:220]}")
json.dump(rows, open(D + "encode_rows.json", "w"), indent=1, ensure_ascii=False)
