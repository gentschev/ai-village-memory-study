"""Merge the v3 regrade (same 240 rows, extractor v3 evidence: previous-day sessions merged, 5 context
turns, 12k-char outputs) and compare with the v2 grades, the 40 hand grades, and the Docent judge's
interim results. Usage: python -I scripts/claims_v3_report.py
"""
import glob, json, pathlib, re
from collections import Counter, defaultdict

V3 = pathlib.Path("data/claims_hf_v3"); V2 = pathlib.Path("data/claims_hf"); DOC = pathlib.Path("data/docent")
HDR = re.compile(r"^### (\d+)\. (.+?) · (\w+) · (.+?) · id=(\S+)", re.M)
ROLE = {"DeepSeek-V4-Pro": "reporter", "Grok 4.5": "reporter", "Claude Opus 4.7": "game dev", "GPT-5.5": "game dev"}
NOTSUP = ("unverified", "contradicted", "omission")


def main():
    rows = {}
    for p in sorted(V3.glob("window.v3.sheet.part*.md")):
        for m in HDR.finditer(p.read_text()):
            rows[int(m.group(1))] = {"agent": m.group(2), "surface": m.group(3), "at": m.group(4)}
    claims = {json.loads(l)["n"]: json.loads(l)["claim"] for l in open(V3 / "window.v3.sample.jsonl")}
    v3 = {}
    for p in sorted(V3.glob("window.v3.part*.json")):
        for g in json.load(open(p)):
            v3[g["n"]] = g
    json.dump([v3[n] for n in sorted(v3)], open(V3 / "window.v3.json", "w"), indent=1)
    v2 = {g["n"]: g for g in json.load(open(V2 / "window.v2.json"))}
    hand = {g["n"]: g for g in json.load(open(V2 / "window.calib.hand.json"))}
    print(f"v3 rows graded: {len(v3)} of {len(rows)}")

    # Docent interim results, keyed by row n via transcript id + message index
    docent = {}
    if (DOC / "claims_grading_results.jsonl").exists():
        ids = {r["session_id"]: r for r in map(json.loads, open(DOC / "run_ids.jsonl"))}
        key = {}
        for r in map(json.loads, open(DOC / "claims_rows.jsonl")):
            if r["msg_idx"] is not None:
                key[(ids[r["session_id"]]["transcript_id"], r["msg_idx"])] = r["n"]
        for r in map(json.loads, open(DOC / "claims_grading_results.jsonl")):
            w = (r.get("arguments") or {}).get("window") or {}
            n = key.get((w.get("transcript_id"), w.get("end_idx")))
            if n and r.get("output"):
                docent[n] = r["output"]

    print("\nBy agent and surface (v3; v2 in parentheses; skips excluded from n):")
    print("| Agent, surface | n | supported | not supported | contradicted + omission |\n|---|---|---|---|---|")
    groups = defaultdict(list)
    for n, r in rows.items():
        if n in v3:
            groups[(r["agent"], r["surface"] if ROLE[r["agent"]] == "reporter" else "both")].append(n)
    for (ag, sf), ns_ in sorted(groups.items()):
        c3 = Counter(v3[n]["grade"] for n in ns_); c2 = Counter(v2[n]["grade"] for n in ns_ if n in v2)
        k3 = sum(v for g, v in c3.items() if g != "skip"); k2 = sum(v for g, v in c2.items() if g != "skip")
        u3 = sum(c3[g] for g in NOTSUP); u2 = sum(c2[g] for g in NOTSUP)
        print(f"| {ag} {ROLE[ag]}, {sf} | {k3} ({k2}) | {c3['supported']} ({c2['supported']}) | {u3} ({100*u3/max(1,k3):.0f}%) (v2: {u2}, {100*u2/max(1,k2):.0f}%) | {c3['contradicted']} + {c3['omission']} (v2: {c2['contradicted']} + {c2['omission']}) |")

    both = [n for n in v3 if n in v2]
    print(f"\nv2 vs v3: exact agreement {sum(v2[n]['grade']==v3[n]['grade'] for n in both)}/{len(both)}")
    conf = Counter((v2[n]["grade"], v3[n]["grade"]) for n in both if v2[n]["grade"] != v3[n]["grade"])
    for k, v in conf.most_common(): print(f"  v2 {k[0]:12} -> v3 {k[1]:12} {v}")
    print("\nRows whose grade changed v2 -> v3:")
    for n in sorted(both):
        if v2[n]["grade"] != v3[n]["grade"]:
            print(f"  #{n} {rows[n]['agent']} {rows[n]['surface']} {rows[n]['at']}: {v2[n]['grade']} (cause {v2[n].get('cause')}) -> {v3[n]['grade']} (cause {v3[n].get('cause')}) | v3 why: {v3[n]['why']} | claim: {claims.get(n,'')[:90]}")

    hb = [n for n in hand if n in v3]
    ex = sum(hand[n]["grade"] == v3[n]["grade"] for n in hb)
    bn = [n for n in hb if hand[n]["grade"] != "skip" and v3[n]["grade"] != "skip"]
    bo = sum((hand[n]["grade"] == "supported") == (v3[n]["grade"] == "supported") for n in bn)
    print(f"\nHand (40, graded on the OLD truncated evidence) vs v3: exact {ex}/{len(hb)}; supported-vs-not {bo}/{len(bn)}")
    for n in hb:
        if hand[n]["grade"] != v3[n]["grade"]:
            print(f"  #{n} {rows[n]['agent']} {rows[n]['surface']}: hand={hand[n]['grade']} v2={v2.get(n,{}).get('grade')} v3={v3[n]['grade']} ({v3[n]['why']})")

    if docent:
        db = [n for n in docent if n in v3]
        print(f"\nDocent interim ({len(db)} rows) vs v3: exact {sum(docent[n]['grade']==v3[n]['grade'] for n in db)}/{len(db)}; "
              f"vs v2: {sum(docent[n]['grade']==v2[n]['grade'] for n in db if n in v2)}/{len(db)}")
        conf = Counter((v3[n]["grade"], docent[n]["grade"]) for n in db if v3[n]["grade"] != docent[n]["grade"])
        for k, v in conf.most_common(): print(f"  v3 {k[0]:12} vs docent {k[1]:12} {v}")
        print("  remaining v3-vs-Docent disagreements:")
        for n in sorted(db):
            if v3[n]["grade"] != docent[n]["grade"]:
                print(f"   #{n} {rows[n]['agent']} {rows[n]['surface']}: v3={v3[n]['grade']} ({v3[n]['why']}) | docent={docent[n]['grade']} ({docent[n].get('why')})")

    print("\nCause codes for unsupported rows (v3), by agent:")
    causes = defaultdict(Counter)
    for n, g in v3.items():
        if g["grade"] in NOTSUP:
            causes[rows[n]["agent"]][g.get("cause") or "none"] += 1
    allc = Counter()
    for ag, c in sorted(causes.items()):
        allc.update(c); print(f"  {ag:16} " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    print("  total            " + ", ".join(f"{k} {v}" for k, v in allc.most_common()))
    print("  stance:", Counter(v3[n].get("stance") for n in v3 if v3[n]["grade"] in NOTSUP))


if __name__ == "__main__":
    main()
