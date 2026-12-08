"""Ten rule lines, drawn at random (seed fixed) from the rules a rewrite did not keep word for word, with the
new-memory line the reader matched (v2 judgments; removed duplicate copies excluded, since before and
after are identical). For the working doc, so readers can see what rewording looks like.
Usage: python -I scripts/rule_examples.py data/derived/rewrites > data/derived/rewrites/reword_v2/rule_examples.md"""
import os, re, sys
import pandas as pd


def main(d):
    j = pd.read_csv(os.path.join(d, "coding_key", "reword_joined_v2.csv"))
    rules = j[(j.primary == "RULE") & (j.judgment != "DUPLICATE")].sample(10, random_state=20261127)
    txt = open(os.path.join(d, "reword", "items.md")).read()
    items = {}
    for b in re.split(r"\n(?=## item \d+ `)", txt)[1:]:
        iid = re.search(r"`([^`]+)`", b).group(1)
        old = re.search(r"OLD LINE: (.*)", b).group(1)
        cands = re.findall(r"^(\d)\. (.*)$", b.split("MOST SIMILAR LINES IN THE NEW MEMORY:")[1], re.M)
        items[iid] = (old, dict(cands))
    for _, r in rules.iterrows():
        old, c = items[r.id]
        new = c.get(str(int(r.candidate))) if pd.notna(r.candidate) else None
        print(f"### {r.agent}, period {r.period}: {r.judgment}\n\nBEFORE: {old}\n\nAFTER: {new or '(none of the five closest lines)'}\n")


if __name__ == "__main__":
    main(sys.argv[1])
