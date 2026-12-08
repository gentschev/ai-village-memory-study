"""Capability (Epoch Capabilities Index, ECI) against rewrite length and word-for-word line retention, from saved
per-agent and per-rewrite tables. Added 2026-12-04 so that the figures quoted in the working doc have a saved
output; eci_rewrites.py and rewrite_distinct.py produce the inputs and print the same correlations with tests.

Inputs: rewrites/eci_by_agent.csv (per agent: ECI, median output / target and share over the maximum from 10-07,
  rewrite counts) and rewrites/rewrite_calls_distinct.csv (per rewrite: share of the old memory's distinct lines
  kept word for word, share of old lines that are duplicate copies, period).
Rank correlations use average ranks. Part 1 keeps agents with 50 or more rewrites that had a target, as
eci_rewrites.py does. Part 2 is quoted in the working doc at a 20-rewrite minimum per agent and period; 10 and 40
are printed to show how much the minimum matters.
Output: rewrites/production/eci_summary_v0.txt
Usage: python -I scripts/eci_summary.py data/derived/rewrites"""
import sys
import pandas as pd


def rho(a, b):
    return pd.concat([a.rank(), b.rank()], axis=1).corr().iloc[0, 1]


def main(d):
    e = pd.read_csv(f"{d}/eci_by_agent.csv")
    out = [f"agents with an ECI score {int(e.eci.notna().sum())}"]
    x = e[e.eci.notna() & (e.n_post >= 50)]
    out.append(f"\n1. Rewrites with a size target (from 10-07), {len(x)} agents with a score and 50+ such rewrites")
    out.append(f"   ECI against median output / target: {rho(x.eci, x.out_vs_target):+.2f}; "
               f"against share of rewrites over the stated maximum: {rho(x.eci, x.over_max):+.2f}")
    c = pd.read_csv(f"{d}/rewrite_calls_distinct.csv").merge(e[["agent", "eci"]], on="agent")
    c = c[c.eci.notna() & c.distinct_kept_share.notna()]
    out.append("\n2. ECI against the agent's median share of distinct old lines kept word for word, by period")
    for nmin in (20, 10, 40):
        parts = []
        for per, g in c.groupby("period"):
            a = g.groupby("agent").agg(n=("call_id", "size"), kept=("distinct_kept_share", "median"), eci=("eci", "first"))
            a = a[a.n >= nmin]
            parts.append(f"{per}: {rho(a.eci, a.kept):+.2f} ({len(a)} agents)")
        out.append(f"   agents with {nmin}+ rewrites in the period: " + "; ".join(parts))
    txt = "\n".join(out)
    open(f"{d}/production/eci_summary_v0.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1])
