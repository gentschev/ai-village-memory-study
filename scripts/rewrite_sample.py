"""Blind coding sample for the rewrite rubric (data/derived/rewrites/RUBRIC.md), chosen from counts only.
Agents chosen 2026-11-26 before any line was read: the five looping agents read earlier (Claude Opus 4.7,
GPT-5.5, Claude Haiku 5.5, Claude Haiku 4.5, GPT-5.1) and three non-looping agents spread across the
rewrite-length range (Gemini 3.8 Flash, Claude Sonnet 5.5, DeepSeek-V4-Pro).
Per agent and period (A Sep 1 to Oct 6, B Oct 7 to 27, C Oct 28 to Nov 23): 2 random rewrites (seed fixed)
with a non-empty output; per rewrite up to 20 dropped and 20 kept lines from rewrite_lines.jsonl, shuffled
together and renumbered. The reader gets lines only; the key (dropped or kept) goes to a separate folder.
Usage: python -I scripts/rewrite_sample.py data/derived/rewrites
"""
import collections, json, os, random, sys
import pandas as pd

AGENTS = ["Claude Opus 4.7", "GPT-5.5", "Claude Haiku 5.5", "Claude Haiku 4.5", "GPT-5.1",
          "Gemini 3.8 Flash", "Claude Sonnet 5.5", "DeepSeek-V4-Pro"]
PERIODS = [("A", "2026-09-01", "2026-10-06"), ("B", "2026-10-07", "2026-10-27"), ("C", "2026-10-28", "2026-11-23")]


def main(d):
    rng = random.Random(20261126)
    calls = pd.read_csv(os.path.join(d, "rewrite_calls.csv"))
    calls = calls[calls.new_chars > 0]
    pick = {}
    for ag in AGENTS:
        for p, lo, hi in PERIODS:
            c = calls[(calls.agent == ag) & (calls.pt_date >= lo) & (calls.pt_date <= hi)].call_id.tolist()
            for cid in rng.sample(sorted(c), min(2, len(c))):
                pick[cid] = (ag, p)
    os.makedirs(os.path.join(d, "coding"), exist_ok=True); os.makedirs(os.path.join(d, "coding_key"), exist_ok=True)
    out = collections.defaultdict(list); key = []
    for l in open(os.path.join(d, "rewrite_lines.jsonl")):
        r = json.loads(l)
        if r["call_id"] not in pick:
            continue
        ag, p = pick[r["call_id"]]
        lines = [("dropped", x) for x in r["dropped"][:20]] + [("kept", x) for x in r["kept"][:20]]
        rng.shuffle(lines)
        block = {"rewrite": f"{ag.replace(' ', '_')}_{p}_{r['call_id'][:8]}", "lines": []}
        for i, (k, (pos, text)) in enumerate(lines, 1):
            lid = f"{block['rewrite']}:{i}"
            block["lines"].append({"id": lid, "text": text})
            key.append({"id": lid, "agent": ag, "period": p, "call_id": r["call_id"], "status": k, "pos": pos})
        out[ag].append(block)
    for ag, blocks in out.items():
        with open(os.path.join(d, "coding", f"lines_{ag.replace(' ', '_')}.md"), "w") as f:
            f.write(f"# Memory lines to code: {ag}\n\nEach block is one memory version; lines are in random order.\n\n")
            for b in blocks:
                f.write(f"## {b['rewrite']}\n\n")
                for x in b["lines"]:
                    f.write(f"- `{x['id']}` {x['text']}\n")
                f.write("\n")
        print(ag, len(blocks), "rewrites", sum(len(b["lines"]) for b in blocks), "lines")
    with open(os.path.join(d, "coding_key", "key.jsonl"), "w") as f:
        for k in key:
            f.write(json.dumps(k) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
