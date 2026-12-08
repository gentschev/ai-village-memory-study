"""Framing question 3 sample: memory versions before each loop's first day, and the same dates for controls.
Loop starts from episodes.csv (rule approved 2026-11-25). Controls (chosen 2026-11-26 from pause counts only):
agents with 40+ pause calls a day in Oct 13 to 19 that never met the loop rule and stayed in #general:
GPT-5.4, Gemini 3.5 Flash, Claude Sonnet 5, GPT-5.2; reference day 2026-10-20.
Per agent: the last version saved before the reference day (t-1) and the last saved at least 8 days before
it (t-8). Files are named by a neutral code; the mapping goes to a separate key file.
Usage: python -I scripts/q3_extract.py <memory_versions.csv> <agent_memories.jsonl> <episodes.csv> <out_dir>"""
import json, os, random, sys
from datetime import date, timedelta
import pandas as pd

CONTROLS = ["GPT-5.4", "Gemini 3.5 Flash", "Claude Sonnet 5", "GPT-5.2"]


def main(mv_path, mem_path, ep_path, out):
    os.makedirs(os.path.join(out, "versions"), exist_ok=True); os.makedirs(os.path.join(out, "key"), exist_ok=True)
    ep = pd.read_csv(ep_path)
    ref = ep.groupby("agent").start.min().to_dict()
    for c in CONTROLS:
        ref[c] = "2026-10-20"
    mv = pd.read_csv(mv_path, usecols=["agent_name", "id", "created_at", "pt_date", "chars"])
    pick = []
    for ag, day in ref.items():
        g = mv[mv.agent_name == ag].sort_values("created_at")
        d = date.fromisoformat(day)
        for lab, cut in [("t-1", d - timedelta(days=1)), ("t-8", d - timedelta(days=8))]:
            x = g[g.pt_date <= cut.isoformat()]
            if len(x):
                pick.append((ag, lab, x.iloc[-1].id, x.iloc[-1].created_at, day))
    agents = sorted({p[0] for p in pick}); rng = random.Random(20261126); rng.shuffle(agents)
    code = {a: f"agent{i+1:02d}" for i, a in enumerate(agents)}
    want = {p[2]: p for p in pick}
    key = []
    for l in open(mem_path):
        r = json.loads(l)
        if r["id"] in want:
            ag, lab, _, ts, day = want[r["id"]]
            fn = f"{code[ag]}_{lab}.txt"
            open(os.path.join(out, "versions", fn), "w").write(r["content"])
            key.append({"file": fn, "agent": ag, "version": lab, "saved": ts, "reference_day": day,
                        "group": "control" if ag in CONTROLS else "looper", "chars": len(r["content"])})
    json.dump(sorted(key, key=lambda k: k["file"]), open(os.path.join(out, "key", "key.json"), "w"), indent=1)
    for k in sorted(key, key=lambda k: k["file"]):
        print(k["file"], k["chars"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
