"""Reworded, updated or deleted, for every agent with a capability score (approved by Greg 2026-11-26).
Lines: every sampled line a rewrite did not keep word for word (status changed/dropped) that the blind
coding put in FACT, PLAN or RULE, from both coding samples, minus lines already judged in reword/ (v1, with
PARTIAL re-judged in reword_v2/). A line whose exact text is still somewhere in the new memory is a
removed duplicate copy (the old memory held it more than once); it is marked DUPLICATE here by exact
comparison and not sent to a reader. Candidates: top 5 new-memory lines by character-trigram overlap, as in
reword_check_build.py. Reader rubric: reword_v2/RUBRIC.md.
Usage: python -I scripts/reword_all_build.py data/derived/rewrites"""
import glob, json, os, random, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reword_check_build import grams  # noqa: E402


def coded(d, sub):
    fr = [pd.read_csv(f, sep="\t", dtype=str) for f in glob.glob(os.path.join(d, sub, "coded_*.tsv"))]
    return pd.concat(fr).assign(id=lambda x: x.id.str.strip("`"))[["id", "primary", "W", "G"]]


def texts(d, sub):
    t = {}
    for f in glob.glob(os.path.join(d, sub, "lines_*.md")):
        for l in open(f):
            if l.startswith("- `"):
                i = l.index("`", 3); t[l[3:i]] = l[i + 2:].rstrip("\n")
    return t


def main(d):
    k1 = pd.read_json(os.path.join(d, "coding_key", "key.jsonl"), lines=True)
    k2 = pd.read_json(os.path.join(d, "coding_all_key", "key.jsonl"), lines=True)
    k1["status"] = k1.status.replace({"dropped": "changed", "kept": "verbatim"})
    m = pd.concat([k1.merge(coded(d, "coding"), on="id"), k2.merge(coded(d, "coding_all"), on="id")])
    txt = {**texts(d, "coding"), **texts(d, "coding_all")}
    done = set(pd.read_csv(os.path.join(d, "coding_key", "reword_joined.csv")).id)
    sel = m[(m.status == "changed") & m.primary.isin(["FACT", "PLAN", "RULE"]) & ~m.id.isin(done)]
    new = {}
    for l in open(os.path.join(d, "newmem_sample.jsonl")):
        r = json.loads(l); new[r["call_id"]] = r["new"]
    rows, dup = [], []
    for _, r in sel.iterrows():
        q = txt[r.id]; nl = new.get(r.call_id, [])
        if any(x[:500] == q for x in nl):
            dup.append({"id": r.id, "judgment": "DUPLICATE", "candidate": "", "lost": ""}); continue
        gq = grams(q)
        c = sorted(nl, key=lambda x: -len(gq & grams(x)) / max(1, len(gq | grams(x))))[:5]
        rows.append({"id": r.id, "line": q, "candidates": [x[:500] for x in c]})
    random.Random(20261127).shuffle(rows)
    out = os.path.join(d, "reword_all"); os.makedirs(out, exist_ok=True)
    per = 120
    for p in range(0, len(rows), per):
        with open(os.path.join(out, f"items_{p // per + 1:02d}.md"), "w") as f:
            f.write("# Did the content of each old line survive a memory rewrite? (rubric v2)\n\n")
            for k, x in enumerate(rows[p:p + per], 1):
                f.write(f"## item {k} `{x['id']}`\n\nOLD LINE: {x['line']}\n\nMOST SIMILAR LINES IN THE NEW MEMORY:\n")
                for j, c in enumerate(x["candidates"], 1):
                    f.write(f"{j}. {c}\n")
                f.write("\n")
    pd.DataFrame(dup).to_csv(os.path.join(out, "duplicates.tsv"), sep="\t", index=False)
    m.to_csv(os.path.join(d, "coding_all_key", "joined_all.csv"), index=False)
    print(len(sel), "selected;", len(dup), "duplicates;", len(rows), "to readers in", -(-len(rows) // per), "files")
    print(sel.groupby("primary").size())


if __name__ == "__main__":
    main(sys.argv[1])
