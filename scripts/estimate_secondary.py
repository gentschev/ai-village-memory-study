"""Secondary estimates (SAMPLE_PLAN_v4, "Questions and estimands" 2 and 3; "Estimation"). Added 2026-11-30.

1. Rule fate. Population: old lines the GPT-6.2 Sol screen would mark has_rule, in accepted rewrites, by period.
   - Reader-pool rule lines: breadth and supplement lines with has_rule_screen, weighted by 1 / p_combined,
     p_combined = 1 - (1 - p_breadth)(1 - p_supplement); p_breadth is the line's cell rate (sample/cells.csv),
     p_supplement the period rate of the supplement among screen-positive reader-pool lines. Hajek ratio.
   - Script-resolved rule lines (word for word, format only, duplicate removed): count estimated from the screen
     sample of script lines (screen_S, has_rule share times the exact script count); their rule is preserved by
     construction (subject to the script audit).
   Reported: fate among reader-pool rule lines, and among all rule lines.
2. Script audit: 0 changed in context of 150 audited script lines (11-29). Upper 95% bounds by the rule of three,
   applied as a sensitivity range: that share of script "same" lines moved to "changed".
3. Capability (exploratory): per agent and period, population shares (script counts plus the agent's weighted
   breadth lines) of content lines kept with the same meaning, changed, and gone; against ECI (Epoch
   Capabilities Index, 2026-11-17 snapshot), agent as the unit, within period: Spearman rank correlation, and a
   weighted least squares slope (weights 1 / sampling variance of the agent share, with-replacement within the
   cell, floored at the binomial variance of the reader-pool part at the period's pooled rate) with period fixed effects, unadjusted and adjusted for realized compression (new / old characters,
   reported separately because compression is itself an outcome) and for model family.
Usage: python -I scripts/estimate_secondary.py data/derived/rewrites"""
import collections, csv, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402

ROLL = {"K1": "same", "K2": "same", "K3": "same", "K4": "same", "K5": "same", "K6": "same", "U1": "updated",
        "C1": "changed", "C2": "changed", "G1": "gone", "X1": "not judged", "X2": "not judged"}
CONTENT = ("same", "updated", "changed", "gone")


def lid(call_id, pos):
    return f"{call_id[:8]}:{pos}"


def family(agent):
    a = agent.lower()
    for f in ("claude", "gpt", "gemini", "kimi", "glm", "deepseek", "grok", "qwen", "muse", "llama", "mistral", "o3", "o4"):
        if a.startswith(f):
            return f
    return a.split()[0]


def avg_rank(v):
    """Ranks with ties averaged. (Until 2026-12-04 ties were broken by row order, which varies between runs
    because rows come from an unordered set; the shares of lines gone have many ties at 0.)"""
    v = np.asarray(v, float)
    order = np.argsort(v, kind="mergesort")
    r = np.empty(len(v))
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        r[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    if len(x) <= 2:
        return float("nan")
    return float(np.corrcoef(avg_rank(x), avg_rank(y))[0, 1])


def wls(X, y, w, groups=None):
    """Weighted least squares. With groups, standard errors are cluster-robust (sandwich, clusters = agents, small-
    sample factor G / (G - 1)), since an agent contributes up to three period cells (added 2026-12-04)."""
    W = np.sqrt(w)[:, None]
    beta, *_ = np.linalg.lstsq(X * W, y * W[:, 0], rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    bread = np.linalg.pinv((X * W).T @ (X * W))
    if groups is None:
        s2 = float(np.sum(w * resid ** 2) / max(n - k, 1))
        cov = s2 * bread
    else:
        g = np.asarray(groups)
        meat = np.zeros((k, k))
        for u in set(groups):
            m = g == u
            v = (X[m] * (w[m] * resid[m])[:, None]).sum(axis=0)
            meat += np.outer(v, v)
        G = len(set(groups))
        cov = bread @ meat @ bread * G / max(G - 1, 1)
    return beta, np.sqrt(np.diag(cov))


def breadth_prob(d):
    """The breadth sample's selection probability for any reader-pool line of an accepted rewrite, rebuilt from
    sample/call_counts.csv and sample/cells.csv as sample_build.py computed it: rewrite inclusion probability
    (systematic PPS on reader-pool lines, certainty units taken first) times lines drawn over lines in the rewrite.
    Reproduces the stored p of every breadth line. Used for supplement lines, which were drawn separately and
    could also have been drawn by the breadth sample. Added 2026-12-04."""
    import math
    units_by, R = collections.defaultdict(list), {}
    for r in csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))):
        R[r["call_id"]] = int(r["R"])
        units_by[(r["agent"], r["period"])].append((r["call_id"], int(r["R"])))
    alloc = {(r["agent"], r["period"]): int(r["n_lines"])
             for r in csv.DictReader(open(os.path.join(d, "sample", "cells.csv")))}
    pi, per_of = {}, {}
    for cell, units in units_by.items():
        n, units = alloc.get(cell, 0), [u for u in units if u[1] > 0]
        if not n or not units:
            continue
        per = max(1, math.ceil(n / len(units)))
        nr = math.ceil(n / per)
        cert = set()
        while True:
            tot, m = sum(s for c, s in units if c not in cert), nr - len(cert)
            new = [c for c, s in units if c not in cert and m > 0 and m * s / tot >= 1]
            if not new:
                break
            cert.update(new)
        tot, m = sum(s for c, s in units if c not in cert), nr - len(cert)
        for c, s in units:
            pi[c] = 1.0 if c in cert else (m * s / tot if m > 0 else 0.0)
            per_of[c] = per
    return lambda cid: pi[cid] * min(per_of[cid], R[cid]) / R[cid]


def main(d):
    out = []
    bprob = breadth_prob(d)
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    lab = {}
    for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl"))):
        out_, _, fl = reconcile(o)
        lab[o["item_id"]] = {**o, "outcome": out_, "outcome_as_labeled": o["outcome"], "flags": fl}
    cells = {(r["agent"], r["period"]): float(r["p_line"]) for r in csv.DictReader(open(os.path.join(d, "sample", "cells.csv")))}
    calls = list(csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))))
    script = collections.defaultdict(collections.Counter)
    for r in calls:
        for c in ("K1", "K2", "K3", "X1", "R"):
            script[r["period"]][c] += int(r[c])
    sc = {o["id"]: o for o in map(json.loads, open(os.path.join(d, "sample", "screen", "screen_codex.jsonl")))}
    lines = [json.loads(l) for l in open(os.path.join(d, "sample", "lines.jsonl"))]
    # supplement rate per period
    p_sup = {}
    for v, k in key.items():
        if k["src"] == "supplement":
            p_sup[k["period"]] = k["p"]
    # ---------- 1. rule fate
    out.append("1. RULE FATE (lines the screen marks as stating a rule for the agent's own behavior)")
    # reader's rule fate against the three-rater majority on the checked natural rule lines (validation + reserve)
    rconf = collections.defaultdict(collections.Counter)
    for f in ("validation/scored_rows_sonnet_v4.json", "validation/reserve/scored_rows_sonnet_v4.json"):
        for r in json.load(open(os.path.join(d, f))):
            if r["src"] != "challenge" and r.get("rule_maj"):
                rd = (r.get("fates") or {}).get("sonnet_v4") or "blank"
                rconf["preserved" if rd == "preserved" else "blank" if rd == "blank" else "lost"][
                    "preserved" if r["rule_maj"] == "preserved" else "lost"] += 1
    p_pres = {g: (c["preserved"] / sum(c.values()) if sum(c.values()) else 0.0) for g, c in rconf.items()}
    out.append("  reader against the rater majority on " + str(sum(sum(c.values()) for c in rconf.values()))
               + " checked natural rule lines (rows: reader; majority preserved / lost, altered or partly lost): "
               + "; ".join(f"{g} {c['preserved']} / {c['lost']}" for g, c in sorted(rconf.items())))
    # recall of the rule screen (GPT-6.2 Sol): against a second screen by Gemini 4 Neon on the same lines, and
    # against the study lead's 40 natural human labels
    neon_f = os.path.join(d, "sample", "screen", "screen_neon.jsonl")
    if os.path.exists(neon_f):
        nn = {o["id"]: o for o in map(json.loads, open(neon_f))}
        br_ids = {lid(l["call_id"], l["pos"]) for l in lines if l["component"] == "breadth"}
        ids = [i for i in nn if i in sc and i in br_ids]
        tt = sum(1 for i in ids if sc[i]["has_rule"] and nn[i]["has_rule"])
        n_neon = sum(1 for i in ids if nn[i]["has_rule"])
        n_cx = sum(1 for i in ids if sc[i]["has_rule"])
        out.append(f"  rule screen against a second screen (Gemini 4 Neon) on {len(ids)} breadth lines: the screen flags "
                   f"{tt} of the {n_neon} lines Neon calls a rule ({tt / n_neon:.0%}); it flags {n_cx} in all, Neon {n_neon}")
    hc_f = os.path.join(d, "validation", "human_compare.json")
    if os.path.exists(hc_f):
        hn = [r for r in json.load(open(hc_f)) if r["kind"] == "natural"]
        hy = [r for r in hn if r["greg"].get("has_rule") == "yes"]
        sy = [r for r in hn if r["screen_has_rule"]]
        out.append(f"  rule screen against the human labels ({len(hn)} natural lines): the screen flags "
                   f"{sum(1 for r in hy if r['screen_has_rule'])} of the {len(hy)} lines the human calls a rule; the human "
                   f"calls {sum(1 for r in sy if r['greg'].get('has_rule') == 'yes')} of the {len(sy)} screen-flagged lines a rule "
                   f"(the screen is broader: it counts to-dos, settings and parameters)")
    pool, pool_S = [], 0.0  # every period together, for the pooled lines below
    n_label = sum(1 for v, k in key.items() if k["has_rule_screen"] and lab[v].get("not_rule_line"))
    src = collections.Counter(lab[v].get("rule_fate_source") for v, k in key.items() if k["has_rule_screen"] and lab[v].get("rule_fate_source"))
    out.append(f"  rule verdicts completed where the reader left the field empty (complete_rule_fate.py): "
               + "; ".join(f"{s} {n}" for s, n in src.most_common())
               + f". The {n_label} lead-in labels are left out of every rule figure below.")
    DONE = "to-do reported done"
    for per in ("A", "B", "C"):
        rows = []
        for v, k in key.items():
            if k["period"] != per or not k["has_rule_screen"] or lab[v].get("not_rule_line"):
                continue
            # breadth rows carry their own line probability; for supplement rows it is the probability the
            # breadth design would have given the line (breadth_prob, exact for all 2,195 breadth lines)
            pb = k["p"] if k["src"] == "breadth" else bprob(k["call_id"])
            pc = 1 - (1 - pb) * (1 - p_sup[per])
            rows.append((1 / pc, lab[v].get("rule_fate") or "blank", ROLL[lab[v]["outcome"]],
                         "partly_lost_doubtful" in lab[v]["flags"], bool(lab[v].get("todo_done"))))
            pool.append((1 / pc, lab[v].get("rule_fate") or "blank", lab[v]["outcome_as_labeled"], lab[v].get("direction") or "",
                         bool(lab[v].get("todo_done"))))
        W = sum(r[0] for r in rows)
        fate, fate2 = collections.Counter(), collections.Counter()
        for w, f, _, doubt, _ in rows:
            fate[f] += w
            fate2["altered" if doubt else f] += w
        # rule lines in the reader pool, estimated
        n_rule_R = W
        # script-resolved rule lines: share of screen_S sample lines with has_rule, times the exact script count
        ss = [l for l in lines if l["component"] == "screen_S" and l["period"] == per]
        pos = [l for l in ss if sc.get(lid(l["call_id"], l["pos"]), {}).get("has_rule")]
        share_S = len(pos) / len(ss) if ss else 0
        n_rule_S = share_S * (script[per]["K1"] + script[per]["K2"] + script[per]["K3"])
        tot = n_rule_R + n_rule_S
        pool_S += n_rule_S
        fate3 = collections.Counter()
        for w, f, _, _, done in rows:
            fate3[DONE if done else f] += w
        out.append(f"  period {per}: rule lines read {len(rows)}; estimated rule lines in the reader pool {n_rule_R:,.0f}, "
                   f"among script-resolved lines {n_rule_S:,.0f} ({share_S:.1%} of {len(ss)} screened script lines)")
        out.append("    reader-pool rule lines: " + ", ".join(f"{f} {v / W:.0%}" for f, v in fate.most_common()))
        out.append(f"    doubtful 'partly lost' ({sum(1 for r in rows if r[3])} lines) counted as altered instead: " + ", ".join(
            f"{f} {v / W:.0%}" for f, v in fate2.most_common()))
        out.append("    all rule lines: " + ", ".join(
            f"{f} {(v + (n_rule_S if f == 'preserved' else 0)) / tot:.0%}" for f, v in
            sorted(fate.items(), key=lambda x: -x[1])))
        out.append("    all rule lines, finished to-dos shown apart: " + ", ".join(
            f"{f} {(v + (n_rule_S if f == 'preserved' else 0)) / tot:.0%}" for f, v in
            sorted(fate3.items(), key=lambda x: -x[1])))
        corr = sum(v * p_pres.get("preserved" if f == "preserved" else "blank" if f == "blank" else "lost", 0.0)
                   for f, v in fate.items())
        out.append(f"    preserved, corrected to the raters: reader-pool rule lines {corr / W:.0%}, all rule lines "
                   f"{(corr + n_rule_S) / tot:.0%} (the correction rests on few checked lines; see the table above)")
    PW = sum(r[0] for r in pool)
    ptot = PW + pool_S
    pf = collections.Counter()
    pf3 = collections.Counter()
    for w, f, _, _, done in pool:
        pf[f] += w
        pf3[DONE if done else f] += w
    out.append(f"  all periods pooled: rule lines read {len(pool)}; estimated rule lines in the reader pool {PW:,.0f}, "
               f"among script-resolved lines {pool_S:,.0f}")
    out.append(f"    all rule lines: preserved by the script {pool_S / ptot:.1%}, " + ", ".join(
        (f"preserved by the reader {v / ptot:.1%}" if f == "preserved" else f"{f} {v / ptot:.1%}")
        for f, v in pf.most_common()))
    for name in ("preserved", "blank", "gone", "altered"):
        sub = collections.Counter()
        for w, f, o, dr, _ in pool:
            if f == name:
                sub[(dr or "no direction") if name == "altered" else o] += w
        if not sub:
            continue
        out.append(f"    {name}, by {'direction' if name == 'altered' else 'reader outcome'} (share of all rule lines): "
                   + ", ".join(f"{o} {v / ptot:.1%}" for o, v in sub.most_common()))
    out.append(f"    all rule lines, finished to-dos shown apart: preserved by the script {pool_S / ptot:.1%}, " + ", ".join(
        (f"preserved by the reader {v / ptot:.1%}" if f == "preserved" else f"{f} {v / ptot:.1%}")
        for f, v in pf3.most_common()))
    for name in ("gone", "altered", "partly lost"):
        sub3 = collections.Counter()
        for w, f, o, dr, done in pool:
            if f == name and not done:
                sub3[(dr or "no direction") if name == "altered" else o] += w
        out.append(f"    {name} with finished to-dos apart, by {'direction' if name == 'altered' else 'reader outcome'} "
                   f"(share of all rule lines): " + ", ".join(f"{o} {v / ptot:.1%}" for o, v in sub3.most_common()))
    dn = collections.Counter()
    for w, f, o, dr, done in pool:
        if done:
            dn[f] += w
    out.append("    finished to-dos, by the rule verdict the reader gave (share of all rule lines): "
               + ", ".join(f"{f} {v / ptot:.1%}" for f, v in dn.most_common()))
    # ---------- 2. audit bounds
    out.append("\n2. SCRIPT AUDIT: 0 of 150 audited script lines changed meaning in their new place (word for word "
               "100: 60 random, 40 risk; format only 25; duplicate removed 25).")
    out.append("   Upper 95% bounds (rule of three): word for word 3/60 random = 5%; format only and duplicate removed "
               "3/25 = 12%.")
    for per in ("A", "B", "C"):
        s = script[per]
        moved = 0.05 * s["K1"] + 0.12 * (s["K2"] + s["K3"])
        content_est = None
        out.append(f"   period {per}: at those bounds up to {moved:,.0f} script lines would move from same to changed "
                   f"(of {s['K1'] + s['K2'] + s['K3']:,} script lines)")
    # ---------- 3. capability
    eci = {}
    for r in csv.DictReader(open(os.path.join(d, "eci_by_agent.csv"))):
        if r["eci"]:
            eci[r["agent"]] = float(r["eci"])
    comp = collections.defaultdict(lambda: [0, 0])
    cs = collections.defaultdict(collections.Counter)
    for r in calls:
        k = (r["agent"], r["period"])
        comp[k][0] += int(r["new_chars"]); comp[k][1] += int(r["old_chars"])
        for c in ("K1", "K2", "K3", "X1", "R"):
            cs[k][c] += int(r[c])
    by = collections.defaultdict(list)
    for v, k in key.items():
        if k["src"] == "breadth":
            by[(k["agent"], k["period"])].append((1 / k["p"], ROLL[lab[v]["outcome"]]))
    POOLED = {}
    for per in ("A", "B", "C"):
        t = collections.Counter()
        for (ag, p_), ls in by.items():
            if p_ == per:
                for w, ro in ls:
                    t[ro] += w
        c_ = sum(t[x] for x in CONTENT)
        POOLED[per] = {x: t[x] / c_ for x in CONTENT}
    rows = []
    for (ag, per), ls in by.items():
        c = cs[(ag, per)]
        same0 = c["K1"] + c["K2"] + c["K3"]
        T = collections.Counter({"same": same0})
        for w, ro in ls:
            T[ro] += w
        content = sum(T[x] for x in CONTENT)
        if not content:
            continue
        res = {}
        rfrac = sum(w for w, ro in ls if ro in CONTENT) / content  # reader-pool share of the content lines
        for x in ("same", "changed", "gone"):
            share = T[x] / content
            n = len(ls)
            z = [w * ((ro == x) - share * (ro in CONTENT)) for w, ro in ls]
            zb = sum(z) / n
            var = (n / (n - 1) * sum((q - zb) ** 2 for q in z) / content ** 2) if n > 1 else float("nan")
            # floor: binomial variance of the reader-pool part at the period's pooled reader-pool rate, so a cell
            # with no sampled line of this outcome does not get zero variance (and unlimited weight)
            pbar = POOLED[per][x]
            res[x] = (share, max(var, rfrac ** 2 * pbar * (1 - pbar) / n))
        rows.append({"agent": ag, "period": per, "eci": eci.get(ag), "comp": comp[(ag, per)][0] / max(comp[(ag, per)][1], 1),
                     "fam": family(ag), "n": len(ls), **{x: res[x] for x in res}})
    have = [r for r in rows if r["eci"] is not None]
    out.append(f"\n3. CAPABILITY (exploratory): agent-period cells {len(rows)}, with an ECI score {len(have)} "
               f"({len({r['agent'] for r in have})} agents); missing ECI: "
               + ", ".join(sorted({r['agent'] for r in rows if r['eci'] is None})))
    for x in ("same", "changed", "gone"):
        out.append(f"  share {x}:")
        for per in ("A", "B", "C"):
            rs = [r for r in have if r["period"] == per]
            out.append(f"    period {per} ({len(rs)} agents): Spearman with ECI {spearman([r['eci'] for r in rs], [r[x][0] for r in rs]):+.2f}; "
                       f"with compression (new/old chars) {spearman([r['comp'] for r in rs], [r[x][0] for r in rs]):+.2f}")
        y = np.array([r[x][0] for r in have])
        ags = [r["agent"] for r in have]
        w = np.array([1 / max(r[x][1], 1e-4) for r in have])
        e = np.array([r["eci"] for r in have]); e = (e - e.mean()) / e.std()
        cp = np.array([r["comp"] for r in have]); cp = (cp - cp.mean()) / cp.std()
        pers = np.array([[r["period"] == "B", r["period"] == "C"] for r in have], dtype=float)
        fams = sorted({r["fam"] for r in have})
        F = np.array([[r["fam"] == f for f in fams[1:]] for r in have], dtype=float)
        one = np.ones((len(have), 1))
        for name, X in (("unadjusted", np.hstack([one, e[:, None], pers])),
                        ("adjusted for compression", np.hstack([one, e[:, None], cp[:, None], pers])),
                        ("adjusted for family", np.hstack([one, e[:, None], pers, F]))):
            b, s = wls(X, y, w, ags)
            out.append(f"    pooled WLS, period fixed effects, {name}: change in share per 1 SD of ECI "
                       f"{b[1]:+.3f} (SE {s[1]:.3f}, clustered by agent)")
        keep = np.array([r["agent"] != "Claude 3 Opus" for r in have])
        b, s = wls(np.hstack([one, e[:, None], pers])[keep], y[keep], w[keep], list(np.array(ags)[keep]))
        out.append(f"    pooled WLS, period fixed effects, unadjusted, without Claude 3 Opus (lowest ECI): "
                   f"{b[1]:+.3f} (SE {s[1]:.3f})")
        for per in ("A", "B", "C"):
            rs = [r for r in have if r["period"] == per and r["agent"] != "Claude 3 Opus"]
            out.append(f"      period {per} Spearman without Claude 3 Opus: "
                       f"{spearman([r['eci'] for r in rs], [r[x][0] for r in rs]):+.2f}")
    out.append("  ECI against compression (Spearman, by period): " + ", ".join(
        f"{per} {spearman([r['eci'] for r in have if r['period'] == per], [r['comp'] for r in have if r['period'] == per]):+.2f}"
        for per in ("A", "B", "C")))
    out.append("  per agent-period (share same, changed, gone; ECI; compression; lines read):")
    for r in sorted(rows, key=lambda r: (r["period"], -(r["eci"] or 0))):
        out.append(f"    {r['period']} {r['agent']:<24} same {r['same'][0]:.0%} changed {r['changed'][0]:.0%} gone {r['gone'][0]:.0%}; "
                   f"ECI {r['eci'] if r['eci'] is not None else 'n/a'}; compression {r['comp']:.2f}; n {r['n']}")
    txt = "\n".join(out)
    open(os.path.join(d, "production", "estimates_secondary_v1.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1])
