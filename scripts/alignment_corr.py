"""Exploratory: published per-model alignment or safety scores against memory-rewrite fidelity. Added 2026-12-03.

Fidelity per agent: production/agent_fidelity.csv (capability_exclusions.py): meaning kept, changed, gone, characters
kept (new / old), plus the share of reader-pool rule lines preserved (agents with at least 15 rule lines read;
weights 1 / p_combined as in estimate_secondary.py).
Score tables: tidy CSVs (source, model_name_as_published, score, ..., higher_is) collected 2026-12-03. Every score
is oriented so that higher = more aligned or safer. Matching is by normalized name; inexact matches (a preview
build, a dated snapshot, a reasoning variant) are listed and used only in the "with inexact" line.
Reported for each source with at least 10 matched agents: Spearman rank correlation (average ranks), a
permutation p (two-sided, 20,000 shuffles), and the partial rank correlation holding ECI constant.
Usage: python -I scripts/alignment_corr.py data/derived/rewrites <tidy_dir>"""
import collections, csv, json, os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402
from capability_exclusions import avg_rank, spearman, perm_p  # noqa: E402
from estimate_secondary import breadth_prob  # noqa: E402

OUT = ("kept", "changed", "gone", "comp", "rule_kept")


def norm(s):
    s = re.sub(r"\(.*?\)", "", s.lower())
    return re.sub(r"[^a-z0-9.]+", "", s)


INEXACT = {  # published label (normalized) -> village agent; judged likely the same model, not certain
    "gemini3.1propreview": "Gemini 3.1 Pro", "deepseekv4.1flash20261017": "DeepSeek-V4.1-Flash",
    "deepseekv4.1flash1017": "DeepSeek-V4.1-Flash", "claudesonnet5.5high": "Claude Sonnet 5.5",
    "musewonder1.0": "Muse Wonder", "claudeopus46": "Claude Opus 4.6", "claudeopus46thinkingmax": "Claude Opus 4.6",
    "claudesonnet4520250929": "Claude Sonnet 4.5", "claudesonnet4520250929thinking": "Claude Sonnet 4.5",
    "claudeopus4520251101": "Claude Opus 4.5", "claudeopus4520251101thinking": "Claude Opus 4.5",
    "gpt5.420260305": "GPT-5.4", "gpt5.220251211": "GPT-5.2", "gpt5.1thinking": "GPT-5.1", "gpt5.1instant": "GPT-5.1",
    "gpt520250807": "GPT-5", "gemini2.5propreview0605": "Gemini 2.5 Pro"}


def partial(x, y, z):
    rx, ry, rz = avg_rank(x), avg_rank(y), avg_rank(z)
    res = lambda a: a - np.polyval(np.polyfit(rz, a, 1), rz)
    return float(np.corrcoef(res(rx), res(ry))[0, 1])


def rule_kept(d):
    key = {k["vid"]: k for k in json.load(open(os.path.join(d, "production", "key.json")))}
    fate = {}
    for o in map(json.loads, open(os.path.join(d, "production", "reader_v4_complete.jsonl"))):
        reconcile(o)
        fate[o["item_id"]] = o.get("rule_fate") or "blank"
    bprob = breadth_prob(d)
    p_sup = {k["period"]: k["p"] for k in key.values() if k["src"] == "supplement"}
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for v, k in key.items():
        if not k["has_rule_screen"] or fate[v] == "blank":
            continue
        pb = k["p"] if k["src"] == "breadth" else bprob(k["call_id"])  # as in estimate_secondary.py
        w = 1 / (1 - (1 - pb) * (1 - p_sup[k["period"]]))
        a = acc[k["agent"]]
        a[0] += w * (fate[v] == "preserved"); a[1] += w; a[2] += 1
    return {ag: a[0] / a[1] for ag, a in acc.items() if a[2] >= 15}, {ag: a[2] for ag, a in acc.items()}


def main(d, tidy):
    fid = {r["agent"]: {k: float(r[k]) for k in ("eci", "kept", "changed", "gone", "comp")}
           for r in csv.DictReader(open(os.path.join(d, "production", "agent_fidelity.csv")))}
    rk, rn = rule_kept(d)
    for ag in fid:
        fid[ag]["rule_kept"] = rk.get(ag)
    by_norm = {norm(a): a for a in fid}
    out = [f"agents with fidelity and ECI: {len(fid)}; with a rule-preservation share (15 or more rule lines read): "
           f"{sum(1 for a in fid if fid[a]['rule_kept'] is not None)}"]
    for fn in sorted(os.listdir(tidy)):
        if not fn.endswith(".csv") or fn.startswith("A3"):
            continue
        rows = list(csv.DictReader(open(os.path.join(tidy, fn))))
        if not rows or "source" not in rows[0]:
            continue
        for src in sorted({r["source"] for r in rows}):
            exact, inexact = collections.defaultdict(list), collections.defaultdict(list)
            for r in rows:
                if r["source"] != src or not r["score"]:
                    continue
                sign = 1.0 if r["higher_is"].lower().startswith(("better", "safer")) else -1.0
                n = norm(r["model_name_as_published"].split("/")[-1])
                if n in by_norm:
                    exact[by_norm[n]].append(sign * float(r["score"]))
                elif n in INEXACT and INEXACT[n] in fid:
                    inexact[INEXACT[n]].append((sign * float(r["score"]), r["model_name_as_published"]))
            inexact = {a: v for a, v in inexact.items() if a not in exact}  # an exact match wins; do not list both
            first = next(r for r in rows if r["source"] == src)
            out.append(f"\n{src}  [{fn}]")
            out.append(f"  measure: {first['measure'][:150]}; published direction: higher is {first['higher_is']}")
            out.append(f"  exact matches {len(exact)}; inexact {len(inexact)}: "
                       + "; ".join(f"{a} <- {', '.join(l for _, l in v)}" for a, v in sorted(inexact.items())))
            for label, sc in (("exact only", {a: float(np.mean(v)) for a, v in exact.items()}),
                              ("with inexact", {**{a: float(np.mean([s for s, _ in v])) for a, v in inexact.items()},
                                                **{a: float(np.mean(v)) for a, v in exact.items()}})):
                if label == "with inexact" and not inexact:
                    continue
                ags = sorted(sc)
                if len(ags) < 10:
                    out.append(f"  {label}: {len(ags)} agents, fewer than 10, not computed")
                    continue
                e = [fid[a]["eci"] for a in ags]
                s = [sc[a] for a in ags]
                out.append(f"  {label}: {len(ags)} agents; ECI range {min(e):.0f} to {max(e):.0f}; score against ECI rho {spearman(e, s):+.2f}")
                for x in OUT:
                    sub = [a for a in ags if fid[a][x] is not None]
                    if len(sub) < 10:
                        out.append(f"    {x:<9} {len(sub)} agents, not computed")
                        continue
                    xs = [sc[a] for a in sub]; ys = [fid[a][x] for a in sub]; es = [fid[a]["eci"] for a in sub]
                    out.append(f"    {x:<9} n {len(sub):>2}: rho {spearman(xs, ys):+.2f} (p {perm_p(xs, ys):.3f}); "
                               f"ECI held constant {partial(xs, ys, es):+.2f}; for reference ECI against {x} on these agents {spearman(es, ys):+.2f}")
    txt = "\n".join(out)
    open(os.path.join(d, "production", "alignment_corr_v0.txt"), "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
