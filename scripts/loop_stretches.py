"""Loop stretches for reading (added 2026-11-28; rubric data/derived/rewrites/LOOP_STRETCH_RUBRIC.md, approved
by Greg 11-27/11-28 with the WAITING field).
One stretch per agent per Pacific day: the largest flagged block (loop_memories.blocks) in that day's first
flagged rewrite, by created_at. Each stretch carries the block plus 20 lines before and after, every line
with its position in the old memory. Readers get only the stretch id (S###) and the lines: no agent, model,
date or period, so the reading is blind to capability and period.
Outputs under data/derived/rewrites/loops/:
- stretches.jsonl: {stretch_id, call_id, agent, pt_date, period, start, end, lines: [[pos, text], ...]}
  (the key; never shown to readers)
- reader/S###.txt: what a reader sees
Usage: python -I scripts/loop_stretches.py data/derived/rewrites"""
import csv, io, json, os, random, sys
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rewrite_calls import text_of, REPO  # noqa: E402
from memory_versions import nonblank  # noqa: E402
from loop_memories import blocks  # noqa: E402

PAD = 20


def main(d):
    meta = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(d, "rewrite_calls_distinct.csv")))}
    flagged = [r for r in csv.DictReader(open(os.path.join(d, "loop_memories.csv"))) if int(r["blocks"] or 0)]
    first = {}
    for r in sorted(flagged, key=lambda r: meta[r["call_id"]]["created_at"]):
        first.setdefault((r["agent"], r["pt_date"]), r["call_id"])
    want = {c: k for k, c in first.items()}
    pref = {c[:13] for c in want}
    days = sorted({k[1] for k in first} | {(__import__("datetime").date.fromisoformat(k[1]) +
                                             __import__("datetime").timedelta(days=1)).isoformat() for k in first})
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    have = {p.split("/")[-1][:10] for p in fs.ls(REPO, detail=False)}

    def one(day):
        out = []
        if day not in have:
            return out
        with fs.open(f"{REPO}/{day}.jsonl.zst", "rb") as fh:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if line[7:20] not in pref:
                    continue
                r = json.loads(line)
                if r["id"] not in want:
                    continue
                inp = r["input"] if isinstance(r["input"], dict) else {}
                msgs = inp.get("messages") or inp.get("input") or inp.get("contents") or []
                t = msgs if isinstance(msgs, str) else text_of(msgs[0])
                a, b = t.find("<internal_memory>"), t.rfind("</internal_memory>")
                old = nonblank(t[a + len("<internal_memory>"):b])
                bl = blocks(old)
                s, e = max(bl, key=lambda x: x[1] - x[0])
                lo, hi = max(0, s - PAD), min(len(old), e + PAD)
                out.append({"call_id": r["id"], "start": s, "end": e,
                            "lines": [[i, old[i]] for i in range(lo, hi)]})
        print(day, len(out), flush=True)
        return out

    from concurrent.futures import ThreadPoolExecutor
    got = {}
    with ThreadPoolExecutor(8) as ex:
        for res in ex.map(one, days):
            for x in res:
                got[x["call_id"]] = x
    missing = [c for c in want if c not in got]
    keys = sorted(want, key=lambda c: (want[c][1], want[c][0]))
    random.Random(1128).shuffle(keys)
    od = os.path.join(d, "loops")
    os.makedirs(os.path.join(od, "reader"), exist_ok=True)
    with open(os.path.join(od, "stretches.jsonl"), "w") as f:
        n = 0
        for c in keys:
            if c not in got:
                continue
            n += 1
            sid = f"S{n:03d}"
            g = got[c]
            agent, day = want[c]
            f.write(json.dumps({"stretch_id": sid, "call_id": c, "agent": agent, "pt_date": day,
                                "period": meta[c]["period"], **g}) + "\n")
            with open(os.path.join(od, "reader", sid + ".txt"), "w") as r:
                r.write(f"{sid}: flagged run is lines {g['start']} to {g['end'] - 1}; 20 lines of context each side.\n\n")
                for i, t in g["lines"]:
                    mark = ">" if g["start"] <= i < g["end"] else " "
                    r.write(f"{mark}{i:5d}  {t}\n")
    print("stretches", n, "missing", len(missing), missing[:5])


if __name__ == "__main__":
    main(sys.argv[1])
