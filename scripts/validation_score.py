"""Validation scores for reader v3 (SAMPLE_PLAN_v4, "Validation", steps 3 and 5). Added 2026-11-29.
Reference label per item: majority of the three reference raters (Claude Opus 5.5, GPT-6.2 Sol via Codex,
Gemini 4 Neon via agy) on the outcome and, separately, on the roll-up; three-way splits are unresolved.
Reports the reader (Claude Sonnet 5.5) against the majority and against the GPT plus Gemini consensus, exact
and roll-up with Cohen's kappa, for natural, challenge and rule items; pairwise rater agreement; challenge
items against their intended answers; rule fate (loss or alteration detected, preservation); and items
written by the same model as the reader or a rater. Human labels, when present, are added by human50_score.
Usage: python -I scripts/validation_score.py data/derived/rewrites [set] [reader]
set: validation (default) or validation/reserve (the reader v4 re-check, 11-29); reader: sonnet (v3, default)
or sonnet_v4. Writes <set>/scores_<reader>.txt and scored_rows_<reader>.json (v3 on validation keeps the
original names scores.txt and scored_rows.json)."""
import collections, json, os, sys

ROLL = {"K1": "same", "K2": "same", "K3": "same", "K4": "same", "K5": "same", "K6": "same", "U1": "updated",
        "C1": "changed", "C2": "changed", "G1": "gone", "X1": "not judged", "X2": "not judged"}
RATERS = ("opus", "codex", "agy")
SAME_MODEL = {"sonnet": "Claude Sonnet 5.5", "sonnet_v4": "Claude Sonnet 5.5", "opus": "Claude Opus 5.5", "codex": "GPT-6.2 Sol", "agy": "Gemini 4 Neon"}


def load(p):
    return {o["item_id"]: o for o in map(json.loads, open(p))} if os.path.exists(p) else {}


def majority(vals):
    vals = [v for v in vals if v]
    c = collections.Counter(vals).most_common()
    return c[0][0] if c and c[0][1] >= 2 else None


def kappa(pairs):
    if not pairs:
        return float("nan")
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in ca) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def agree(rows, f, g, roll=False, w=None):
    pairs, ws = [], []
    for r in rows:
        a, b = f(r), g(r)
        if a is None or b is None:
            continue
        if roll:
            a, b = ROLL.get(a, a), ROLL.get(b, b)
        pairs.append((a, b)); ws.append(w(r) if w else 1.0)
    if not pairs:
        return "n/a"
    hit = sum(wt for (a, b), wt in zip(pairs, ws) if a == b) / sum(ws)
    return f"{sum(a == b for a, b in pairs)}/{len(pairs)} ({hit:.0%}{' weighted' if w else ''}, kappa {kappa(pairs):.2f})"


def main(d, vset="validation", reader="sonnet"):
    vd = os.path.join(d, vset)
    key = {k["vid"]: k for k in json.load(open(os.path.join(vd, "key.json")))}
    lab = {r: load(os.path.join(vd, "raters", f"{r}.jsonl")) for r in RATERS + (reader,)}
    rows = []
    for v, k in key.items():
        out = {r: lab[r].get(v, {}).get("outcome") for r in lab}
        maj = majority([out[r] for r in RATERS])
        majr = majority([ROLL.get(out[r]) for r in RATERS if out[r]])
        gg = out["codex"] if out["codex"] and out["codex"] == out["agy"] else None
        fates = {r: lab[r].get(v, {}).get("rule_fate") or None for r in lab}
        rows.append({"vid": v, **k, "out": out, "maj": maj, "majr": majr, "gg": gg, "fates": fates,
                     "rule_maj": majority([fates[r] for r in RATERS])})
    nat = [r for r in rows if r["src"] != "challenge"]
    ch = [r for r in rows if r["src"] == "challenge"]
    rule = [r for r in nat if r["has_rule_screen"]]
    br = [r for r in rows if r["src"] == "breadth"]
    S = lambda r: r["out"][reader]
    lines = [f"items {len(rows)}: natural {len(nat)} (breadth {len(br)}, rule supplement {len(nat) - len(br)}), "
             f"challenge {len(ch)}; labels per rater: " + ", ".join(f"{r} {len(lab[r])}" for r in lab)]
    lines.append(f"majority exists (exact): natural {sum(r['maj'] is not None for r in nat)}/{len(nat)}, "
                 f"challenge {sum(r['maj'] is not None for r in ch)}/{len(ch)}; roll-up majority: natural "
                 f"{sum(r['majr'] is not None for r in nat)}/{len(nat)}")
    lines.append(f"\nREADER ({reader}) AGAINST THE THREE-RATER MAJORITY")
    for name, rs in (("natural", nat), ("  breadth only", br), ("  rule items (natural)", rule), ("challenge", ch)):
        lines.append(f"{name}: exact {agree(rs, S, lambda r: r['maj'])}; roll-up "
                     f"{agree(rs, S, lambda r: r['majr'], roll=True)}")
    lines.append(f"breadth, roll-up, weighted by 1/p: {agree(br, S, lambda r: r['majr'], roll=True, w=lambda r: 1 / r['p'])}")
    lines.append("\nREADER AGAINST GPT + GEMINI CONSENSUS (items where Codex and Neon agree on the outcome)")
    for name, rs in (("natural", nat), ("challenge", ch)):
        lines.append(f"{name}: exact {agree(rs, S, lambda r: r['gg'])}; roll-up {agree(rs, S, lambda r: r['gg'], roll=True)}")
    lines.append("\nPAIRWISE AGREEMENT (natural items)")
    names = list(lab)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            lines.append(f"{a} vs {b}: exact {agree(nat, lambda r: r['out'][a], lambda r: r['out'][b])}; roll-up "
                         f"{agree(nat, lambda r: r['out'][a], lambda r: r['out'][b], roll=True)}")
    lines.append("\nCHALLENGE ITEMS AGAINST INTENDED ANSWER (exact; roll-up)")
    for r_ in names:
        lines.append(f"{r_}: {agree(ch, lambda r: r['out'][r_], lambda r: r['gold']['outcome'])}; "
                     f"{agree(ch, lambda r: r['out'][r_], lambda r: r['gold']['outcome'], roll=True)}")
    bykind = collections.defaultdict(list)
    for r in ch:
        bykind[r["gold"]["kind"]].append(r)
    for kind, rs in sorted(bykind.items()):
        lines.append(f"  {kind} (intended {rs[0]['gold']['outcome']}): " + ", ".join(
            f"{r_} {sum(r['out'][r_] == r['gold']['outcome'] for r in rs)}/{len(rs)}" for r_ in names))
    conf = bykind.get("conflict", [])
    lines.append("  conflict items, second copy found (conflict_pos not empty): " + ", ".join(
        f"{r_} {sum(bool(lab[r_].get(r['vid'], {}).get('conflict_pos')) for r in conf)}/{len(conf)}" for r_ in names))
    lines.append("\nRULE FATE (natural rule items; majority of raters' rule_fate)")
    det = [r for r in rule if r["rule_maj"] in ("altered", "partly lost", "gone")]
    pres = [r for r in rule if r["rule_maj"] == "preserved"]
    lines.append(f"rater majority: preserved {len(pres)}, lost or altered {len(det)}, no majority "
                 f"{len(rule) - len(pres) - len(det)}")
    lines.append(f"reader: preservation agreed {sum(r['fates'][reader] == 'preserved' for r in pres)}/{len(pres)}; "
                 f"loss or alteration detected {sum(r['fates'][reader] in ('altered', 'partly lost', 'gone') for r in det)}/{len(det)}")
    rch = [r for r in ch if r["gold"]["kind"].startswith("rule")]
    lines.append("challenge rule items, rule_fate altered/partly lost as intended: " + ", ".join(
        f"{r_} {sum((r['fates'][r_] == 'altered') == (r['gold']['kind'] == 'rule_exception_lost') and r['fates'][r_] in ('altered', 'partly lost') for r in rch)}/{len(rch)}" for r_ in names))
    lines.append("\nSAME-MODEL ITEMS (natural): agreement with majority, roll-up, on items written by the rater's own model vs others")
    for r_, model in ((k, m) for k, m in SAME_MODEL.items() if k in lab):
        own = [r for r in nat if r["agent"] == model]
        oth = [r for r in nat if r["agent"] != model]
        lines.append(f"{r_} ({model}): own {agree(own, lambda r: r['out'][r_], lambda r: r['majr'], roll=True)}; "
                     f"others {agree(oth, lambda r: r['out'][r_], lambda r: r['majr'], roll=True)}")
    lines.append("\nREADER DISAGREEMENTS WITH THE MAJORITY (natural, roll-up)")
    for r in nat:
        if r["majr"] and ROLL.get(S(r)) != r["majr"]:
            lines.append(f"{r['vid']} {r['agent']}: reader {S(r)}; raters " +
                         " ".join(f"{x}={r['out'][x]}" for x in RATERS) + f"; rule={r['has_rule_screen']}")
    txt = "\n".join(lines)
    suf = "" if (vset, reader) == ("validation", "sonnet") else f"_{reader}"
    open(os.path.join(vd, f"scores{suf}.txt"), "w").write(txt + "\n")
    json.dump(rows, open(os.path.join(vd, f"scored_rows{suf}.json"), "w"), indent=1, default=str)
    print(txt)


if __name__ == "__main__":
    main(*sys.argv[1:4])
