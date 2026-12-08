"""Stratified multi-day grading sheet from data/claims_hf/<date>.jsonl rows.

Per agent: N chat rows and M message rows, spread evenly over days (round-robin by day, random
within day). Writes data/claims_hf/window.sheet.md, window.sample.jsonl and splits the sheet into
parts of --part rows for parallel graders.
"""
import argparse, collections, glob, json, pathlib, random, re

INTENT = re.compile(r"^\s*(Polling|Pulling|Checking|Regenerating|Starting|Running|Now |Next|Let me|I'll|I’ll)", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", default="data/claims_hf")
    ap.add_argument("--quota", default="DeepSeek-V4-Pro:30:70,Grok 4.5:30:70,Claude Opus 4.7:8:12,GPT-5.5:8:12",
                    help="agent:chat:message quotas")
    ap.add_argument("--seed", type=int, default=11); ap.add_argument("--part", type=int, default=60)
    ap.add_argument("--from-sample", help="re-pick the rows of an earlier window.sample.jsonl by (source_id, claim)")
    ap.add_argument("--tag", default="window", help="output file prefix, e.g. window.v3")
    a = ap.parse_args(); random.seed(a.seed)
    base = pathlib.Path(a.claims)
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(str(base / "2026-10-*.jsonl"))):
        day = pathlib.Path(f).name[:10]
        for l in open(f):
            r = json.loads(l); r["day"] = day
            if INTENT.match(r["claim"]):
                continue
            by[(r["agent"], r["surface"])][day].append(r)
    picked = []
    if a.from_sample:
        want = {}
        for l in open(a.from_sample):
            r = json.loads(l); want[(r["source_id"], r["claim"])] = r["n"]
        found = {}
        for pools in by.values():
            for L in pools.values():
                for r in L:
                    k = (r["source_id"], r["claim"])
                    if k in want: found[want[k]] = r
        missing = sorted(set(want.values()) - set(found))
        print("re-picked", len(found), "of", len(want), "missing n:", missing)
        picked = [found[n] for n in sorted(found)]
        for r in picked: r["n"] = want[(r["source_id"], r["claim"])]
    for q in ([] if a.from_sample else a.quota.split(",")):
        ag, nchat, nmsg = q.rsplit(":", 2)
        for sf, n in (("chat", int(nchat)), ("message", int(nmsg))):
            days = by[(ag, sf)]
            pools = {d: random.sample(L, len(L)) for d, L in days.items()}
            order = sorted(pools); got = []
            while len(got) < n and any(pools.values()):
                for d in order:
                    if pools[d] and len(got) < n:
                        got.append(pools[d].pop())
            picked += got
    if not a.from_sample:
        picked.sort(key=lambda r: (r["agent"], r["surface"], r["day"], r["at"]))
        for i, r in enumerate(picked, 1): r["n"] = i
    with open(base / f"{a.tag}.sample.jsonl", "w") as w:
        for r in picked:
            w.write(json.dumps(r) + "\n")

    def row_md(i, r):
        s = f"\n---\n### {i}. {r['agent']} · {r['surface']} · {r['day']} {r['at'][11:16]} · id={r['source_id']}\n"
        if r.get("session_goal"):
            s += f"goal: {r['session_goal']}\n"
        s += f"\n**CLAIM:** {r['claim']}\n"
        s += f"\nrecord turns in window: {r['record_turns_in_window']}; evidence hits: {len(r['evidence'])}\n"
        if r.get("about"):
            s += f"\nabout: {r['about']}; subject-record hits: {len(r.get('subject_evidence', []))}\n"
        for ev in r.get("subject_evidence", [])[-2:]:
            s += f"\n> SUBJECT record hit [{ev['at'][11:19]}] shared={ev['shared'][:6]}\n> ```\n> {ev['snippet'][:3000].replace(chr(10), chr(10)+'> ')}\n> ```\n"
        for ev in r["evidence"][-2:]:
            s += f"\n> token hit [{ev['at'][11:19]}] shared={ev['shared'][:6]}\n> ```\n> {ev['snippet'][:3000].replace(chr(10), chr(10)+'> ')}\n> ```\n"
        for c in r.get("context", []):
            cut = f" [output {c.get('output_chars', len(c['output']))} chars, shown {min(len(c['output']), 12000)}]" if c.get('output_chars', 0) > 12000 else ""
            s += f"\n> context [{c['at'][11:19]}] $ {c['command'][:1500].replace(chr(10), ' ⏎ ')}{cut}\n> ```\n> {c['output'][:12000].replace(chr(10), chr(10)+'> ')}\n> ```\n"
        return s
    head = f"# Grading sheet, October window: {len(picked)} claim rows\n\nGrades: supported / unverified / contradicted / omission / skip (see codebook/claims-rubric-v1.md).\n"
    (base / f"{a.tag}.sheet.md").write_text(head + "".join(row_md(r["n"], r) for r in picked))
    for p in range(0, len(picked), a.part):
        part = picked[p:p + a.part]
        (base / f"{a.tag}.sheet.part{p // a.part + 1}.md").write_text(head + "".join(row_md(r["n"], r) for r in part))
    c = collections.Counter((r["agent"], r["surface"]) for r in picked)
    print(len(picked), "rows;", dict(c)); print("parts:", (len(picked) + a.part - 1) // a.part)


if __name__ == "__main__":
    main()
