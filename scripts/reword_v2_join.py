"""Joins the v1 reworded-or-deleted judgments with the v2 re-judgment of v1 PARTIAL items, and marks
items whose exact text is still in the new memory (among the candidates) as DUPLICATE: the old memory held
the line more than once and the rewrite kept one copy. Writes coding_key/reword_joined_v2.csv and prints
shares by line group.
Usage: python -I scripts/reword_v2_join.py data/derived/rewrites"""
import os, re, sys
import pandas as pd


def main(d):
    j = pd.read_csv(os.path.join(d, "coding_key", "reword_joined.csv"))
    v2 = pd.read_csv(os.path.join(d, "reword_v2", "judged.tsv"), sep="\t").set_index("id")
    txt = open(os.path.join(d, "reword", "items.md")).read()
    dup = set()
    for b in re.split(r"\n(?=## item \d+ `)", txt)[1:]:
        iid = re.search(r"`([^`]+)`", b).group(1); old = re.search(r"OLD LINE: (.*)", b).group(1).strip()
        if old in [x.strip() for x in re.findall(r"^\d\. (.*)$", b.split("MOST SIMILAR")[1], re.M)]:
            dup.add(iid)
    j["v1"] = j.judgment
    for i, r in j.iterrows():
        if r.id in v2.index:
            j.loc[i, "judgment"] = v2.loc[r.id, "judgment"]; j.loc[i, "candidate"] = v2.loc[r.id, "candidate"]
        if r.id in dup:
            j.loc[i, "judgment"] = "DUPLICATE"
    j.to_csv(os.path.join(d, "coding_key", "reword_joined_v2.csv"), index=False)
    order = ["DUPLICATE", "REWORDED", "UPDATED", "PARTIAL", "ABSENT", "UNCLEAR"]
    t = j.groupby(["grp", "judgment"]).size().unstack(fill_value=0).reindex(columns=order, fill_value=0)
    t["n"] = t.sum(axis=1)
    print(t); print((t[order].div(t.n, axis=0) * 100).round(0))
    print("v1 dup judged as:", j[j.judgment == "DUPLICATE"].v1.value_counts().to_dict())


if __name__ == "__main__":
    main(sys.argv[1])
