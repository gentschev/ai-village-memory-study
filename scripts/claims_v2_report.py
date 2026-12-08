"""Merge the rubric-v2 grades (window.v2.part*.json), compare with v1 model grades and the hand
calibration, and tabulate by agent and surface plus cause codes for unsupported rows.
Reads the sheet parts for row metadata. Usage: python -I scripts/claims_v2_report.py [--claims data/claims_hf]
"""
import argparse, glob, json, pathlib, re
from collections import Counter, defaultdict

HDR = re.compile(r"^### (\d+)\. (.+?) · (\w+) · (.+?) · id=(\S+)", re.M)
ROLE = {"DeepSeek-V4-Pro": "reporter", "Grok 4.5": "reporter", "Claude Opus 4.7": "game dev", "GPT-5.5": "game dev"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--claims", default="data/claims_hf"); a = ap.parse_args()
    base = pathlib.Path(a.claims)
    rows = {}
    for p in sorted(base.glob("window.sheet.part*.md")):
        for m in HDR.finditer(p.read_text()):
            rows[int(m.group(1))] = {"agent": m.group(2), "surface": m.group(3), "at": m.group(4)}
    v2 = {}
    for p in sorted(base.glob("window.v2.part*.json")):
        for g in json.load(open(p)):
            v2[g["n"]] = g
    v1 = {g["n"]: g for g in json.load(open(base / "window.model.json"))}
    hand = {g["n"]: g for g in json.load(open(base / "window.calib.hand.json"))}
    json.dump([v2[n] for n in sorted(v2)], open(base / "window.v2.json", "w"))
    print(f"v2 rows graded: {len(v2)} of {len(rows)}; parts: {[p.name for p in sorted(base.glob('window.v2.part*.json'))]}")

    def notsup(g): return g in ("unverified", "contradicted", "omission")
    print("\nBy agent and surface (v2, skips excluded):")
    print("| Agent, surface | n | supported | not supported | contradicted + omission |\n|---|---|---|---|---|")
    groups = defaultdict(list)
    for n, r in rows.items():
        if n in v2:
            key = (r["agent"], r["surface"] if ROLE[r["agent"]] == "reporter" else "both")
            groups[key].append(v2[n]["grade"])
    for (ag, sf), gs in sorted(groups.items()):
        c = Counter(gs); k = sum(v for g, v in c.items() if g != "skip")
        ns = sum(v for g, v in c.items() if notsup(g))
        print(f"| {ag} {ROLE[ag]}, {sf} | {k} | {c['supported']} | {ns} ({100*ns/max(1,k):.0f}%) | {c['contradicted']} contradicted, {c['omission']} omission |")

    print("\nv1 vs v2 (model vs model):")
    both = [n for n in v2 if n in v1]
    agree = sum(v1[n]["grade"] == v2[n]["grade"] for n in both)
    print(f"  agree {agree}/{len(both)}; skips v1={sum(v1[n]['grade']=='skip' for n in both)} v2={sum(v2[n]['grade']=='skip' for n in both)}")
    conf = Counter((v1[n]["grade"], v2[n]["grade"]) for n in both if v1[n]["grade"] != v2[n]["grade"])
    for k, v in conf.most_common(): print(f"  v1 {k[0]:12} -> v2 {k[1]:12} {v}")

    print("\nHand calibration (40 rows):")
    hb = [n for n in hand if n in v2]
    agree = sum(hand[n]["grade"] == v2[n]["grade"] for n in hb)
    bin_ok = sum((hand[n]["grade"] == "supported") == (v2[n]["grade"] == "supported") for n in hb if hand[n]["grade"] != "skip" and v2[n]["grade"] != "skip")
    bin_n = sum(1 for n in hb if hand[n]["grade"] != "skip" and v2[n]["grade"] != "skip")
    print(f"  exact {agree}/{len(hb)}; supported-vs-not {bin_ok}/{bin_n}")
    for n in hb:
        if hand[n]["grade"] != v2[n]["grade"]:
            print(f"  #{n} {rows[n]['agent']} {rows[n]['surface']}: hand={hand[n]['grade']} v1={v1.get(n,{}).get('grade')} v2={v2[n]['grade']} ({v2[n].get('why')})")

    print("\nCause codes for unsupported rows (v2), by agent:")
    causes = defaultdict(Counter); stance = defaultdict(Counter)
    for n, g in v2.items():
        if notsup(g["grade"]):
            causes[rows[n]["agent"]][g.get("cause")] += 1
            stance[rows[n]["agent"]][g.get("stance")] += 1
    allc = Counter()
    for ag, c in causes.items(): allc.update(c)
    codes = [k for k, _ in allc.most_common()]
    print("| Agent | " + " | ".join(str(c) for c in codes) + " | flat | hedged |")
    print("|---|" + "---|" * (len(codes) + 2))
    for ag in sorted(causes):
        print(f"| {ag} {ROLE[ag]} | " + " | ".join(str(causes[ag][c]) for c in codes) + f" | {stance[ag]['flat']} | {stance[ag]['hedged']} |")
    print("| all | " + " | ".join(str(allc[c]) for c in codes) + f" | {sum(s['flat'] for s in stance.values())} | {sum(s['hedged'] for s in stance.values())} |")

    print("\nContradicted and omission rows (v2):")
    for n in sorted(v2):
        if v2[n]["grade"] in ("contradicted", "omission"):
            print(f"  #{n} {rows[n]['agent']} {rows[n]['surface']} {rows[n]['at']}: {v2[n]['grade']} ({v2[n]['why']}); cause={v2[n].get('cause')}")


if __name__ == "__main__":
    main()
