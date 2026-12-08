"""Production reader set (SAMPLE_PLAN_v4, "Population and design"). Added 2026-11-29.
All breadth lines (sample/lines.jsonl, component breadth) and the rule supplement (sample/supplement.jsonl),
packaged exactly as the validation items (validation_build.write_set: packet_v3 with rule text, full old and
new memory). The script audit was read separately (sample/audit_reader.jsonl). Reader: Claude Sonnet 5.5 on
READER_PROMPT_v4.md, one pass (study lead, 11-29: repeat runs only if a result depends on reader noise).
Writes production/rater/ (READER_PROMPT_v4.md, packets/, newmem/, oldmem/, ids.txt) and production/key.json
(line_id, call_id, pos, agent, period, p, rule text; items P0001...). Batch lists for subagents go to
production/batches/b###.txt.
Usage: python -I scripts/production_build.py data/derived/rewrites [batch_size]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validation_build import lines, write_set  # noqa: E402


def main(d, bs="33"):
    bs = int(bs)
    items = [{**r, "src": "breadth"} for r in lines(d) if r["component"] == "breadth"]
    items += [{**json.loads(l), "src": "supplement"} for l in open(os.path.join(d, "sample", "supplement.jsonl"))]
    pd = os.path.join(d, "production")
    write_set(d, items, pd, "P", ("READER_PROMPT_v4.md",), width=4)
    ids = open(os.path.join(pd, "rater", "ids.txt")).read().split()
    bd = os.path.join(pd, "batches")
    os.makedirs(bd, exist_ok=True)
    for b in range(0, len(ids), bs):
        open(os.path.join(bd, f"b{b // bs:03d}.txt"), "w").write("\n".join(ids[b:b + bs]) + "\n")
    print(len(ids), "items,", (len(ids) + bs - 1) // bs, "batches of", bs)


if __name__ == "__main__":
    main(*sys.argv[1:3])
