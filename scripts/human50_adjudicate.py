"""Fold the study lead's 50 labels in after the item-by-item discussion (added 2026-11-30).
Decisions (study lead, 11-30): where his line outcome and the three-rater majority differ, ten items are settled in
the raters' favor (misread or missed line: H02 H19 H20 H23 H40 H45 H47, plus H10, which he could not recall;
codebook convention, a label or heading that only introduces later lines is structural: H14 H27). Six stay open as
genuine judgment calls (H03 H13 H39 H43 H46 H48). Items where he and the majority agree keep the shared roll-up.
Outputs validation/human_adjudicated.json (agreed roll-up per natural item, status agree / settled / open) and prints:
  1. each labeler's roll-up agreement with the agreed labels on resolved items, and its answers on the open items;
  2. a sensitivity check: the rater-corrected content shares of estimate.py recomputed with his labels in place of
     the majority on the open items, to bound what the open disagreements could move.
Usage: python -I scripts/human50_adjudicate.py data/derived/rewrites"""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import estimate  # noqa: E402
from validation_score import ROLL  # noqa: E402

SETTLED = {"H02", "H10", "H14", "H19", "H20", "H23", "H27", "H40", "H45", "H47"}
OPEN = {"H03", "H13", "H39", "H43", "H46", "H48"}
WHO = ("opus", "codex", "agy", "sonnet", "sonnet_v4")


def main(d):
    vd = os.path.join(d, "validation")
    rows = [r for r in json.load(open(os.path.join(vd, "human_compare.json"))) if r["kind"] == "natural"]
    out = []
    for r in rows:
        h, gr = r["hid"], ROLL.get(r["greg_outcome"])
        if h in OPEN:
            st, agreed = "open", None
        elif h in SETTLED:
            st, agreed = "settled", r["majr"]
        else:
            assert gr == r["majr"], (h, gr, r["majr"])  # every remaining item must be an agreement
            st, agreed = "agree", gr
        out.append({"hid": h, "source": r["source"], "status": st, "agreed_roll": agreed, "human_roll": gr,
                    "majority_roll": r["majr"], **{f"{w}_roll": ROLL.get(r["raters"].get(w, {}).get("outcome")) for w in WHO}})
    json.dump(out, open(os.path.join(vd, "human_adjudicated.json"), "w"), indent=1)
    res = [o for o in out if o["status"] != "open"]
    print(f"natural items {len(out)}: agree {sum(o['status'] == 'agree' for o in out)}, settled for the raters "
          f"{sum(o['status'] == 'settled' for o in out)}, open {sum(o['status'] == 'open' for o in out)}")
    for w in WHO:
        xs = [o for o in res if o[f"{w}_roll"]]
        print(f"  {w:9s} roll-up agreement with agreed labels on resolved items: "
              f"{sum(o[f'{w}_roll'] == o['agreed_roll'] for o in xs)}/{len(xs)}")
    print("open items (human / majority / reader v4):")
    for o in out:
        if o["status"] == "open":
            print(f"  {o['hid']} {o['source']}: {o['human_roll']} / {o['majority_roll']} / {o['sonnet_v4_roll']}")
    # sensitivity: replace the majority with the human roll-up on open items inside the reader-to-majority confusion
    swap = {o["source"]: o["human_roll"] for o in out if o["status"] == "open"}
    base = estimate.confusion

    def swapped(dd):
        m = collections.defaultdict(collections.Counter)
        for f in ("validation/scored_rows_sonnet_v4.json", "validation/reserve/scored_rows_sonnet_v4.json"):
            for r in json.load(open(os.path.join(dd, f))):
                t = swap.get(r["vid"], r["majr"])
                if r["src"] != "challenge" and t and r["out"]["sonnet_v4"]:
                    m[ROLL[r["out"]["sonnet_v4"]]][t] += 1
        n = sum(sum(c.values()) for c in m.values())
        return {k: {t: v / sum(c.values()) for t, v in c.items()} for k, c in m.items()}, n, m
    for name, fn in (("as estimated (rater majority)", base), ("human labels on open items", swapped)):
        estimate.confusion = fn
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            estimate.main(d)
        lines = [l for l in buf.getvalue().splitlines() if l.startswith("PERIOD") or "corrected to raters" in l]
        print(f"\n{name}:")
        for l in lines:
            if l.startswith("PERIOD"):
                print("  " + l.split(":")[0])
            else:
                c = l.split()[0]
                print(f"    {c:8s} corrected {l.split('corrected to raters ')[1].split(';')[0]}")
    estimate.confusion = base
    with contextlib.redirect_stdout(io.StringIO()):
        estimate.main(d)  # leave estimates_v1.txt as the base run wrote it


if __name__ == "__main__":
    main(sys.argv[1])
