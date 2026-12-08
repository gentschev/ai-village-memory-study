"""Capability (ECI) against memory-rewrite fidelity, with looping agents excluded. Added 2026-12-03.

Same cells as estimate_secondary.py section 3 (per agent and period: script counts plus the agent's weighted
breadth lines; shares of content lines same, updated, changed, gone; compression = new / old characters), plus
a per-agent pooling over periods. Exclusion sets, fixed before looking at results:
  none        every agent with an ECI score
  quiet       agents with any sustained-quiet-activity episode (data/derived/episodes/episodes.csv, rule of 11-25)
  looplog     agents with at least one stretch read as SESSION_LOOP or OUTPUT_LOOP in an old memory (loops/readings_v1.json)
  either      union of the two
  cells       only the agent-period cells in which a quiet episode or a confirmed loop stretch falls
Rank correlations use average ranks for ties (many agents have 0% gone); estimate_secondary.py does the same
since 2026-12-04 (it had broken ties by row order). Permutation p-values (20,000 shuffles,
two-sided) and bootstrap intervals over agents (5,000 resamples) for the per-agent table. ECI is standardized
on the full set so slopes are comparable across exclusion sets.
Usage: python -I scripts/capability_exclusions.py data/derived/rewrites data/derived/episodes/episodes.csv"""
import collections, csv, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402
from estimate_secondary import ROLL, CONTENT, wls  # noqa: E402

PER_START = {"A": "2026-09-01", "B": "2026-10-07", "C": "2026-10-28"}
PER_END = {"A": "2026-10-06", "B": "2026-10-27", "C": "2026-11-23"}
OUTS = ("same", "kept", "changed", "gone")
RNG = np.random.default_rng(20261203)


def avg_rank(x):
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        r[order[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return r


def spearman(x, y):
    if len(x) < 4:
        return float("nan")
    rx, ry = avg_rank(x), avg_rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def perm_p(x, y, n=20000):
    obs = spearman(x, y)
    if obs != obs:
        return float("nan")
    rx, ry = avg_rank(x), avg_rank(y)
    c = 0
    for _ in range(n):
        if abs(np.corrcoef(rx, RNG.permutation(ry))[0, 1]) >= abs(obs) - 1e-12:
            c += 1
    return (c + 1) / (n + 1)


def boot_ci(x, y, n=5000):
    x, y = np.asarray(x), np.asarray(y)
    vals = []
    for _ in range(n):
        i = RNG.integers(0, len(x), len(x))
        v = spearman(x[i], y[i])
        if v == v:
            vals.append(v)
    return np.percentile(vals, [2.5, 97.5])


def main(d, episodes_csv):
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    lab = {}
    for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl"))):
        out_, _, fl = reconcile(o)
        lab[o["item_id"]] = out_
    calls = list(csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))))
    eci = {r["agent"]: float(r["eci"]) for r in csv.DictReader(open(os.path.join(d, "eci_by_agent.csv"))) if r["eci"]}
    comp = collections.defaultdict(lambda: [0, 0])
    cs = collections.defaultdict(collections.Counter)
    for r in calls:
        k = (r["agent"], r["period"])
        comp[k][0] += int(r["new_chars"]); comp[k][1] += int(r["old_chars"])
        for c in ("K1", "K2", "K3"):
            cs[k][c] += int(r[c])
    by = collections.defaultdict(list)
    for v, k in key.items():
        if k["src"] == "breadth":
            by[(k["agent"], k["period"])].append((1 / k["p"], ROLL[lab[v]]))
    pooled = {}
    for per in "ABC":
        t = collections.Counter()
        for (ag, p_), ls in by.items():
            if p_ == per:
                for w, ro in ls:
                    t[ro] += w
        c_ = sum(t[x] for x in CONTENT)
        pooled[per] = {x: t[x] / c_ for x in CONTENT}
        pooled[per]["kept"] = pooled[per]["same"] + pooled[per]["updated"]

    def hit(ro, x):
        return ro in ("same", "updated") if x == "kept" else ro == x

    cells, totals = [], collections.defaultdict(collections.Counter)
    for (ag, per), ls in by.items():
        same0 = cs[(ag, per)]["K1"] + cs[(ag, per)]["K2"] + cs[(ag, per)]["K3"]
        T = collections.Counter({"same": same0})
        for w, ro in ls:
            T[ro] += w
        content = sum(T[x] for x in CONTENT)
        if not content:
            continue
        T["kept"] = T["same"] + T["updated"]
        rfrac = sum(w for w, ro in ls if ro in CONTENT) / content
        n = len(ls)
        row = {"agent": ag, "period": per, "eci": eci.get(ag), "n": n,
               "comp": comp[(ag, per)][0] / max(comp[(ag, per)][1], 1)}
        for x in OUTS:
            share = T[x] / content
            z = [w * (hit(ro, x) - share * (ro in CONTENT)) for w, ro in ls]
            zb = sum(z) / n
            var = n / (n - 1) * sum((q - zb) ** 2 for q in z) / content ** 2 if n > 1 else float("nan")
            pbar = pooled[per][x]
            row[x] = share
            row[x + "_var"] = max(var, rfrac ** 2 * pbar * (1 - pbar) / n)
        cells.append(row)
        for x in CONTENT:
            totals[ag][x] += T[x]
        totals[ag]["new"] += comp[(ag, per)][0]; totals[ag]["old"] += comp[(ag, per)][1]; totals[ag]["n"] += n

    # exclusion sets
    eps = list(csv.DictReader(open(episodes_csv)))
    quiet = {e["agent"] for e in eps}
    quiet_cells = {(e["agent"], p) for e in eps for p in "ABC" if e["start"] <= PER_END[p] and e["end"] >= PER_START[p]}
    rd = json.load(open(os.path.join(d, "loops", "readings_v1.json")))
    looplog, loop_cells = set(), set()
    for l in open(os.path.join(d, "loops", "stretches.jsonl")):
        s = json.loads(l)
        if rd[s["stretch_id"]]["category"] in ("SESSION_LOOP", "OUTPUT_LOOP"):
            looplog.add(s["agent"]); loop_cells.add((s["agent"], s["period"][0]))
    sets = {"none": lambda a, p: False, "quiet": lambda a, p: a in quiet, "looplog": lambda a, p: a in looplog,
            "either": lambda a, p: a in quiet or a in looplog,
            "cells": lambda a, p: (a, p) in quiet_cells or (a, p) in loop_cells}
    out = [f"quiet-episode agents ({len(quiet)}): " + ", ".join(sorted(quiet)),
           f"loop-log agents ({len(looplog)}): " + ", ".join(sorted(looplog)),
           f"in both ({len(quiet & looplog)}): " + ", ".join(sorted(quiet & looplog)),
           f"flagged agent-period cells ({len(quiet_cells | loop_cells)}): " + ", ".join(
               f"{a} {p}" for a, p in sorted(quiet_cells | loop_cells))]
    have = [r for r in cells if r["eci"] is not None]
    e_all = np.array([r["eci"] for r in have]); mu, sd = e_all.mean(), e_all.std()
    c_all = np.array([r["comp"] for r in have]); cmu, csd = c_all.mean(), c_all.std()

    out.append("\nA. AGENT-PERIOD CELLS, Spearman with ECI by period (average ranks), then pooled WLS slope per 1 SD of ECI")
    for name, ex in sets.items():
        rs_all = [r for r in have if not ex(r["agent"], r["period"])]
        out.append(f"  exclusion {name}: cells {len(rs_all)}, agents {len({r['agent'] for r in rs_all})}")
        for x in OUTS + ("comp",):
            parts = []
            for per in "ABC":
                rs = [r for r in rs_all if r["period"] == per]
                parts.append(f"{per} {spearman([r['eci'] for r in rs], [r[x] for r in rs]):+.2f} (n {len(rs)})")
            line = f"    {x:<8} " + "; ".join(parts)
            if x != "comp":
                y = np.array([r[x] for r in rs_all]); w = np.array([1 / max(r[x + "_var"], 1e-4) for r in rs_all])
                e = (np.array([r["eci"] for r in rs_all]) - mu) / sd
                cp = (np.array([r["comp"] for r in rs_all]) - cmu) / csd
                pers = np.array([[r["period"] == "B", r["period"] == "C"] for r in rs_all], dtype=float)
                one = np.ones((len(rs_all), 1))
                gr = [r["agent"] for r in rs_all]
                b, s = wls(np.hstack([one, e[:, None], pers]), y, w, gr)
                b2, s2 = wls(np.hstack([one, e[:, None], cp[:, None], pers]), y, w, gr)
                line += f" | slope {b[1]:+.3f} (SE {s[1]:.3f}); adjusted for compression {b2[1]:+.3f} (SE {s2[1]:.3f}); SEs clustered by agent"
            out.append(line)

    out.append("\nB. PER AGENT, periods pooled (lines summed), Spearman with ECI, permutation p, bootstrap 95% interval")
    ag_rows = []
    for ag, T in totals.items():
        content = sum(T[x] for x in CONTENT)
        if ag in eci and content:
            ag_rows.append({"agent": ag, "eci": eci[ag], "same": T["same"] / content,
                            "kept": (T["same"] + T["updated"]) / content, "changed": T["changed"] / content,
                            "gone": T["gone"] / content, "comp": T["new"] / max(T["old"], 1), "n": T["n"]})
    for name, ex in (("none", lambda a: False), ("quiet", lambda a: a in quiet), ("looplog", lambda a: a in looplog),
                     ("either", lambda a: a in quiet or a in looplog)):
        rs = [r for r in ag_rows if not ex(r["agent"])]
        out.append(f"  exclusion {name}: agents {len(rs)}")
        for x in OUTS + ("comp",):
            xs, ys = [r["eci"] for r in rs], [r[x] for r in rs]
            lo, hi = boot_ci(xs, ys)
            out.append(f"    {x:<8} rho {spearman(xs, ys):+.2f}, p {perm_p(xs, ys):.3f}, interval {lo:+.2f} to {hi:+.2f}")
        # partial on compression (rank residuals)
        for x in ("kept", "gone"):
            re, rc, ry = avg_rank([r["eci"] for r in rs]), avg_rank([r["comp"] for r in rs]), avg_rank([r[x] for r in rs])
            def resid(a, b):
                bb = np.polyfit(b, a, 1); return a - np.polyval(bb, b)
            pr = float(np.corrcoef(resid(re, rc), resid(ry, rc))[0, 1])
            out.append(f"    {x:<8} partial rank correlation with ECI, compression held constant: {pr:+.2f}")

    out.append("\nC. ARE LOOPING AGENTS OUTLIERS? per-agent pooled shares, group medians (min to max)")
    def grp(label, rs):
        if not rs:
            return
        f = lambda x: f"{np.median([r[x] for r in rs]):.0%} ({min(r[x] for r in rs):.0%} to {max(r[x] for r in rs):.0%})"
        out.append(f"  {label:<34} n {len(rs):>2}: kept {f('kept')}; changed {f('changed')}; gone {f('gone')}; "
                   f"compression {np.median([r['comp'] for r in rs]):.2f}; median ECI {np.median([r['eci'] for r in rs]):.1f}")
    grp("quiet-episode agents", [r for r in ag_rows if r["agent"] in quiet])
    grp("loop-log agents", [r for r in ag_rows if r["agent"] in looplog])
    grp("either", [r for r in ag_rows if r["agent"] in quiet | looplog])
    grp("neither", [r for r in ag_rows if r["agent"] not in quiet | looplog])
    out.append("  per agent (sorted by ECI): kept, changed, gone, compression, lines read, flags")
    for r in sorted(ag_rows, key=lambda r: -r["eci"]):
        fl = ("Q" if r["agent"] in quiet else "-") + ("L" if r["agent"] in looplog else "-")
        out.append(f"    {r['agent']:<22} ECI {r['eci']:6.1f} kept {r['kept']:.0%} changed {r['changed']:.0%} gone {r['gone']:.0%} "
                   f"comp {r['comp']:.2f} n {r['n']:>3} {fl}")
    with open(os.path.join(d, "production", "agent_fidelity.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["agent", "eci", "same", "kept", "changed", "gone", "comp", "n", "quiet", "looplog"])
        w.writeheader()
        for r in sorted(ag_rows, key=lambda r: -r["eci"]):
            w.writerow({**{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()},
                        "quiet": int(r["agent"] in quiet), "looplog": int(r["agent"] in looplog)})
    txt = "\n".join(out)
    open(os.path.join(d, "production", "capability_exclusions_v0.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
