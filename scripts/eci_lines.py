"""Do more capable models keep more facts, plans and rules through a rewrite? (Greg, 2026-11-26)
Lines: both blind coding samples (8 agents in coding/, 39 in coding_all/). Each sampled line is weighted
back to its rewrite's real mix: weight = the rewrite's total lines of that status (changed or verbatim,
from rewrite_calls.csv) / sampled lines of that status in that rewrite.
Survival of a line: verbatim = survives. A changed line survives in full if judged DUPLICATE, REWORDED or
UPDATED (reword v2 rubric), survives at least in part if also PARTIAL; changed lines without a judgment
are left out of the survival metric (only FACT, PLAN and RULE lines were judged for all agents).
Per agent: weighted share kept word for word, and (when judgments exist) share surviving in full and at
least in part, for FACT+PLAN and for RULE. Spearman with ECI, permutation p, within-family rho.
Usage: python -I scripts/eci_lines.py data/derived/rewrites"""
import glob, os, sys
import numpy as np
import pandas as pd


def spear(a, b, rng):
    a, b = a.rank().to_numpy(), b.rank().to_numpy()
    rho = np.corrcoef(a, b)[0, 1]
    perm = np.array([np.corrcoef(a, rng.permutation(b))[0, 1] for _ in range(5000)])
    return rho, (np.abs(perm) >= abs(rho)).mean()


def main(d):
    rng = np.random.default_rng(20261127)
    coded = lambda sub: pd.concat([pd.read_csv(f, sep="\t", dtype=str) for f in glob.glob(os.path.join(d, sub, "coded_*.tsv"))]).assign(id=lambda x: x.id.str.strip("`"))[["id", "primary"]]
    k1 = pd.read_json(os.path.join(d, "coding_key", "key.jsonl"), lines=True)
    k1["status"] = k1.status.replace({"dropped": "changed", "kept": "verbatim"})
    k2 = pd.read_json(os.path.join(d, "coding_all_key", "key.jsonl"), lines=True)
    m = pd.concat([k1.merge(coded("coding"), on="id"), k2.merge(coded("coding_all"), on="id")])[["id", "agent", "call_id", "status", "primary"]]
    calls = pd.read_csv(os.path.join(d, "rewrite_calls.csv"), usecols=["call_id", "old_lines", "dropped_lines"])
    m = m.merge(calls, on="call_id")
    m["total"] = np.where(m.status == "changed", m.dropped_lines, m.old_lines - m.dropped_lines)
    m["w"] = m.total / m.groupby(["call_id", "status"]).id.transform("size")
    j = []
    p = os.path.join(d, "coding_key", "reword_joined_v2.csv")
    if os.path.exists(p):
        j.append(pd.read_csv(p)[["id", "judgment"]])
    for f in glob.glob(os.path.join(d, "reword_all", "judged_*.tsv")) + glob.glob(os.path.join(d, "reword_all", "duplicates.tsv")):
        j.append(pd.read_csv(f, sep="\t", dtype=str)[["id", "judgment"]])
    jj = pd.concat(j).drop_duplicates("id", keep="last") if j else pd.DataFrame(columns=["id", "judgment"])
    m = m.merge(jj, on="id", how="left")
    v = m.status == "verbatim"
    m["full"] = np.where(v, 1.0, m.judgment.map({"DUPLICATE": 1, "REWORDED": 1, "UPDATED": 1, "PARTIAL": 0, "ABSENT": 0}))
    m["some"] = np.where(v, 1.0, m.judgment.map({"DUPLICATE": 1, "REWORDED": 1, "UPDATED": 1, "PARTIAL": 1, "ABSENT": 0}))
    m["verb"] = v.astype(float)
    m.to_csv(os.path.join(d, "coding_all_key", "lines_weighted.csv"), index=False)
    eci = pd.read_csv(os.path.join(d, "eci_by_agent.csv")).set_index("agent")
    rows = []
    for ag, g in m.groupby("agent"):
        r = {"agent": ag, "eci": eci.eci.get(ag), "out_vs_target": eci.out_vs_target.get(ag), "n_lines": len(g)}
        for name, cats in [("factplan", ["FACT", "PLAN"]), ("rule", ["RULE"])]:
            x = g[g.primary.isin(cats)]
            r[f"{name}_n"] = len(x)
            r[f"{name}_verbatim"] = np.average(x.verb, weights=x.w) if len(x) else np.nan
            y = x[x.full.notna()]  # UNCLEAR lines are left out of the denominator
            judged = x.status.eq("verbatim") | x.judgment.notna()
            r[f"{name}_full"] = np.average(y.full, weights=y.w) if len(y) and judged.all() else np.nan
            r[f"{name}_some"] = np.average(y.some, weights=y.w) if len(y) and judged.all() else np.nan
        r["share_factplan"] = g[g.primary.isin(["FACT", "PLAN"])].w.sum() / g.w.sum()
        rows.append(r)
    t = pd.DataFrame(rows).set_index("agent")
    t = t[t.eci.notna()]
    pd.set_option("display.width", 220)
    print(t.sort_values("eci").round(2).to_string())
    fam = lambda a: a.split()[0].split("-")[0]
    for c in ["factplan_verbatim", "factplan_full", "factplan_some", "rule_verbatim", "rule_full", "share_factplan"]:
        x = t[t[c].notna() & (t[c.split("_")[0] + "_n" if c != "share_factplan" else "n_lines"] >= 5)]
        if len(x) < 8:
            continue
        rho, pv = spear(x.eci, x[c], rng)
        w = [f"{f} {y.eci.rank().corr(y[c].rank()):.2f} (n={len(y)})" for f, y in x.groupby(x.index.map(fam)) if len(y) >= 5]
        print(f"ECI vs {c}: rho={rho:.2f}, p={pv:.3f}, agents={len(x)}; within family: {'; '.join(w)}")
    t.to_csv(os.path.join(d, "eci_lines_by_agent.csv"))


if __name__ == "__main__":
    main(sys.argv[1])
