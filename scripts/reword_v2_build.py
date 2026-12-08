"""Rubric change 2026-11-26 (Greg): a line whose only change is a refreshed value of the same tracked item
(a counter 654 -> 655, a timestamp, a status) survives fully; the v1 rubric called that PARTIAL.
Re-judge every v1 PARTIAL item under rubric v2 (reword_v2/RUBRIC.md). REWORDED and ABSENT items are not
affected: v1 already put refreshed values under PARTIAL. Items are copied verbatim from reword/items.md,
renumbered in a new random order; the reader is not shown the v1 judgment.
Usage: python -I scripts/reword_v2_build.py data/derived/rewrites"""
import os, random, re, sys
import pandas as pd


def main(d):
    j = pd.read_csv(os.path.join(d, "coding_key", "reword_joined.csv"))
    want = set(j[j.judgment == "PARTIAL"].id)
    txt = open(os.path.join(d, "reword", "items.md")).read()
    blocks = re.split(r"\n(?=## item \d+ `)", txt)[1:]
    keep = [re.sub(r"^## item \d+ ", "", b.strip()) for b in blocks if re.search(r"`([^`]+)`", b).group(1) in want]
    random.Random(20261126).shuffle(keep)
    with open(os.path.join(d, "reword_v2", "items.md"), "w") as f:
        f.write("# Did the content of each old line survive a memory rewrite? (rubric v2)\n\n")
        for k, b in enumerate(keep, 1):
            f.write(f"## item {k} {b}\n\n")
    print(len(keep), "of", len(want))


if __name__ == "__main__":
    main(sys.argv[1])
