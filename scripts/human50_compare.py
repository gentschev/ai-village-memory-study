"""Compare the study lead's 50 labels with the reference raters and the reader, before anything is incorporated
(added 2026-11-30; the study lead asked to discuss every difference first, his labels not presumed better).
All labels pass through label_rules.reconcile. Natural items: outcome (exact and roll-up) against the three-rater
majority and each rater, and against reader v3 and v4; has_rule against the GPT screen; rule fate against the
rater majority. Audit items: same or changed in context against the production reader's audit answer.
Writes validation/human_compare.json (one row per item, with the raters' reasons) and prints a summary.
Usage: python -I scripts/human50_compare.py data/derived/rewrites <labels_dir>"""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from label_rules import reconcile  # noqa: E402
from validation_score import ROLL, majority  # noqa: E402

RATERS = ("opus", "codex", "agy")


def load(p):
    return {o["item_id"]: o for o in map(json.loads, open(p))} if os.path.exists(p) else {}


def main(d, ld):
    vd = os.path.join(d, "validation")
    hk = json.load(open(os.path.join(vd, "human_key.json")))
    key = {k["vid"]: k for k in json.load(open(os.path.join(vd, "key.json")))}
    lab = {r: load(os.path.join(vd, "raters", f"{r}.jsonl")) for r in RATERS + ("sonnet", "sonnet_v4")}
    aud = {a["item_id"]: a for a in map(json.loads, open(os.path.join(d, "sample", "audit_reader.jsonl")))}
    rows = []
    for h in hk:
        g = json.load(open(os.path.join(ld, f"{h['hid']}.json")))
        src = h["source"]
        row = {"hid": h["hid"], "stratum": h["stratum"], "source": src, "greg": g}
        if h["stratum"].startswith("audit"):
            row["kind"] = "audit"
            row["reader_audit"] = aud.get(src, {}).get("audit")
            row["reader_reason"] = aud.get(src, {}).get("reason", "")
            row["agree_audit"] = g.get("audit") == row["reader_audit"]
        else:
            row["kind"] = "natural"
            go, gf, gfl = reconcile(g)
            outs = {}
            for r in lab:
                o = lab[r].get(src)
                if o:
                    ro, rf, _ = reconcile(o)
                    outs[r] = {"outcome": ro, "rule_fate": rf, "new_pos": o.get("new_pos"), "reason": o.get("reason", ""),
                               "lost": o.get("lost", ""), "direction": o.get("direction", "")}
            maj = majority([outs[r]["outcome"] for r in RATERS if r in outs])
            majr = majority([ROLL[outs[r]["outcome"]] for r in RATERS if r in outs])
            fmaj = majority([outs[r]["rule_fate"] or None for r in RATERS if r in outs])
            row.update({"greg_outcome": go, "greg_flags": gfl, "raters": outs, "maj": maj, "majr": majr, "rule_maj": fmaj,
                        "screen_has_rule": key[src]["has_rule_screen"], "rule_text": key[src]["rule_text"],
                        "agree_exact": go == maj if maj else None,
                        "agree_roll": ROLL.get(go) == majr if majr else None,
                        "agree_has_rule": (g.get("has_rule") == "yes") == key[src]["has_rule_screen"],
                        "agree_fate": (gf == fmaj) if (g.get("has_rule") == "yes" and fmaj) else None})
        rows.append(row)
    json.dump(rows, open(os.path.join(vd, "human_compare.json"), "w"), indent=1)
    nat = [r for r in rows if r["kind"] == "natural"]
    au = [r for r in rows if r["kind"] == "audit"]

    def rate(xs):
        xs = [x for x in xs if x is not None]
        return f"{sum(xs)}/{len(xs)}"
    print(f"natural items {len(nat)}: roll-up agreement with rater majority {rate([r['agree_roll'] for r in nat])}, "
          f"exact {rate([r['agree_exact'] for r in nat])}")
    for s in ("random_natural", "rule_case"):
        rs = [r for r in nat if r["stratum"] == s]
        print(f"  {s}: roll-up {rate([r['agree_roll'] for r in rs])}, exact {rate([r['agree_exact'] for r in rs])}")
    for who in RATERS + ("sonnet", "sonnet_v4"):
        print(f"  human vs {who}: roll-up " + rate([ROLL.get(r['greg_outcome']) == ROLL.get(r['raters'][who]['outcome'])
                                               for r in nat if who in r['raters']]) +
              ", exact " + rate([r['greg_outcome'] == r['raters'][who]['outcome'] for r in nat if who in r['raters']]))
    print(f"has_rule: human vs screen {rate([r['agree_has_rule'] for r in nat])}; "
          f"human yes {sum(r['greg'].get('has_rule') == 'yes' for r in rows)} of {len(rows)} (all items)")
    print(f"rule fate vs rater majority (both say rule): {rate([r['agree_fate'] for r in nat])}")
    print(f"audit items {len(au)}: agree with reader {rate([r['agree_audit'] for r in au])}; human said changed: "
          + ", ".join(r['hid'] for r in au if r['greg'].get('audit') == 'changed'))
    print("\nROLL-UP DISAGREEMENTS WITH THE RATER MAJORITY")
    for r in nat:
        if r["agree_roll"] is False or (r["majr"] is None):
            rs = " ".join(f"{x}={r['raters'][x]['outcome']}" for x in RATERS if x in r["raters"])
            print(f"  {r['hid']} ({r['source']}, {r['stratum']}): human {r['greg_outcome']}; raters {rs}; "
                  f"reader v4 {r['raters'].get('sonnet_v4', {}).get('outcome')}")
    print("\nEXACT-ONLY DISAGREEMENTS (same roll-up)")
    for r in nat:
        if r["agree_roll"] and r["agree_exact"] is False:
            rs = " ".join(f"{x}={r['raters'][x]['outcome']}" for x in RATERS if x in r["raters"])
            print(f"  {r['hid']}: human {r['greg_outcome']}; raters {rs}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
