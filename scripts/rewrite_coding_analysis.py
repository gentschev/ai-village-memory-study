"""Join the blind line codes with the dropped/kept key and report drop shares by category.
Usage: python -I scripts/rewrite_coding_analysis.py data/derived/rewrites"""
import glob, json, os, sys
import pandas as pd

d = sys.argv[1]
key = pd.DataFrame([json.loads(l) for l in open(os.path.join(d, "coding_key", "key.jsonl"))])
codes = pd.concat([pd.read_csv(f, sep="\t", dtype=str, usecols=lambda c: c in ("id", "primary", "W", "G"))
                   for f in glob.glob(os.path.join(d, "coding", "coded_*.tsv"))])
codes["primary"] = codes.primary.str.strip().str.upper()
m = key.merge(codes, on="id", how="left")
print("lines", len(key), "coded", m.primary.notna().sum(), "duplicate ids", codes.id.duplicated().sum(),
      "unknown codes", sorted(set(m.primary.dropna()) - {"RULE", "FACT", "STATE", "LOG", "PLAN", "PEER", "REFLECT", "OTHER"}))
m["dropped"] = (m.status == "dropped").astype(int)
def tab(by):
    return m.groupby(by).agg(lines=("dropped", "size"), dropped_share=("dropped", "mean")).round(2)
print("\nBy category (all agents, all periods)\n", tab("primary").to_string())
print("\nBy category and period\n", m.pivot_table(index="primary", columns="period", values="dropped", aggfunc="mean").round(2).to_string())
print("\nRULE vs everything else, by agent\n", m.assign(rule=m.primary.eq("RULE")).pivot_table(index="agent", columns="rule", values="dropped", aggfunc="mean").round(2).to_string())
print("\nWaiting lines (W=yes)\n", m.groupby("W").agg(lines=("dropped", "size"), dropped_share=("dropped", "mean")).round(2).to_string())
print("\nComposition: share of each category among kept vs dropped lines\n",
      pd.crosstab(m.primary, m.status, normalize="columns").round(2).to_string())
m.to_csv(os.path.join(d, "coding_key", "joined.csv"), index=False)
