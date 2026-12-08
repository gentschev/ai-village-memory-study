"""Format-only normalization for memory-line comparison (draft, 2026-11-27; to be validated on the eval set).
norm(line): drop leading list marks (-, *, +, bullets, '1.', '1)', 'a.'), heading marks (#), markdown emphasis
and code marks (*, _, `), unify dashes and quotes, collapse whitespace, lowercase, drop trailing
punctuation. Two lines with the same norm differ only in format.
Run as a script: for every sampled line not kept word for word (both coding samples), is there a new-memory
line with the same norm? Prints shares by line type and by earlier reader judgment.
Usage: python -I scripts/format_norm.py data/derived/rewrites"""
import json, os, re, sys
import pandas as pd

DASH = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
QUOTE = dict.fromkeys(map(ord, "‘’"), "'") | dict.fromkeys(map(ord, "“”"), '"')
LEAD = re.compile(r"^\s*(?:[-*+•▪●>]+|\d+[.)]|[a-zA-Z][.)](?=\s)|#+)\s*")


def norm(s):
    s = s.translate(DASH).translate(QUOTE)
    prev = None
    while prev != s:
        prev = s; s = LEAD.sub("", s)
    s = re.sub(r"[*_`]+", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s.rstrip(" .;:,")


def main(d):
    m = pd.read_csv(os.path.join(d, "coding_all_key", "lines_weighted.csv"))
    txt = {}
    for sub in ("coding", "coding_all"):
        for f in os.listdir(os.path.join(d, sub)):
            if f.startswith("lines_"):
                for l in open(os.path.join(d, sub, f)):
                    if l.startswith("- `"):
                        i = l.index("`", 3); txt[l[3:i]] = l[i + 2:].rstrip("\n")
    new = {}
    for l in open(os.path.join(d, "newmem_sample.jsonl")):
        r = json.loads(l); new[r["call_id"]] = {norm(x[:500]) for x in r["new"]}
    ch = m[(m.status == "changed") & m.call_id.isin(new)].copy()
    ch["fmt"] = [bool(norm(txt[i])) and norm(txt[i]) in new[c] for i, c in zip(ch.id, ch.call_id)]
    print("changed lines with a format-only match:", int(ch.fmt.sum()), "of", len(ch))
    print(ch.groupby("primary").fmt.agg(["mean", "size"]).round(2))
    print(ch.groupby(ch.judgment.fillna("not judged")).fmt.agg(["mean", "size"]).round(2))
    ch[["id", "agent", "call_id", "primary", "judgment", "fmt"]].to_csv(os.path.join(d, "coding_all_key", "format_match.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1])
