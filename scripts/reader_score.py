"""Score memory-comparison readers against the eval gold (added 2026-11-28).
Gold: adjudicated labels (eval/labels/adjudicated_*.json, applied unless ADJ=0) win; then Greg's labels
(eval/labels/greg_*.json); then Claude's labels for natural items
(eval/labels/claude_*.json); planted items use the answer key (eval/planted_answers.csv). Script-stage codes
come from eval/reader/script_stage_<split>.json; reader outputs are JSONL files given on the command line.
Reports, per reader and split: exact outcome agreement, Cohen's kappa, roll-up agreement, line agreement
(picked lines overlap gold lines, for items where both pick lines), lost-element and direction agreement where
outcomes match, structure agreement, the confusion list, and every disagreement.
Roll-ups: same (K1-K6), updated (U1), changed (C1, C2), gone (G1), not judged (X1, X2).
Usage: python -I scripts/reader_score.py data/derived/rewrites/eval dev reader1.jsonl [reader2.jsonl ...]"""
import csv, glob, json, os, sys
from collections import Counter

ROLL = {**{k: "same" for k in ("K1", "K2", "K3", "K4", "K5", "K6")}, "U1": "updated", "C1": "changed",
        "C2": "changed", "G1": "gone", "X1": "not judged", "X2": "not judged"}


LOST = {"reason", "example", "condition or scope", "hedge or time qualifier", "specific value or identifier",
        "other clause"}


def load_gold(d):
    gold = {}
    for r in csv.DictReader(open(os.path.join(d, "planted_answers.csv"))):
        gold[r["item_id"]] = {"outcome": r["gold"], "new_pos": [int(x) for x in r["gold_new_pos"].split()],
                              "lost": r["lost_or_direction"] if r["gold"] == "C1" else "",
                              "direction": r["lost_or_direction"] if r["gold"] == "C2" else "",
                              "structure": {"merged": "merged", "split": "split"}.get(r["type"], "none"),
                              "src": "key"}
    for f in sorted(glob.glob(os.path.join(d, "labels", "claude_*.json"))):
        for i, r in json.load(open(f)).items():
            gold.setdefault(i, {**r, "src": "claude"})
    for f in sorted(glob.glob(os.path.join(d, "labels", "greg_*.json"))):
        for i, r in json.load(open(f)).items():
            gold[i] = {**r, "src": "greg"}
    if os.environ.get("ADJ", "1") == "1":
        for f in sorted(glob.glob(os.path.join(d, "labels", "adjudicated_*.json"))):
            for i, r in json.load(open(f)).items():
                gold[i] = {**r, "src": "adjudicated"}
    for g in gold.values():
        g.setdefault("structure", "merged" if g["outcome"] == "K5" else "split" if g["outcome"] == "K6" else "none")
    return gold


def kappa(pairs):
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main(d, which, outs):
    gold = load_gold(d)
    split = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(d, "split.csv")))}
    stage = json.load(open(os.path.join(d, "reader", f"script_stage_{which}.json")))
    ids = [i for i in split if which == "all" or split[i]["split"] == which]
    print(f"items {len(ids)}; gold sources {Counter(gold[i]['src'] for i in ids)}")
    sp = [(stage[i], gold[i]["outcome"]) for i in ids if i in stage]
    print(f"script stage: {len(sp)} items, agree {sum(a == b for a, b in sp)}; "
          f"disagree {[(i, stage[i], gold[i]['outcome']) for i in ids if i in stage and stage[i] != gold[i]['outcome']]}")
    for path in outs:
        rd = {}
        for l in open(path):
            if l.strip():
                r = json.loads(l)
                rd[r["item_id"]] = r
        todo = [i for i in ids if i not in stage]
        miss = [i for i in todo if i not in rd]
        print(f"\n=== {os.path.basename(path)}: reader items {len(todo)}, missing {miss}")
        for sub, keep in (("all", lambda i: True), ("natural", lambda i: split[i]["src"] == "natural"),
                          ("planted", lambda i: split[i]["src"] == "planted")):
            S = [i for i in todo if i in rd and keep(i)]
            if not S:
                continue
            pr = [(rd[i]["outcome"], gold[i]["outcome"]) for i in S]
            ro = [(ROLL.get(a, "?"), ROLL[b]) for a, b in pr]
            both = [i for i in S if rd[i].get("new_pos") and gold[i]["new_pos"]]
            line = sum(bool(set(rd[i]["new_pos"]) & set(gold[i]["new_pos"])) for i in both)
            same = [i for i in S if rd[i]["outcome"] == gold[i]["outcome"]]
            le = [i for i in same if gold[i]["outcome"] == "C1"]
            di = [i for i in same if gold[i]["outcome"] == "C2"]
            st = sum(rd[i].get("structure", "none") == gold[i]["structure"] for i in S)
            print(f"  [{sub}] n={len(S)} exact {sum(a == b for a, b in pr)}/{len(S)} "
                  f"kappa {kappa(pr):.2f} | roll-up {sum(a == b for a, b in ro)}/{len(S)} kappa {kappa(ro):.2f} "
                  f"| lines {line}/{len(both)} | lost {sum(rd[i].get('lost') == gold[i]['lost'] for i in le)}/{len(le)} "
                  f"| direction {sum(rd[i].get('direction') == gold[i]['direction'] for i in di)}/{len(di)} "
                  f"| structure {st}/{len(S)}")
        S = [i for i in todo if i in rd]
        lines = {json.loads(l)["item_id"]: json.loads(l)["line"] for l in open(os.path.join(d, "items.jsonl"))}
        c1 = [i for i in S if rd[i]["outcome"] == "C1"]
        bad_cat = [i for i in c1 if rd[i].get("lost") not in LOST]
        lt = [i for i in c1 if "lost_text" in rd[i]]
        bad_lt = [i for i in lt if not rd[i]["lost_text"] or rd[i]["lost_text"] not in lines[i]]
        print(f"  C1 outputs {len(c1)}: lost not a category name {len(bad_cat)}; lost_text given {len(lt)}, "
              f"not found word for word in the old line {len(bad_lt)} {bad_lt}")
        print("  confusion (reader -> gold):", dict(Counter((rd[i]["outcome"], gold[i]["outcome"]) for i in S
                                                           if rd[i]["outcome"] != gold[i]["outcome"]).most_common()))
        for i in S:
            r, g = rd[i], gold[i]
            if r["outcome"] != g["outcome"] or (r.get("new_pos") and g["new_pos"] and not set(r["new_pos"]) & set(g["new_pos"])):
                print(f"   {i} {split[i]['src']:8s} reader {r['outcome']} {r.get('new_pos')} | gold {g['outcome']} "
                      f"{g['new_pos']} ({g['src']}) | {r.get('reason', '')[:150]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
