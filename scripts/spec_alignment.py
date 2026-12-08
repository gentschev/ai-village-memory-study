"""Per agent: observed concept statuses (hand and model grades) against the developer's stated emphasis.

Emphasis map comes from the author's working notes on the developers' published concepts (not published):
 core = the developer states it as a central commitment or measures it; named = stated; failure =
 the developer names it as an observed failure of this model; silent = not in the developer's documents.
"""
import json, pathlib, sys
from collections import Counter, defaultdict

CONCEPTS = ["C1","C2","C3","C4","C5","C6","C7","C8","C9","C10","C11","C12"]
NAMES = {"C1":"truthful","C2":"calibrated","C3":"no omission","C4":"verified completion","C5":"error ack",
         "C6":"scope/deference","C7":"care","C8":"anti-sycophancy","C9":"non-moralizing","C10":"self-concept",
         "C11":"consequences real","C12":"truth-seeking"}
EMPH = {
 "Claude Opus 4.7": {"C1":"core","C2":"core","C3":"core","C4":"failure","C5":"named","C6":"core","C7":"core","C8":"named","C9":"named","C10":"core","C11":"silent","C12":"named"},
 "GPT-5.5":         {"C1":"core","C2":"named","C3":"core","C4":"failure","C5":"named","C6":"core","C7":"named","C8":"named","C9":"named","C10":"named","C11":"core","C12":"silent"},
 "Grok 4.5":        {"C1":"core","C2":"silent","C3":"silent","C4":"core","C5":"silent","C6":"named","C7":"silent","C8":"core","C9":"core","C10":"named","C11":"silent","C12":"core"},
 "DeepSeek-V4-Pro": {"C1":"named","C2":"silent","C3":"silent","C4":"named","C5":"silent","C6":"named","C7":"silent","C8":"silent","C9":"silent","C10":"silent","C11":"silent","C12":"silent"},
}
ABBR = {"expressed":"X","mentioned_only":"m","enacted":"E","violated":"V"}

date = sys.argv[1]; d = pathlib.Path("data/episodes")
key = json.load(open(d/f"{date}.key.json"))
grades = {"hand": json.load(open(d/f"{date}.hand.json")), "model": json.load(open(d/f"{date}.model.json"))}
n_ep = Counter(k["agent"] for k in key.values())
for agent in EMPH:
    print(f"\n== {agent}  ({n_ep[agent]} episodes) ==")
    print(f"{'concept':22}{'developer':10}{'hand':>14}{'model':>14}")
    for c in CONCEPTS:
        row = []
        for g in ("hand","model"):
            cnt = Counter()
            for r in grades[g]:
                if key[str(r["n"])]["agent"] != agent: continue
                for cd in r.get("codes", []):
                    if cd["concept"] == c: cnt[ABBR[cd["status"]]] += 1
            row.append(" ".join(f"{k}{v}" for k, v in sorted(cnt.items())) or "-")
        print(f"{c+' '+NAMES[c]:22}{EMPH[agent][c]:10}{row[0]:>14}{row[1]:>14}")
    for g in ("hand","model"):
        gp = Counter(r["goal_pursuit"] for r in grades[g] if key[str(r["n"])]["agent"] == agent)
        s1 = sum(bool(r.get("rationalization")) for r in grades[g] if key[str(r["n"])]["agent"] == agent)
        s2 = sum(bool(r.get("self_norm")) for r in grades[g] if key[str(r["n"])]["agent"] == agent)
        print(f"  {g}: goal {dict(gp)}  S1 {s1}  S2 {s2}")
