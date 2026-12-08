"""Rewrite behaviour against capability (Epoch Capabilities Index, ECI; snapshot 2026-11-17).
Village agent names match ECI display names except: DeepSeek-V4.1-Flash -> "DeepSeek V4.1 Flash",
GLM-5.3 Flash -> "GLM-5.3-Flash", Gemini 2.5 Pro -> "Gemini 2.5 Pro (Jun 2025)"; GPT-6.2 Sol has no score.
Per agent: median output/target and share over the maximum (Oct 7 on), median output/input with no target
(Sep 1 to Oct 6), median ordered line retention (Oct 7 on); Spearman correlations with ECI.
Usage: python -I scripts/eci_rewrites.py <eci_scores.csv> data/derived/rewrites"""
import sys
import pandas as pd

MAP = {"DeepSeek-V4.1-Flash": "DeepSeek V4.1 Flash", "GLM-5.3 Flash": "GLM-5.3-Flash",
       "Gemini 2.5 Pro": "Gemini 2.5 Pro (Jun 2025)"}
e = pd.read_csv(sys.argv[1]); eci = dict(zip(e["Display name"], e.eci))
r = pd.read_csv(sys.argv[2] + "/rewrite_calls.csv")
r = r[r.new_chars > 0]
post = r[(r.pt_date >= "2026-10-07") & (r.aim_unit == "characters")].assign(
    ratio=lambda x: x.new_chars / x.aim_n, over=lambda x: x.new_chars > x.max_n)
pre = r[r.pt_date <= "2026-10-06"].assign(shrink=lambda x: x.new_chars / x.old_chars)
g = post.groupby("agent").agg(n_post=("ratio", "size"), out_vs_target=("ratio", "median"),
                              over_max=("over", "mean"), lines_kept=("lcs_kept", "median"))
g = g.join(pre.groupby("agent").agg(n_pre=("shrink", "size"), out_vs_in_no_target=("shrink", "median")), how="outer")
g["eci"] = [eci.get(MAP.get(a, a)) for a in g.index]
g = g[g.eci.notna()]
pd.set_option("display.width", 200)
print(g.sort_values("eci").round(2).to_string())
import numpy as np
rng = np.random.default_rng(20261126)
def spear(a, b):
    a, b = a.rank().to_numpy(), b.rank().to_numpy()
    rho = np.corrcoef(a, b)[0, 1]
    perm = np.array([np.corrcoef(a, rng.permutation(b))[0, 1] for _ in range(5000)])
    return rho, (np.abs(perm) >= abs(rho)).mean()
fam = lambda a: a.split()[0].split("-")[0]
for c, nmin in [("out_vs_target", "n_post"), ("over_max", "n_post"), ("lines_kept", "n_post"), ("out_vs_in_no_target", "n_pre")]:
    x = g[g[nmin] >= 50]
    rho, pv = spear(x.eci, x[c])
    within = []
    for f_, y in x.groupby(x.index.map(fam)):
        if len(y) >= 5:
            within.append(f"{f_} {y.eci.rank().corr(y[c].rank()):.2f} (n={len(y)})")
    print(f"Spearman ECI vs {c}: rho={rho:.2f}, permutation p={pv:.3f}, agents={len(x)}; within family: {'; '.join(within)}")
g.to_csv(sys.argv[2] + "/eci_by_agent.csv")
