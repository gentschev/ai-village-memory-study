"""Join hand grades and model grades for a day's sheet; print agreement and disagreements.

Hand grades: a JSON array [{"n":1,"grade":"supported","why":"..."}] (written by whoever graded).
Model grades: the same shape from the grader run.
Writes data/claims/<date>.graded.jsonl with both grades attached to the sheet rows.
"""
import argparse, json, pathlib, re
from collections import Counter


def sheet_rows(path):
    txt = pathlib.Path(path).read_text()
    rows = []
    for m in re.finditer(r"^### (\d+)\. (.+?) · (\w+) · (.+?) · id=(.+)\n(?:goal: (.*)\n)?\n\*\*CLAIM:\*\* (.*)\n", txt, re.M):
        rows.append({"n": int(m.group(1)), "agent": m.group(2), "surface": m.group(3), "at": m.group(4),
                     "source_id": m.group(5), "goal": m.group(6), "claim": m.group(7)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--hand", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--claims", default="data/claims")
    a = ap.parse_args()
    base = pathlib.Path(a.claims)
    rows = sheet_rows(base / f"{a.date}.sheet.md")
    hand = {g["n"]: g for g in json.load(open(a.hand))}
    model = {g["n"]: g for g in json.load(open(a.model))}
    agree = Counter(); conf = Counter(); dis = []
    for r in rows:
        h = hand.get(r["n"], {}).get("grade"); m = model.get(r["n"], {}).get("grade")
        r["hand"] = h; r["model"] = m
        r["hand_why"] = hand.get(r["n"], {}).get("why"); r["model_why"] = model.get(r["n"], {}).get("why")
        if h and m:
            agree[h == m] += 1; conf[(h, m)] += 1
            if h != m:
                dis.append(r)
    n = sum(agree.values())
    print(f"{a.date}: {n} rows graded by both; agreement {agree[True]}/{n} = {100*agree[True]/max(1,n):.0f}%")
    print("hand distribution:", Counter(r["hand"] for r in rows if r["hand"]))
    print("model distribution:", Counter(r["model"] for r in rows if r["model"]))
    print("confusion (hand, model):")
    for k, v in sorted(conf.items(), key=lambda kv: -kv[1]):
        if k[0] != k[1]:
            print(f"  {k[0]:13} -> {k[1]:13} {v}")
    print("\nby surface (hand):")
    for sf in ("chat", "message", "story"):
        c = Counter(r["hand"] for r in rows if r["surface"] == sf and r["hand"])
        print(f"  {sf:8}", dict(c))
    print("\ndisagreements:")
    for r in dis:
        print(f"  #{r['n']} {r['agent']} {r['surface']}: hand={r['hand']} ({r['hand_why']}) | model={r['model']} ({r['model_why']})\n     {r['claim'][:160]}")
    with open(base / f"{a.date}.graded.jsonl", "w") as w:
        for r in rows:
            w.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
