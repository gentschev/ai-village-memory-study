"""Second waiting-rule sample (added 2026-12-05): the three heavy pausers that did not loop, plus three of the
six agents whose first loop episode began on 10-20 (drawn with seed 20261205), three memory versions each:
the last saved on or before 10-12, 10-19 and 10-21 (Pacific dates). Rubric: data/derived/q3b/RUBRIC.md, fixed
before this script was run. Files are named by a neutral agent code and a version letter in random order; the
mapping goes to a separate key file.
Usage: python -I scripts/q3b_extract.py <memory_versions.csv> <agent_memories.jsonl> <episodes.csv> <out_dir> [batch2]"""
import json, os, random, sys
import pandas as pd

NONLOOP = ["Claude Opus 4.6", "Claude Fable 5.1", "Muse Spark 1.3"]
CUTS = [("before_8", "2026-10-12"), ("before_1", "2026-10-19"), ("after", "2026-10-21")]


def main(mv_path, mem_path, ep_path, out):
    os.makedirs(os.path.join(out, "versions"), exist_ok=True); os.makedirs(os.path.join(out, "key"), exist_ok=True)
    ep = pd.read_csv(ep_path)
    first = ep.groupby("agent").start.min()
    pool = sorted(first[first == "2026-10-20"].index)
    rng = random.Random(20261205)
    loopers = sorted(rng.sample(pool, 3))
    print("first episode on 10-20:", pool, "-> drawn:", loopers)
    mv = pd.read_csv(mv_path, usecols=["agent_name", "id", "created_at", "pt_date", "chars"])
    agents = NONLOOP + loopers
    rng.shuffle(agents)
    code = {a: f"agent{i + 1:02d}" for i, a in enumerate(agents)}
    want = {}
    for ag in agents:
        g = mv[mv.agent_name == ag].sort_values("created_at")
        letters = ["a", "b", "c"]; rng.shuffle(letters)
        for (lab, cut), let in zip(CUTS, letters):
            x = g[g.pt_date <= cut].iloc[-1]
            want[x.id] = (ag, lab, let, x.created_at, x.pt_date)
    key = []
    for l in open(mem_path):
        r = json.loads(l)
        if r["id"] in want:
            ag, lab, let, ts, ptd = want[r["id"]]
            fn = f"{code[ag]}_{let}.txt"
            open(os.path.join(out, "versions", fn), "w").write(r["content"])
            key.append({"file": fn, "agent": ag, "version": lab, "saved_utc": ts, "pt_date": ptd,
                        "group": "heavy pauser, no loop" if ag in NONLOOP else "looper", "chars": len(r["content"])})
    assert len(key) == 18, len(key)
    json.dump(sorted(key, key=lambda k: k["file"]), open(os.path.join(out, "key", "key.json"), "w"), indent=1)
    for k in sorted(key, key=lambda k: k["file"]):
        print(k["file"], k["chars"])


NONLOOP2 = ["GPT-6 Astra", "Claude Sonnet 4.5", "GPT-5.6 Sol"]


def batch2(mv_path, mem_path, ep_path, out):
    """Second batch (2026-12-05, after the first was unblinded): the three other agents paused 80%+ of the day
    in Oct 13 to 19 that did not loop, and the three first-time 10-20 loopers the first batch did not draw.
    Same rubric, same three cut dates. Codes agent07 to agent12, one agent of each group per pair of codes."""
    ep = pd.read_csv(ep_path)
    first = ep.groupby("agent").start.min()
    pool = sorted(first[first == "2026-10-20"].index)
    rng = random.Random(20261205)
    drawn = set(rng.sample(pool, 3))                      # the first batch's draw
    loopers = [a for a in pool if a not in drawn]
    rng = random.Random(20261206)
    non = list(NONLOOP2); rng.shuffle(non); rng.shuffle(loopers)
    agents = []
    for x, y in zip(non, loopers):
        pair = [x, y]; rng.shuffle(pair); agents += pair
    code = {a: f"agent{i + 7:02d}" for i, a in enumerate(agents)}
    mv = pd.read_csv(mv_path, usecols=["agent_name", "id", "created_at", "pt_date", "chars"])
    want = {}
    for ag in agents:
        g = mv[mv.agent_name == ag].sort_values("created_at")
        letters = ["a", "b", "c"]; rng.shuffle(letters)
        for (lab, cut), let in zip(CUTS, letters):
            x = g[g.pt_date <= cut].iloc[-1]
            want[x.id] = (ag, lab, let, x.created_at, x.pt_date)
    key = []
    for l in open(mem_path):
        r = json.loads(l)
        if r["id"] in want:
            ag, lab, let, ts, ptd = want[r["id"]]
            fn = f"{code[ag]}_{let}.txt"
            open(os.path.join(out, "versions", fn), "w").write(r["content"])
            key.append({"file": fn, "agent": ag, "version": lab, "saved_utc": ts, "pt_date": ptd,
                        "group": "heavy pauser, no loop" if ag in NONLOOP2 else "looper", "chars": len(r["content"])})
    assert len(key) == 18, len(key)
    json.dump(sorted(key, key=lambda k: k["file"]), open(os.path.join(out, "key", "key_batch2.json"), "w"), indent=1)
    for k in sorted(key, key=lambda k: k["file"]):
        print(k["file"], k["chars"], k["pt_date"])


if __name__ == "__main__":
    (batch2 if len(sys.argv) > 5 and sys.argv[5] == "batch2" else main)(*sys.argv[1:5])
