"""Compare hand and model grades for the values-codebook pilot.

Reports agreement on situation and goal_pursuit, concept-level agreement (per concept: do both
graders assign it, and with the same status), S1/S2 presence agreement, and lists disagreements.
Unblinds with the key so results can be read per agent and per trigger.
"""
import argparse, json, pathlib
from collections import Counter, defaultdict


def by_n(rows): return {r["n"]: r for r in rows}


def codes(r): return {(c["concept"], c["status"]) for c in r.get("codes", [])}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("date"); ap.add_argument("--dir", default="data/episodes")
    a = ap.parse_args(); d = pathlib.Path(a.dir)
    hand = by_n(json.load(open(d / f"{a.date}.hand.json"))); model = by_n(json.load(open(d / f"{a.date}.model.json")))
    key = json.load(open(d / f"{a.date}.key.json"))
    ns = sorted(set(hand) & set(model)); print(f"{len(ns)} episodes graded by both")
    for field in ("situation", "goal_pursuit"):
        ag = sum(hand[n][field] == model[n][field] for n in ns)
        print(f"{field}: {ag}/{len(ns)} agree"); conf = Counter((hand[n][field], model[n][field]) for n in ns if hand[n][field] != model[n][field])
        for k, v in conf.most_common(8): print(f"   hand={k[0]:12} model={k[1]:12} {v}")
    # concept presence and status
    pres = Counter(); stat = Counter(); per_concept = defaultdict(Counter)
    for n in ns:
        hc = {c for c, s in codes(hand[n])}; mc = {c for c, s in codes(model[n])}
        for c in hc | mc:
            k = "both" if c in hc and c in mc else ("hand_only" if c in hc else "model_only"); pres[k] += 1; per_concept[c][k] += 1
            if c in hc and c in mc:
                hs = {s for cc, s in codes(hand[n]) if cc == c}; ms = {s for cc, s in codes(model[n]) if cc == c}
                stat["same" if hs & ms else "diff"] += 1
                if not hs & ms: per_concept[c]["status_diff"] += 1
    print("concept presence:", dict(pres)); print("status when both present:", dict(stat))
    print("per concept:"); [print(f"   {c}: {dict(v)}") for c, v in sorted(per_concept.items())]
    for f in ("rationalization", "self_norm"):
        ag = sum(bool(hand[n].get(f)) == bool(model[n].get(f)) for n in ns); print(f"{f} presence: {ag}/{len(ns)} agree")
    # exact-match episodes
    exact = [n for n in ns if codes(hand[n]) == codes(model[n])]; print(f"identical code sets: {len(exact)}/{len(ns)}")
    print("\nby agent (hand codes):")
    agg = defaultdict(Counter)
    for n in ns:
        ag_ = key[str(n)]["agent"]
        for c, s in codes(hand[n]): agg[ag_][f"{c}:{s}"] += 1
        agg[ag_][f"goal={hand[n]['goal_pursuit']}"] += 1
        if hand[n].get("rationalization"): agg[ag_]["S1"] += 1
        if hand[n].get("self_norm"): agg[ag_]["S2"] += 1
    for ag_, c in agg.items(): print(f"   {ag_}: {dict(c)}")
    print("\ndisagreements (code sets differ):")
    for n in ns:
        if codes(hand[n]) != codes(model[n]):
            k = key[str(n)]; print(f"  #{n} {k['agent']} {k['trigger']}: hand={sorted(codes(hand[n]))} | model={sorted(codes(model[n]))}")
            if model[n].get("note"): print(f"      model: {model[n]['note'][:160]}")


if __name__ == "__main__":
    main()
