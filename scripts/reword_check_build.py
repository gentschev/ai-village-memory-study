"""Reworded or deleted? For lines a rewrite 'dropped' (no exact match in the new memory), give a reader the
five most similar lines of the new memory and ask whether the content survived in other words.
Lines: every dropped line coded RULE or W=yes in the blind coding, plus 100 other dropped lines at random
(seed fixed) as a comparison. Candidates: top 5 new-memory lines by character-trigram overlap (Jaccard),
a retrieval step only; the judgment is the reader's. A reworded line with no lexical overlap can be missed,
so REWORDED is a lower bound.
Fetches the new memory of each sampled rewrite from llm_calls (streams only the days needed).
Usage: python -I scripts/reword_check_build.py data/derived/rewrites"""
import collections, io, json, os, random, sys
import pandas as pd
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import out_text  # noqa: E402
from memory_versions import nonblank  # noqa: E402

REPO = "datasets/aidigestorg/ai-village/main-village/llm_calls"


def grams(s):
    s = s.lower()
    return {s[i:i + 3] for i in range(max(1, len(s) - 2))}


def main(d):
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    m = pd.read_csv(os.path.join(d, "coding_key", "joined.csv"))
    calls = pd.read_csv(os.path.join(d, "rewrite_calls.csv"), usecols=["call_id", "pt_date"])
    m = m.merge(calls, on="call_id")
    drop = m[m.status == "dropped"]
    focus = drop[(drop.primary == "RULE") | (drop.W == "yes")]
    other = drop.drop(focus.index).sample(100, random_state=20261126)
    sel = pd.concat([focus.assign(set="focus"), other.assign(set="comparison")])
    want = set(sel.call_id)
    newmem = {}
    for day in sorted(sel.pt_date.unique()):
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if '"id"' not in line[:200]:
                    pass
                r = json.loads(line)
                if r["id"] in want:
                    newmem[r["id"]] = nonblank(out_text(r.get("output")))
        print(day, len(newmem), flush=True)
    txt = {}
    for f in os.listdir(os.path.join(d, "coding")):
        if f.startswith("lines_"):
            for l in open(os.path.join(d, "coding", f)):
                if l.startswith("- `"):
                    i = l.index("`", 3); txt[l[3:i]] = l[i + 2:].rstrip("\n")
    rng = random.Random(20261126)
    rows = []
    for _, r in sel.iterrows():
        q = txt[r.id]; gq = grams(q)
        cands = sorted(newmem.get(r.call_id, []), key=lambda x: -len(gq & grams(x)) / max(1, len(gq | grams(x))))[:5]
        rows.append({"id": r.id, "line": q, "candidates": [c[:500] for c in cands]})
    rng.shuffle(rows)
    os.makedirs(os.path.join(d, "reword"), exist_ok=True)
    with open(os.path.join(d, "reword", "items.md"), "w") as f:
        f.write("# Did the content of each old line survive a memory rewrite?\n\n")
        for k, x in enumerate(rows, 1):
            f.write(f"## item {k} `{x['id']}`\n\nOLD LINE: {x['line']}\n\nMOST SIMILAR LINES IN THE NEW MEMORY:\n")
            for j, c in enumerate(x["candidates"], 1):
                f.write(f"{j}. {c}\n")
            f.write("\n")
    sel[["id", "set", "primary", "W", "agent", "period"]].to_csv(os.path.join(d, "coding_key", "reword_key.csv"), index=False)
    print(len(rows), "items")


if __name__ == "__main__":
    main(sys.argv[1])
