"""First pass on memory dynamics from the agent_memories table (one row per consolidation).

For each agent, in date order: length, lines, share of the previous version's lines that survive
(line-set recall), share of this version's lines that are new, and the Jaccard similarity of
5-word shingles between consecutive versions. Rewrites (a version shorter than 70% of the previous)
are flagged. Prints a per-day table and a per-agent summary of what a rewrite keeps.
"""
import argparse, collections, json, pathlib, re, statistics

IDS = {"f0f17d9f-7fbf-4176-a89e-cd4c5465ac47": "DeepSeek-V4-Pro reporter",
       "d79c123b-6a72-402f-9e24-a86df41dd325": "Grok 4.5 reporter",
       "78f39924-1ced-4be5-94a6-e7bbf0c90d66": "Claude Opus 4.7 game dev",
       "6365764a-b6e2-4dfa-94cd-2d1aef5b54f7": "GPT-5.5 game dev"}


def lines(s):
    return {l.strip() for l in s.splitlines() if len(l.strip()) > 20}


def shingles(s, k=5):
    w = re.findall(r"\w+", s.lower())
    return {" ".join(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def jacc(a, b):
    return len(a & b) / max(1, len(a | b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--memories", default="data/hf/main-village/agent_memories.jsonl")
    ap.add_argument("--since", default="2026-10-05"); ap.add_argument("--until", default="2026-10-30")
    ap.add_argument("--out", default="data/memory/dynamics.jsonl")
    a = ap.parse_args()
    by = collections.defaultdict(list)
    for l in open(a.memories):
        r = json.loads(l)
        if r["agent_id"] in IDS:
            by[r["agent_id"]].append((r["created_at"], r["content"] or ""))
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    w = open(a.out, "w")
    for aid, name in IDS.items():
        rows = sorted(by[aid]); prev = None; day = collections.OrderedDict(); rewrites = []
        for ts, c in rows:
            d = ts[:10]
            rec = {"agent": name, "at": ts, "chars": len(c), "lines": len(lines(c))}
            if prev is not None:
                pl, cl = lines(prev), lines(c)
                rec["kept_prev_lines"] = len(pl & cl) / max(1, len(pl))
                rec["new_lines"] = len(cl - pl) / max(1, len(cl))
                rec["shingle_jacc"] = jacc(shingles(prev), shingles(c))
                rec["rewrite"] = len(c) < 0.7 * len(prev)
                if rec["rewrite"] and a.since <= d <= a.until:
                    rewrites.append(rec)
            prev = c
            if a.since <= d <= a.until:
                w.write(json.dumps(rec) + "\n")
                day.setdefault(d, []).append(rec)
        print(f"\n== {name}: {sum(len(v) for v in day.values())} versions in window, {len(rewrites)} rewrites")
        print("day         n  chars_end  rewrites  median_kept_lines  median_shingle_jacc")
        for d, recs in day.items():
            kept = [r["kept_prev_lines"] for r in recs if "kept_prev_lines" in r]
            sj = [r["shingle_jacc"] for r in recs if "shingle_jacc" in r]
            print(f"{d}  {len(recs):3d}  {recs[-1]['chars']:9,d}  {sum(1 for r in recs if r.get('rewrite')):8d}  "
                  f"{statistics.median(kept) if kept else 0:17.2f}  {statistics.median(sj) if sj else 0:19.2f}")
        if rewrites:
            print(f"rewrites: median kept-lines {statistics.median(r['kept_prev_lines'] for r in rewrites):.2f}, "
                  f"median shingle Jaccard {statistics.median(r['shingle_jacc'] for r in rewrites):.2f}, "
                  f"median size after/before: computed per rewrite below")
            ratios = []
            prevc = None
            for ts, c in rows:
                if prevc is not None and len(c) < 0.7 * len(prevc) and a.since <= ts[:10] <= a.until:
                    ratios.append(len(c) / len(prevc))
                prevc = c
            print(f"          median after/before {statistics.median(ratios):.2f}")


if __name__ == "__main__":
    main()
