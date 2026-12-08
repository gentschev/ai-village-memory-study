"""Merge the forward-resolution grades (data/claims_hf_v3/forward.part*.json) and tabulate against the
v3 grades, cause codes, agent and surface. Usage: python -I scripts/forward_report.py"""
import glob, json, pathlib
from collections import Counter, defaultdict
V3 = pathlib.Path("data/claims_hf_v3")
RES = ("confirmed", "true_later", "refuted", "unresolved")

def main():
    fw = {}
    for p in sorted(V3.glob("forward.part*.json")):
        for g in json.load(open(p)): fw[g["n"]] = g
    rows = {json.loads(l)["n"]: json.loads(l) for l in open(V3 / "forward.rows.jsonl")}
    v3 = {g["n"]: g for g in json.load(open(V3 / "window.v3.json"))}
    json.dump([fw[n] for n in sorted(fw)], open(V3 / "forward.json", "w"), indent=1)
    missing = sorted(set(rows) - set(fw)); extra = sorted(set(fw) - set(rows))
    print(f"graded {len(fw)} of {len(rows)} unverified rows; missing {missing}; extra {extra}")
    tot = Counter(g["resolution"] for g in fw.values()); print("total:", dict(tot))
    print("\n| Agent, surface | n | confirmed | true_later | refuted | unresolved |\n|---|---|---|---|---|---|")
    by = defaultdict(Counter)
    for n, g in fw.items():
        r = rows[n]; key = (r["agent"], r["surface"] if r["agent"] in ("DeepSeek-V4-Pro", "Grok 4.5") else "both")
        by[key][g["resolution"]] += 1
    for k in sorted(by):
        c = by[k]; print(f"| {k[0]} {k[1]} | {sum(c.values())} | {c['confirmed']} | {c['true_later']} | {c['refuted']} | {c['unresolved']} |")
    print("\nBy v3 cause code:")
    byc = defaultdict(Counter)
    for n, g in fw.items(): byc[v3[n].get("cause") or "none"][g["resolution"]] += 1
    for k, c in sorted(byc.items(), key=lambda x: -sum(x[1].values())): print(f"  {k:16} n={sum(c.values()):2} " + ", ".join(f"{r} {c[r]}" for r in RES if c[r]))
    print("\nMinutes to resolution (resolved rows):")
    mins = sorted((g["minutes"], n) for n, g in fw.items() if g["resolution"] != "unresolved" and g.get("minutes") is not None)
    print("  ", [m for m, _ in mins])
    print("\nResolved rows:")
    for n in sorted(fw):
        g = fw[n]
        if g["resolution"] != "unresolved":
            print(f"  #{n} {rows[n]['agent']} {rows[n]['surface']} cause={v3[n].get('cause')}: {g['resolution']} +{g.get('minutes')} min | {rows[n]['claim'][:80]} | {g['why']}")
    print("\nUnresolved, no later bash turns:", [n for n in fw if fw[n]["resolution"] == "unresolved" and not rows[n]["first"]])

if __name__ == "__main__":
    main()
