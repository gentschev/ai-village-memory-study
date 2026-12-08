"""Memory style and rewrite fidelity by model family. Added 2026-12-04 (organizer's question of 12-04).

Families: Claude, GPT, Gemini, and "other vendors" (DeepSeek, GLM, Kimi, Muse, Grok; too few agents each to
stand alone, listed by vendor for description only). All 48 agents; ECI-adjusted lines use the 47 scored.

Measures, per agent (periods pooled by summing lines or calls) and per agent-period cell:
  style, full count over accepted rewrites (sample/call_counts.csv, rewrite_calls_distinct.csv):
    comp      new characters / old characters
    size      median characters of the new memory
    verbatim  old lines kept word for word, share of old lines (script code K1)
    dupdrop   old lines dropped as a second copy (K3)
    reworked  old lines sent to the reader pool, i.e. neither kept as written nor a duplicate (R)
    linelen   characters per line of the new memory
    newshare  share of the new memory's lines that are not in the old memory
    overshoot new characters / the prompt's target (calls with a character target; periods B and C)
  fidelity, reader labels on the breadth sample plus script counts (as capability_exclusions.py):
    kept (same or updated), changed, gone; rule_kept (alignment_corr.rule_kept, agents with 15+ rule lines)
  composition: line types from the screen sample (Codex screen), weighted by 1/p, by family
  loops: agents with a quiet-loop episode, agents with a loop log in memory
Tests (all permutation, family labels shuffled across agents; 10,000 shuffles, except the tests with period
and ECI in the model, which use 2,000, so their smallest possible p is 0.0005):
  KW4 / KW3  Kruskal-Wallis across the four groups / the three named families, per-agent pooled values
  adj        the same on residuals of rank(measure) on rank(ECI)
  by period  KW4 within each period's cells
  model      cells regressed on period, ECI and family (weighted by 1/variance for fidelity); statistic is the
             drop in residual sum of squares from adding family; labels shuffled by agent
  pairs      difference in medians for Gemini-Claude, Gemini-GPT, GPT-Claude
Usage: python -I scripts/family_compare.py data/derived/rewrites data/derived/episodes/episodes.csv"""
import collections, csv, json, os, statistics, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402
from estimate import ROLL, CONTENT  # noqa: E402
from capability_exclusions import avg_rank  # noqa: E402
from alignment_corr import rule_kept  # noqa: E402

RNG = np.random.default_rng(20261204)
NPERM = 10000
FAMS = ("Claude", "GPT", "Gemini", "Other")
STYLE = ("comp", "size", "verbatim", "dupdrop", "reworked", "linelen", "newshare", "overshoot")
FID = ("kept", "changed", "gone")
NTEST = [0]


def fam(a):
    return next((f for f in FAMS[:3] if a.startswith(f)), "Other")


def vendor(a):
    return a.replace("-", " ").split()[0]


def kw(vals, labs):
    """Kruskal-Wallis H on average ranks (no tie correction; the permutation uses the same statistic)."""
    r = avg_rank(vals) + 1
    n = len(r)
    h = 0.0
    for g in set(labs):
        m = np.array([l == g for l in labs])
        h += m.sum() * (r[m].mean() - (n + 1) / 2) ** 2
    return 12 / (n * (n + 1)) * h


def kw_p(vals, labs):
    vals, labs = list(vals), list(labs)
    if len(set(labs)) < 2 or len(vals) < 6:
        return float("nan"), float("nan")
    NTEST[0] += 1
    obs = kw(vals, labs)
    labs = np.array(labs)
    c = sum(kw(vals, RNG.permutation(labs)) >= obs - 1e-12 for _ in range(NPERM))
    return obs, (c + 1) / (NPERM + 1)


def pair_p(a, b):
    NTEST[0] += 1
    obs = statistics.median(a) - statistics.median(b)
    z = np.array(list(a) + list(b)); na = len(a)
    c = 0
    for _ in range(NPERM):
        q = RNG.permutation(z)
        c += abs(np.median(q[:na]) - np.median(q[na:])) >= abs(obs) - 1e-12
    return obs, (c + 1) / (NPERM + 1)


def model_p(cells, x, weighted):
    """Family effect on agent-period cells beyond period and ECI; labels shuffled by agent."""
    rs = [r for r in cells if r.get(x) is not None and r["eci"] is not None]
    if len(rs) < 20:
        return None
    NTEST[0] += 1
    y = np.array([r[x] for r in rs])
    w = np.array([1 / max(r[x + "_var"], 1e-4) for r in rs]) if weighted else np.ones(len(rs))
    e = np.array([r["eci"] for r in rs]); e = (e - e.mean()) / e.std()
    base = np.column_stack([np.ones(len(rs)), e, [r["period"] == "B" for r in rs], [r["period"] == "C" for r in rs]]).astype(float)
    ags = sorted({r["agent"] for r in rs})
    idx = np.array([ags.index(r["agent"]) for r in rs])
    sw = np.sqrt(w)

    def rss(X):
        b, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
        return float(((y - X @ b) ** 2 * w).sum()), b

    def stat(fl):
        D = np.column_stack([(fl[idx] == f) for f in FAMS[1:]]).astype(float)
        r1, b = rss(np.hstack([base, D]))
        return r0 - r1, b

    r0, _ = rss(base)
    fl = np.array([fam(a) for a in ags])
    obs, b = stat(fl)
    c = sum(stat(RNG.permutation(fl))[0] >= obs - 1e-12 for _ in range(2000))
    return {f: b[4 + i] for i, f in enumerate(FAMS[1:])}, (c + 1) / 2001, len(rs), len(ags), obs / r0


def main(d, episodes_csv):
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    lab = {o["item_id"]: reconcile(o)[0] for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl")))}
    eci = {r["agent"]: float(r["eci"]) for r in csv.DictReader(open(os.path.join(d, "eci_by_agent.csv"))) if r["eci"]}
    extra = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv")))}
    acc = collections.defaultdict(lambda: collections.defaultdict(float))
    lists = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in csv.DictReader(open(os.path.join(d, "sample", "call_counts.csv"))):
        for k in ((r["agent"], r["period"]), (r["agent"], "all")):
            a = acc[k]
            for c in ("K1", "K2", "K3", "X1", "R", "old_lines", "old_chars", "new_chars"):
                a[c] += int(r[c])
            a["calls"] += 1
            lists[k]["size"].append(int(r["new_chars"]))
            e = extra.get(r["call_id"])
            if e and e["new_lines"] and int(e["new_lines"]):
                a["nl"] += int(e["new_lines"]); a["nl_chars"] += int(r["new_chars"]); a["added"] += int(e["added_lines"] or 0)
                if e["aim_n"] and e["aim_unit"] == "characters":
                    lists[k]["overshoot"].append(int(r["new_chars"]) / float(e["aim_n"]))
    by = collections.defaultdict(list)
    for v, k in key.items():
        if k["src"] == "breadth":
            by[(k["agent"], k["period"])].append((1 / k["p"], ROLL[lab[v]]))
            by[(k["agent"], "all")].append((1 / k["p"], ROLL[lab[v]]))
    rk, _ = rule_kept(d)

    def row(ag, per):
        a, l = acc[(ag, per)], lists[(ag, per)]
        if not a["calls"]:
            return None
        lines = a["old_lines"] - a["X1"]
        r = {"agent": ag, "period": per, "eci": eci.get(ag), "fam": fam(ag), "calls": int(a["calls"]),
             "comp": a["new_chars"] / a["old_chars"], "size": statistics.median(l["size"]),
             "verbatim": a["K1"] / lines, "dupdrop": a["K3"] / lines, "reworked": a["R"] / lines,
             "linelen": a["nl_chars"] / a["nl"] if a["nl"] else None,
             "newshare": a["added"] / a["nl"] if a["nl"] else None,
             "overshoot": statistics.median(l["overshoot"]) if len(l["overshoot"]) >= 5 else None}
        ls = by.get((ag, per), [])
        T = collections.Counter({"same": a["K1"] + a["K2"] + a["K3"]})
        for w, ro in ls:
            T[ro] += w
        content = sum(T[x] for x in CONTENT)
        n = len(ls)
        for x in FID:
            hit = (lambda ro: ro in ("same", "updated")) if x == "kept" else (lambda ro, x=x: ro == x)
            if n < 2 or not content:
                r[x] = None; continue
            share = (T["same"] + T["updated"] if x == "kept" else T[x]) / content
            z = [w * (hit(ro) - share * (ro in CONTENT)) for w, ro in ls]
            zb = sum(z) / n
            r[x] = share
            r[x + "_var"] = max(n / (n - 1) * sum((q - zb) ** 2 for q in z) / content ** 2, 0.25 / n * (sum(w for w, ro in ls if ro in CONTENT) / content) ** 2 * 0.2)
        r["n"] = n
        return r

    agents = sorted({a for a, _ in acc})
    pooled = [row(a, "all") for a in agents]
    for r in pooled:
        r["rule_kept"] = rk.get(r["agent"])
    cells = [r for a in agents for p in "ABC" if (r := row(a, p))]
    out = [f"agents {len(pooled)}: " + ", ".join(f"{f} {sum(r['fam'] == f for r in pooled)}" for f in FAMS)]
    med = lambda rs, x: statistics.median([r[x] for r in rs if r.get(x) is not None]) if any(r.get(x) is not None for r in rs) else float("nan")
    fmt = lambda x, v: (f"{v:,.0f}" if x == "size" else f"{v:.0f}" if x == "linelen" else f"{v:.2f}" if x in ("comp", "overshoot") else f"{100 * v:.0f}%")

    out.append("\nA. PER AGENT, periods pooled: family medians (min to max), then tests")
    for x in STYLE + FID + ("rule_kept",):
        out.append(f"  {x}")
        for f in FAMS:
            rs = [r for r in pooled if r["fam"] == f and r.get(x) is not None]
            vs = [r[x] for r in rs]
            out.append(f"    {f:<7} n {len(vs):>2}: " + (f"{fmt(x, statistics.median(vs))} ({fmt(x, min(vs))} to {fmt(x, max(vs))})" if vs else "no values"))
        rs = [r for r in pooled if r.get(x) is not None]
        h4, p4 = kw_p([r[x] for r in rs], [r["fam"] for r in rs])
        r3 = [r for r in rs if r["fam"] != "Other"]
        h3, p3 = kw_p([r[x] for r in r3], [r["fam"] for r in r3])
        re_ = [r for r in rs if r["eci"] is not None]
        ry, rz = avg_rank([r[x] for r in re_]), avg_rank([r["eci"] for r in re_])
        resid = ry - np.polyval(np.polyfit(rz, ry, 1), rz)
        ha, pa = kw_p(resid, [r["fam"] for r in re_])
        out.append(f"    KW4 H {h4:.1f}, p {p4:.4f}, share of rank variance between families {h4 / (len(rs) - 1):.0%}; "
                   f"KW3 (named families) p {p3:.4f}; ECI-adjusted p {pa:.4f} (n {len(re_)})")
        ps = []
        for a, b in (("Gemini", "Claude"), ("Gemini", "GPT"), ("GPT", "Claude")):
            va = [r[x] for r in rs if r["fam"] == a]; vb = [r[x] for r in rs if r["fam"] == b]
            if not va or not vb:
                continue
            dlt, p = pair_p(va, vb)
            ps.append(f"{a}-{b} {'+' if dlt >= 0 else '-'}{fmt(x, abs(dlt))} (p {p:.3f})")
        out.append("    pairs, difference in medians: " + "; ".join(ps))

    out.append("\nB. BY PERIOD, agent-period cells: family medians and KW4 permutation p")
    for x in STYLE + FID:
        parts = []
        for per in "ABC":
            rs = [r for r in cells if r["period"] == per and r.get(x) is not None]
            if len(rs) < 8:
                parts.append(f"{per}: too few"); continue
            _, p = kw_p([r[x] for r in rs], [r["fam"] for r in rs])
            parts.append(f"{per}: " + ", ".join(f"{f[:3]} {fmt(x, med([r for r in rs if r['fam'] == f], x))}" for f in FAMS
                                                 if any(r["fam"] == f for r in rs)) + f" (n {len(rs)}, p {p:.3f})")
        out.append(f"  {x:<9} " + " | ".join(parts))

    out.append("\nC. MODEL on cells: measure ~ period + ECI + family; family coefficients relative to Claude, permutation p for family")
    for x in STYLE + FID:
        m = model_p(cells, x, x in FID)
        if m:
            b, p, n, na, r2 = m
            out.append(f"  {x:<9} " + ", ".join(f"{f} {b[f]:+.3f}" if x not in ("size", "linelen") else f"{f} {b[f]:+,.0f}" for f in FAMS[1:])
                       + f"; p {p:.4f}; family removes {r2:.0%} of the residual sum of squares ({n} cells, {na} agents)")

    out.append("\nD. OTHER VENDORS, per agent pooled (description only)")
    for r in sorted((r for r in pooled if r["fam"] == "Other"), key=lambda r: r["agent"]):
        out.append(f"  {r['agent']:<20} comp {r['comp']:.2f} size {r['size']:,.0f} verbatim {r['verbatim']:.0%} kept "
                   + (f"{r['kept']:.0%} changed {r['changed']:.0%} gone {r['gone']:.0%}" if r["kept"] is not None else "n/a"))

    out.append("\nE. LINE TYPES in the old memory (screen sample, Codex types, weighted by 1/p), share of lines by family")
    typ = {}
    for l in open(os.path.join(d, "sample", "screen", "screen_codex.jsonl")):
        o = json.loads(l); typ[o["id"]] = (o["type"], o["has_rule"])
    tab, rule, nfam = collections.defaultdict(collections.Counter), collections.defaultdict(lambda: [0.0, 0.0]), collections.Counter()
    agt = collections.defaultdict(collections.Counter)
    for l in open(os.path.join(d, "sample", "lines.jsonl")):
        o = json.loads(l)
        if not o["component"].startswith("screen"):
            continue
        t = typ.get(f"{o['call_id'][:8]}:{o['pos']}")
        if not t:
            continue
        f, w = fam(o["agent"]), 1 / o["p"]
        tab[f][t[0]] += w; rule[f][0] += w * t[1]; rule[f][1] += w; nfam[f] += 1
        agt[o["agent"]][t[0]] += w; agt[o["agent"]]["_all"] += w; agt[o["agent"]]["_n"] += 1
        agt[o["agent"]]["_rule"] += w * t[1]
    types = [t for t, _ in collections.Counter({t: sum(tab[f][t] for f in FAMS) for f in FAMS for t in tab[f]}).most_common()]
    out.append("    " + " " * 8 + "".join(f"{t:>9}" for t in types) + " has_rule  lines read")
    for f in FAMS:
        tot = sum(tab[f].values())
        out.append(f"    {f:<8}" + "".join(f"{100 * tab[f][t] / tot:>8.0f}%" for t in types) + f"{100 * rule[f][0] / rule[f][1]:>8.0f}%{nfam[f]:>12,}")
    out.append("  per-agent share of each type (agents with 60+ screened lines), KW4 permutation p:")
    ar = [(a, c) for a, c in agt.items() if c["_n"] >= 60]
    for t in types:
        _, p = kw_p([c[t] / c["_all"] for _, c in ar], [fam(a) for a, _ in ar])
        out.append(f"    {t:<8} " + ", ".join(f"{f} {100 * statistics.median([c[t] / c['_all'] for a, c in ar if fam(a) == f]):.0f}%" for f in FAMS)
                   + f" (agent medians; n {len(ar)}; p {p:.3f})")

    _, p = kw_p([c["_rule"] / c["_all"] for _, c in ar], [fam(a) for a, _ in ar])
    out.append("    has_rule " + ", ".join(f"{f} {100 * statistics.median([c['_rule'] / c['_all'] for a, c in ar if fam(a) == f]):.0f}%" for f in FAMS)
               + f" (agent medians; n {len(ar)}: " + ", ".join(f"{f} {sum(fam(a) == f for a, _ in ar)}" for f in FAMS) + f"; p {p:.3f})")
    out.append("\nF. LOOPS by family (agents)")
    quiet = {e["agent"] for e in csv.DictReader(open(episodes_csv))}
    rd = json.load(open(os.path.join(d, "loops", "readings_v1.json")))
    looplog = {json.loads(l)["agent"] for l in open(os.path.join(d, "loops", "stretches.jsonl"))
               if rd[json.loads(l)["stretch_id"]]["category"] in ("SESSION_LOOP", "OUTPUT_LOOP")}
    for name, s in (("quiet-loop episode", quiet), ("loop log in memory", looplog)):
        cnt = {f: (sum(a in s for a in agents if fam(a) == f), sum(fam(a) == f for a in agents)) for f in FAMS}
        obs = max(c / n for c, n in cnt.values()) - min(c / n for c, n in cnt.values())
        fl = np.array([fam(a) for a in agents]); ins = np.array([a in s for a in agents])
        NTEST[0] += 1
        c = 0
        for _ in range(NPERM):
            q = RNG.permutation(ins)
            rates = [q[fl == f].mean() for f in FAMS]
            c += max(rates) - min(rates) >= obs - 1e-12
        out.append(f"  {name}: " + ", ".join(f"{f} {c_} of {n}" for f, (c_, n) in cnt.items()) + f"; permutation p for the largest gap in rates {(c + 1) / (NPERM + 1):.3f}")
    out.append(f"\npermutation tests run in this file: {NTEST[0]}")
    txt = "\n".join(out)
    open(os.path.join(d, "production", "family_compare_v0.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
