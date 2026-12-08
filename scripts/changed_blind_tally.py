"""Tally the blind check of changed lines (added 2026-12-07). Three Claude Opus raters, one per line, rated 60
lines drawn at random (seed 20261207) from the reader's C1/C2 lines, without the reader's label: units carried,
whether the main point survived, and the forward use of each lost unit. Reads results_[abc].jsonl and the
reader's labels in key_hidden.jsonl from data/derived/rewrites/production/changed_blind_2026-12-07/.
Usage: python -I scripts/changed_blind_tally.py"""
import collections, glob, json

F = "data/derived/rewrites/production/changed_blind_2026-12-07/"
rows = [json.loads(l) for p in sorted(glob.glob(F + "results_*.jsonl")) for l in open(p) if l.strip()]
key = {r["item_id"]: r for r in (json.loads(l) for l in open(F + "key_hidden.jsonl") if l.strip())}
ids = [r["item_id"] for r in rows]
assert len(ids) == len(set(ids)), "an item was rated twice"
print(f"Lines rated: {len(rows)}; in the key: {len(key)}; rated but not in the key: {sorted(set(ids) - set(key))}")

units = sum(r["units"] for r in rows)
carried = sum(r["carried"] for r in rows)
print(f"Units carried: {carried} of {units} ({carried / units:.0%})")
print("Main point carried:", dict(collections.Counter(r["main_point_carried"] for r in rows)))

use = collections.Counter(u["use"] for r in rows for u in r["lost"])
print(f"Lost units: {sum(use.values())}, by forward use: {dict(use)}")
needed_lines = [r["item_id"] for r in rows if any(u["use"] == "needed" for u in r["lost"])]
print(f"Lines with a needed loss: {len(needed_lines)}")

altered = [r["item_id"] for r in rows if r["altered"].strip()]
print(f"Meaning altered in a carried unit: {len(altered)} lines {altered}")
print("Reader's outcome for those:", dict(collections.Counter(key[i]["outcome"] for i in altered if i in key)))
print("Reader's outcomes in the sample:", dict(collections.Counter(k["outcome"] for k in key.values())))
nothing_lost = [r["item_id"] for r in rows if not r["lost"]]
print(f"Raters found nothing lost: {len(nothing_lost)} lines; reader's outcome for those:",
      dict(collections.Counter(key[i]["outcome"] for i in nothing_lost if i in key)))

# What the reader says a changed line lost, all lines it coded C1 (kept in part), unweighted
R = [json.loads(l) for l in open("data/derived/rewrites/production/reader_v4_complete.jsonl") if l.strip()]
c1 = [r for r in R if r.get("outcome") == "C1"]
lost = collections.Counter("specific value or identifier" if r.get("lost") == "specific value" else r.get("lost") for r in c1)
print(f"\nReader, lines coded C1: {len(c1)} (C1 + C2: {sum(r.get('outcome') in ('C1', 'C2') for r in R)}); lost part:")
for k, v in lost.most_common():
    print(f"  {k:30} {v:4}  {v / len(c1):.0%}")
