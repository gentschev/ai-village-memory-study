"""Add ranked likely matches (match_rank.py, tuned weights) to the human memory-check page items. Added
2026-11-29. Natural items only; audit items show their word-for-word line and need none. Writes "likely": [[pos,
score], ...] (top 8) into <page>/items/H##.json, after checking that the item's new lines are the rater files'.
Usage: python -I scripts/human50_likely.py data/derived/rewrites <page_dir>"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from match_rank import load_item, rank  # noqa: E402


def main(d, page):
    vd = os.path.join(d, "validation")
    w = json.load(open(os.path.join(vd, "match_rank_weights.json")))
    key = {k["vid"]: k for k in json.load(open(os.path.join(vd, "key.json")))}
    n = 0
    for h in json.load(open(os.path.join(vd, "human_key.json"))):
        p = os.path.join(page, "items", f"{h['hid']}.json")
        item = json.load(open(p))
        if item.get("audit"):
            continue
        old, new = load_item(os.path.join(vd, "rater"), h["source"])
        assert [x[1] for x in new] == [x[1] for x in item["new"]], h["hid"]
        assert old[key[h["source"]]["pos"]][1] == item["line"], h["hid"]
        item["likely"] = [list(x) for x in rank(old, key[h["source"]]["pos"], new, w, k=8)]
        json.dump(item, open(p, "w"))
        n += 1
    print("items updated", n)


if __name__ == "__main__":
    main(*sys.argv[1:3])
