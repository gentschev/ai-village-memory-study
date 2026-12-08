"""Summary of duplicate-aware retention (rewrite_distinct.csv) beside the earlier line counts
(rewrite_calls.csv), by period and by agent, with ECI rank correlation.
Usage: python -I scripts/distinct_summary.py data/derived/rewrites"""
import os, sys
import numpy as np
import pandas as pd


def main(d):
    c = pd.read_csv(os.path.join(d, "rewrite_calls.csv"))
    x = pd.read_csv(os.path.join(d, "rewrite_distinct.csv"))
    m = c.merge(x[["call_id", "old_distinct", "distinct_kept", "distinct_kept_share"]], on="call_id")
    m = m[m.new_chars > 0]
    m["dup_share"] = 1 - m.old_distinct / m.old_lines
    m["period"] = np.select([m.pt_date <= "2026-10-06", m.pt_date <= "2026-10-27"], ["A Sep 1-Oct 6", "B Oct 7-27"], "C Oct 28-Nov 23")
    g = m.groupby("period").agg(n=("call_id", "size"), lcs_kept=("lcs_kept", "median"), multiset_kept=("multiset_kept", "median"),
                                distinct_kept=("distinct_kept_share", "median"), dup_share_median=("dup_share", "median"),
                                any_dup_over_10pct=("dup_share", lambda s: (s > 0.10).mean()))
    print(g.round(3).to_string())
    a = m[m.pt_date >= "2026-10-07"].groupby("agent").agg(n=("call_id", "size"), lcs=("lcs_kept", "median"),
                                                           distinct=("distinct_kept_share", "median"), dup=("dup_share", "median"))
    e = pd.read_csv(os.path.join(d, "eci_by_agent.csv")).set_index("agent").eci
    a["eci"] = e
    a = a[a.eci.notna() & (a.n >= 50)]
    print(a.sort_values("eci").round(2).to_string())
    for col in ["lcs", "distinct", "dup"]:
        print(col, "rank corr with ECI", round(a.eci.rank().corr(a[col].rank()), 2), "agents", len(a))
    m.to_csv(os.path.join(d, "rewrite_calls_distinct.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1])
