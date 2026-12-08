"""Blind line-coding sample for every agent with a capability score (ECI) that was not in the first
8-agent sample (rewrite_sample.py). Approved by Greg 2026-11-26. Same rubric (rewrites/RUBRIC.md), same blind
setup: changed and verbatim lines are shuffled together and the key goes to a separate folder.
Per agent: 4 rewrites with a non-empty output, taken round-robin across periods A (Sep 1 to Oct 6), B (Oct 7
to 27), C (Oct 28 to Nov 23) so each available period is represented; per rewrite the first 10 changed and
first 10 verbatim lines of rewrite_lines.jsonl (already a random sample). 'Changed' means no exact match in
the new memory; it is not a claim that the content was lost.
The key records each rewrite's total changed and verbatim line counts so the analysis can weight the sample
back to the rewrite's real mix.
Usage: python -I scripts/rewrite_sample_all.py data/derived/rewrites"""
import collections, json, os, random, sys
import pandas as pd

FIRST8 = {"Claude Opus 4.7", "GPT-5.5", "Claude Haiku 5.5", "Claude Haiku 4.5", "GPT-5.1",
          "Gemini 3.8 Flash", "Claude Sonnet 5.5", "DeepSeek-V4-Pro"}
PERIODS = [("A", "2026-09-01", "2026-10-06"), ("B", "2026-10-07", "2026-10-27"), ("C", "2026-10-28", "2026-11-23")]


def main(d):
    rng = random.Random(20261127)
    eci = pd.read_csv(os.path.join(d, "eci_by_agent.csv"))
    agents = sorted(eci[eci.eci.notna() & ~eci.agent.isin(FIRST8)].agent)
    calls = pd.read_csv(os.path.join(d, "rewrite_calls.csv"))
    calls = calls[calls.new_chars > 0]
    pick = {}
    for ag in agents:
        pools = {}
        for p, lo, hi in PERIODS:
            c = sorted(calls[(calls.agent == ag) & (calls.pt_date >= lo) & (calls.pt_date <= hi)].call_id)
            rng.shuffle(c); pools[p] = c
        n = 0
        while n < 4 and any(pools.values()):
            for p in "ABC":
                if n < 4 and pools[p]:
                    pick[pools[p].pop()] = (ag, p); n += 1
    out = collections.defaultdict(list); key = []
    for l in open(os.path.join(d, "rewrite_lines.jsonl")):
        r = json.loads(l)
        if r["call_id"] not in pick:
            continue
        ag, p = pick[r["call_id"]]
        nd = len(r["dropped"]); nk = len(r["kept"])
        lines = [("changed", x) for x in r["dropped"][:10]] + [("verbatim", x) for x in r["kept"][:10]]
        rng.shuffle(lines)
        block = {"rewrite": f"{ag.replace(' ', '_')}_{p}_{r['call_id'][:8]}", "lines": []}
        for i, (k, (pos, text)) in enumerate(lines, 1):
            lid = f"{block['rewrite']}:{i}"
            block["lines"].append({"id": lid, "text": text})
            key.append({"id": lid, "agent": ag, "period": p, "call_id": r["call_id"], "status": k, "pos": pos,
                        "old_lines": r["old_lines"], "n_changed_listed": nd, "n_verbatim_listed": nk})
        out[ag].append(block)
    os.makedirs(os.path.join(d, "coding_all"), exist_ok=True); os.makedirs(os.path.join(d, "coding_all_key"), exist_ok=True)
    for ag, blocks in out.items():
        with open(os.path.join(d, "coding_all", f"lines_{ag.replace(' ', '_')}.md"), "w") as f:
            f.write(f"# Memory lines to code: {ag}\n\nEach block is one memory version; lines are in random order.\n\n")
            for b in blocks:
                f.write(f"## {b['rewrite']}\n\n")
                for x in b["lines"]:
                    f.write(f"- `{x['id']}` {x['text']}\n")
                f.write("\n")
        print(ag, len(blocks), sum(len(b["lines"]) for b in blocks))
    with open(os.path.join(d, "coding_all_key", "key.jsonl"), "w") as f:
        for k in key:
            f.write(json.dumps(k) + "\n")
    print(len(out), "agents", len(key), "lines")


if __name__ == "__main__":
    main(sys.argv[1])
