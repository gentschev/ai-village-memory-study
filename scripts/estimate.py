"""First-pass estimates (SAMPLE_PLAN_v4, "Estimation"). Added 2026-11-29.
Primary estimand: fate of an old-memory line occurrence across one accepted rewrite, by period, roll-ups same /
updated / changed / gone; X1 and X2 ("not judged") reported outside the content denominator.
Population total per outcome = exact script-stage counts (sample/call_counts.csv: K1 word for word, K2 format
only, K3 duplicate removed, X1 separators) + the reader pool R estimated from breadth lines weighted by 1/p
(production/reader_v4.jsonl, Claude Sonnet 5.5 on reader v4; read through reader_v4_complete.jsonl, which
completes empty rule verdicts, see complete_rule_fate.py). Variance: with-replacement approximation within
agent-period strata, one line per rewrite so lines are the clusters; shares by linearization of the ratio.
Corrected range: reader labels mapped to the three-rater majority through the reader-to-majority roll-up
confusion on the 135 checked natural lines (validation 97 + reserve 38), applied to the reader-pool totals.
Also reported: agent-equal means of the reader-pool shares and (added 2026-12-04) of the overall shares, since the
headline shares weight every line occurrence equally and so lean toward agents that rewrite often; and rule fate
on screen-positive breadth lines (weighted). The rule supplement and the script-audit correction are not yet folded in.
Sensitivity (added 2026-12-04): the script stage settles a kept line before asking whether it is structural, so
kept separators and headings sit in the content count as "same", while the reader codes most headings it meets
as not judged. From the 1,000 screened script-settled lines per period (sample/lines.jsonl, component screen_S)
the share that are pure separators (no letter or digit) or flagged headings is taken out of "same" and of the
content total; headings often carry content, so removing all of them is an upper bound on the effect.
Line outcomes are reconciled with the rule fate first (label_rules.py, 11-30); output estimates_v1.txt.
Usage: python -I scripts/estimate.py data/derived/rewrites"""
import collections, csv, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402

ROLL = {"K1": "same", "K2": "same", "K3": "same", "K4": "same", "K5": "same", "K6": "same", "U1": "updated",
        "C1": "changed", "C2": "changed", "G1": "gone", "X1": "not judged", "X2": "not judged"}
CONTENT = ("same", "updated", "changed", "gone")


def confusion(d):
    """P(majority roll-up | reader roll-up) from the checked natural lines, v4 reader."""
    m = collections.defaultdict(collections.Counter)
    for f in ("validation/scored_rows_sonnet_v4.json", "validation/reserve/scored_rows_sonnet_v4.json"):
        for r in json.load(open(os.path.join(d, f))):
            if r["src"] != "challenge" and r["majr"] and r["out"]["sonnet_v4"]:
                m[ROLL[r["out"]["sonnet_v4"]]][r["majr"]] += 1
    n = sum(sum(c.values()) for c in m.values())
    return {k: {t: v / sum(c.values()) for t, v in c.items()} for k, c in m.items()}, n, m


def main(d):
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    lab, nflag = {}, collections.Counter()
    for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl"))):
        out_, _, fl = reconcile(o)
        nflag.update(fl)
        lab[o["item_id"]] = {**o, "outcome": out_, "outcome_as_labeled": o["outcome"]}
    script = collections.defaultdict(collections.Counter)
    script_ag = collections.defaultdict(int)  # (period, agent) -> script-settled content lines
    for r in csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))):
        for c in ("K1", "K2", "K3", "X1", "R"):
            script[r["period"]][c] += int(r[c])
        script_ag[(r["period"], r["agent"])] += int(r["K1"]) + int(r["K2"]) + int(r["K3"])
    conf, nconf, mconf = confusion(d)
    struct = collections.defaultdict(collections.Counter)
    for l in map(json.loads, open(os.path.join(d, "sample", "lines.jsonl"))):
        if l["component"] == "screen_S":
            sep = not re.search(r"[A-Za-z0-9]", l["text"])
            struct[l["period"]]["n"] += 1
            struct[l["period"]]["sep"] += sep
            struct[l["period"]]["head"] += bool(l["is_heading"]) and not sep
    split = {}
    for f, lab_ in (("validation/scored_rows_sonnet_v4.json", "development set"),
                    ("validation/reserve/scored_rows_sonnet_v4.json", "held-back reserve")):
        rr = [r for r in json.load(open(os.path.join(d, f))) if r["src"] != "challenge" and r["majr"] and r["out"]["sonnet_v4"]]
        split[lab_] = (sum(ROLL[r["out"]["sonnet_v4"]] == r["majr"] for r in rr), len(rr))
    out = [f"Reconciliation (scripts/label_rules.py) over all {len(lab)} production labels: "
           + ", ".join(f"{k} {v}" for k, v in nflag.items()), ""]
    out += [f"Reader-to-majority roll-up confusion from {nconf} checked natural lines (rows: reader; counts):"]
    for k, c in sorted(mconf.items()):
        out.append(f"  reader {k}: " + ", ".join(f"{t} {v}" for t, v in c.most_common()))
    out.append("  reader agrees with the majority on " + "; ".join(f"{a} of {n} ({lab_})" for lab_, (a, n) in split.items())
               + ". The development set informed revisions of the reader prompt; the reserve did not.")
    for per in ("A", "B", "C"):
        br = [(v, k) for v, k in key.items() if k["src"] == "breadth" and k["period"] == per]
        strata = collections.defaultdict(list)
        for v, k in br:
            strata[k["agent"]].append((1 / k["p"], ROLL[lab[v]["outcome"]], lab[v]["outcome"]))
        sc = script[per]
        est_R = sum(w for s in strata.values() for w, _, _ in s)
        # totals: script + weighted reader pool
        tot = collections.Counter({"same": sc["K1"] + sc["K2"] + sc["K3"], "not judged": sc["X1"]})
        rtot = collections.Counter()
        for s in strata.values():
            for w, ro, _ in s:
                rtot[ro] += w
        tot.update(rtot)
        content = sum(tot[c] for c in CONTENT)
        # variance of share_c = (T_c - s_c * T_content)/T_content, linearized, with-replacement within strata
        def se(c):
            share = tot[c] / content
            var = 0.0
            for s in strata.values():
                n = len(s)
                if n < 2:
                    continue
                z = [w * ((ro == c) - share * (ro in CONTENT)) for w, ro, _ in s]
                zb = sum(z) / n
                var += n / (n - 1) * sum((x - zb) ** 2 for x in z)
            return math.sqrt(var) / content
        # corrected: reader-pool totals redistributed by P(majority | reader)
        corr = collections.Counter({"same": sc["K1"] + sc["K2"] + sc["K3"], "not judged": sc["X1"]})
        for ro, w in rtot.items():
            for t, p in conf.get(ro, {ro: 1.0}).items():
                corr[t] += w * p
        ccontent = sum(corr[c] for c in CONTENT)
        # agent-equal mean of reader-pool content shares
        ag = []
        for s in strata.values():
            cw = sum(w for w, ro, _ in s if ro in CONTENT)
            if cw:
                ag.append({c: sum(w for w, ro, _ in s if ro == c) / cw for c in CONTENT})
        allines = sum(sc[c] for c in ("K1", "K2", "K3", "X1", "R"))
        out.append(f"\nPERIOD {per}: {allines:,} old lines in accepted rewrites; script word for word {sc['K1']:,}, "
                   f"format only {sc['K2']:,}, duplicate removed {sc['K3']:,}, separators {sc['X1']:,}, reader pool "
                   f"{sc['R']:,} (breadth estimate {est_R:,.0f}); breadth lines read {len(br)} in {len(strata)} agent strata")
        out.append(f"  not judged (structural or unclear): {tot['not judged'] / (content + tot['not judged']):.1%} of all lines")
        for c in CONTENT:
            s_ = tot[c] / content
            out.append(f"  {c:8s} {s_:6.1%} (95% CI {s_ - 1.96 * se(c):.1%} to {s_ + 1.96 * se(c):.1%}); corrected to raters "
                       f"{corr[c] / ccontent:.1%}; reader pool only, agent-equal mean "
                       f"{sum(a[c] for a in ag) / len(ag):.1%}")
        rp = collections.Counter()
        for s in strata.values():
            for w, ro, o in s:
                rp[o] += w
        rc = sum(rp[o] for o in rp if ROLL[o] in CONTENT)
        out.append("  reader pool, detailed (content share): " + ", ".join(
            f"{o} {rp[o] / rc:.1%}" for o in sorted(rp) if ROLL[o] in CONTENT))
        # agent-equal means of the overall shares (script counts plus the agent's weighted reader-pool lines)
        ae = []
        for a_, s in strata.items():
            t = collections.Counter({"same": script_ag[(per, a_)]})
            for w, ro, _ in s:
                t[ro] += w
            cw = sum(t[c] for c in CONTENT)
            if cw:
                ae.append({c: t[c] / cw for c in CONTENT})
        med = lambda c: sorted(a[c] for a in ae)[len(ae) // 2]
        out.append(f"  each agent counted once ({len(ae)} agents): mean " + ", ".join(
            f"{c} {sum(a[c] for a in ae) / len(ae):.1%}" for c in CONTENT) + "; median " + ", ".join(
            f"{c} {med(c):.1%}" for c in CONTENT))
        st, S = struct[per], sc["K1"] + sc["K2"] + sc["K3"]
        for lab_, k in (("kept separators", st["sep"]), ("kept separators and all kept headings", st["sep"] + st["head"])):
            rm = S * k / st["n"]
            out.append(f"  sensitivity, {lab_} taken out of the content count ({k} of {st['n']} screened script lines): "
                       + ", ".join(f"{c} {(tot[c] - (rm if c == 'same' else 0)) / (content - rm):.1%}" for c in CONTENT))
    # rule fate, screen-positive breadth lines, weighted
    out.append("\nRULE FATE, screen-positive breadth lines (weighted by 1/p; supplement not yet folded in)")
    for per in ("A", "B", "C", None):
        rows = [(1 / k["p"], lab[v].get("rule_fate") or "(blank)") for v, k in key.items()
                if k["src"] == "breadth" and k["has_rule_screen"] and not lab[v].get("not_rule_line")
                and (per is None or k["period"] == per)]
        w = sum(x for x, _ in rows)
        c = collections.Counter()
        for x, f in rows:
            c[f] += x
        out.append(f"  {per or 'all'} (n={len(rows)}): " + ", ".join(f"{f} {v / w:.0%}" for f, v in c.most_common()))
    sup = [lab[v].get("rule_fate") or "(blank)" for v, k in key.items()
           if k["src"] == "supplement" and not lab[v].get("not_rule_line")]
    out.append(f"  rule supplement, unweighted (n={len(sup)}): " + ", ".join(
        f"{f} {n / len(sup):.0%}" for f, n in collections.Counter(sup).most_common()))
    txt = "\n".join(out)
    open(os.path.join(d, "production", "estimates_v1.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1])
